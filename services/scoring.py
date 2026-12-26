"""AI Opportunity Assessment (module 3): transparent, rule-based classification.

The classification NEVER uses the user's stated wish to use AI
(``problems.ai_preference``). It uses the nature of the problem and ten scored
criteria (1-5, or 0 = unknown). Every classification comes with the rules that
fired, so the result can be explained and challenged.
"""
from db.connection import insert, one, rows, scalar, transaction
from services import audit
from services.constants import AI_SUITED_NATURES, CRITERIA, CRITERIA_KEYS, PROBLEM_NATURES
from services.permissions import require

LABELS = {k: label for k, label, _ in CRITERIA}
KEY_CRITERIA = ("data_availability", "data_quality", "feasibility", "business_impact")


def _validate(scores):
    out = {}
    for key in CRITERIA_KEYS:
        v = scores.get(key, 0)
        if v is None:
            v = 0
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 5:
            raise ValueError(f"Score for '{LABELS[key]}' must be a whole number 0-5 (0 = unknown).")
        out[key] = v
    return out


def classify(problem_nature, scores, evidence_basis="Estimated"):
    """Return a dict: classification, total_percent, confidence, rationale (list), missing_info (list), assumptions (list)."""
    if problem_nature not in PROBLEM_NATURES:
        raise ValueError("Unknown problem nature.")
    scores = _validate(scores)
    answered = {k: v for k, v in scores.items() if v > 0}
    unknown = [LABELS[k] for k, v in scores.items() if v == 0]
    total = round(sum(answered.values()) / (5 * len(answered)) * 100, 1) if answered else 0.0
    rationale, assumptions = [], []
    missing = [f"{name}: not known - needs investigation" for name in unknown]

    def s(key):  # unknown counts as None
        v = scores[key]
        return v if v > 0 else None

    def low(key, limit=2):
        return s(key) is not None and s(key) <= limit

    cls = None
    if not answered:
        cls = "Not Currently Suitable for AI"
        rationale.append("No criteria could be scored, so no case for AI can be made yet. Gather information first.")
    elif problem_nature == "Process inefficiency or ownership problem":
        cls = "Process Improvement Candidate"
        rationale.append("The problem is described as a process or ownership issue. Fixing the process, roles or "
                         "responsibilities should come before any technology, AI or otherwise.")
    elif problem_nature == "Rule-based / deterministic process":
        if s("repetition") is not None and s("repetition") >= 3:
            cls = "Traditional Automation Candidate"
            rationale.append("The work follows fixed rules and recurs often: conventional automation (scripts, workflow tools, "
                             "RPA) is simpler, cheaper and more predictable than AI.")
        else:
            cls = "Process Improvement Candidate"
            rationale.append("The work is rule-based but not frequent enough to justify automation; simplifying the process is the better first step.")
    elif problem_nature == "Information access or reporting" and (s("pattern_complexity") is None or s("pattern_complexity") <= 2):
        cls = "Traditional Automation Candidate"
        rationale.append("The need is access to or reporting of information without complex patterns: dashboards, reports or "
                         "search tools (traditional automation / BI) fit better than AI.")
    elif problem_nature in AI_SUITED_NATURES or problem_nature in ("Information access or reporting", "Other / not yet clear"):
        blockers = []
        if s("data_availability") == 1:
            blockers.append("there is essentially no relevant data (data availability = 1)")
        if s("risk_manageability") == 1:
            blockers.append("errors would be severe and hard to control (risk manageability = 1)")
        if s("human_oversight") == 1:
            blockers.append("people cannot review or override outputs (human oversight = 1)")
        if blockers:
            cls = "Not Currently Suitable for AI"
            rationale.append("AI is not currently suitable because " + "; ".join(blockers) + ". These are prerequisites, not details.")
        elif low("pattern_complexity") and problem_nature in AI_SUITED_NATURES:
            cls = "Traditional Automation Candidate"
            rationale.append("The patterns are simple enough to express as rules (pattern complexity <= 2); traditional automation "
                             "or fixed thresholds should be tried first.")
        else:
            weak = [LABELS[k] for k in KEY_CRITERIA if low(k)]
            if total >= 70 and not weak:
                cls = "Strong AI Candidate"
                rationale.append(f"The overall score is {total}% and none of the key criteria (data, feasibility, impact) is weak.")
            elif total >= 50:
                cls = "Possible AI Candidate"
                rationale.append(f"The overall score is {total}%, which is promising but not conclusive.")
                if weak:
                    rationale.append("Weak key criteria that should be improved or validated first: " + ", ".join(weak) + ".")
            else:
                cls = "Not Currently Suitable for AI"
                rationale.append(f"The overall score is only {total}% (below 50%), so the case for AI is not yet supported.")
            if problem_nature == "Other / not yet clear":
                if cls == "Strong AI Candidate":
                    cls = "Possible AI Candidate"
                rationale.append("The nature of the problem is not yet clear, so the result is capped at 'Possible AI Candidate'.")

    # Caps for missing key information (applies to AI-candidate classes only).
    if cls == "Strong AI Candidate":
        unknown_key = [LABELS[k] for k in KEY_CRITERIA if s(k) is None]
        if unknown_key:
            cls = "Possible AI Candidate"
            rationale.append("Capped at 'Possible' because key criteria are unknown: " + ", ".join(unknown_key) + ".")

    # Confidence.
    n = len(answered)
    if n >= 9 and evidence_basis in ("Measured data", "Documented evidence"):
        confidence = "High"
    elif n >= 8 and evidence_basis != "Opinion / unvalidated":
        confidence = "Medium"
    else:
        confidence = "Low"
    if confidence == "Low":
        assumptions.append("Scores rest on limited or unvalidated information and should be treated as a first view.")
    assumptions.append(f"Scores were provided by the assessor; evidence basis stated as: {evidence_basis}.")
    assumptions.append("The user's preference for or against AI was not used in this classification.")

    strengths = sorted(((v, LABELS[k]) for k, v in answered.items() if v >= 4), reverse=True)[:3]
    gaps = sorted(((v, LABELS[k]) for k, v in answered.items() if v <= 2))[:3]
    if strengths:
        rationale.append("Strongest criteria: " + ", ".join(f"{n_} ({v}/5)" for v, n_ in strengths) + ".")
    if gaps:
        rationale.append("Weakest criteria: " + ", ".join(f"{n_} ({v}/5)" for v, n_ in gaps) + ".")
    return {"classification": cls, "total_percent": total, "confidence": confidence, "rationale": rationale,
            "missing_info": missing, "assumptions": assumptions, "answered": n}


def save_assessment(conn, actor, problem_id, problem_nature, scores, evidence_basis="Estimated"):
    require(actor, "edit")
    if not one(conn, "SELECT id FROM problems WHERE id = ?", (problem_id,)):
        raise ValueError("Problem does not exist.")
    result = classify(problem_nature, scores, evidence_basis)
    scores = _validate(scores)
    version = scalar(conn, "SELECT COALESCE(MAX(version),0)+1 FROM assessments WHERE problem_id = ?", (problem_id,), 1)
    with transaction(conn):
        aid = insert(conn, "assessments", {
            "problem_id": problem_id, "version": version, "problem_nature": problem_nature,
            **{f"s_{k}": v for k, v in scores.items()},
            "total_percent": result["total_percent"], "classification": result["classification"],
            "rationale": "\n".join(result["rationale"]), "assumptions": "\n".join(result["assumptions"]),
            "missing_info": "\n".join(result["missing_info"]), "confidence": result["confidence"],
            "evidence_basis": evidence_basis, "created_by": actor.name,
        })
        audit.log(conn, actor, "assessment.create", "assessment", aid,
                  {"classification": result["classification"], "confidence": result["confidence"], "version": version},
                  problem_id=problem_id)
    return aid, result


def latest_assessment(conn, problem_id):
    return one(conn, "SELECT * FROM assessments WHERE problem_id = ? ORDER BY version DESC LIMIT 1", (problem_id,))


def assessment_history(conn, problem_id):
    return rows(conn, "SELECT * FROM assessments WHERE problem_id = ? ORDER BY version DESC", (problem_id,))
