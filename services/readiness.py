"""AI Readiness (module 8): 12 categories scored 1-5 (0 = unknown)."""
from db.connection import insert, one, rows, transaction
from services import audit
from services.constants import CRITICAL_READINESS, READINESS_CATEGORIES
from services.permissions import require

BANDS = [(80, "High readiness"), (60, "Moderate readiness"), (40, "Early readiness"), (0, "Foundations needed")]

ACTIONS = {
    "Leadership support and sponsorship": "Secure a named executive sponsor and agree what success looks like.",
    "Strategy and business alignment": "Link the AI use case to a written business objective and owner.",
    "Data availability": "Identify and start collecting the data the use case needs; document where it lives.",
    "Data quality and governance": "Assign data owners, define quality checks and fix the most important data defects.",
    "Data infrastructure and integration": "Agree how data will be extracted and integrated (sensors, ERP, historians) before buying a tool.",
    "Technical skills and AI literacy": "Train key staff or arrange a support partner; define who maintains the solution.",
    "IT infrastructure and security": "Complete a security and architecture review of the proposed deployment model.",
    "Process maturity and documentation": "Document the current process and decision points so AI outputs have a place to land.",
    "Change management capability": "Plan communication, training and a feedback route for affected employees.",
    "Employee openness and trust": "Involve end users early; explain what the AI will and will not do and how people stay in control.",
    "Budget and funding": "Confirm a funded budget range for pilot and run costs, not only purchase.",
    "Risk, ethics and governance": "Define approval responsibilities, an escalation route and rules for human oversight.",
}


def band_for(percent):
    for limit, name in BANDS:
        if percent >= limit:
            return name
    return BANDS[-1][1]


def evaluate(scores):
    """scores: {category: 0-5}. Returns percent, band, gaps, actions, explanation."""
    clean = {}
    for cat in READINESS_CATEGORIES:
        v = scores.get(cat, 0) or 0
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 5:
            raise ValueError(f"Score for '{cat}' must be a whole number 0-5 (0 = unknown).")
        clean[cat] = v
    answered = {c: v for c, v in clean.items() if v > 0}
    percent = round(sum(answered.values()) / (5 * len(answered)) * 100, 1) if answered else 0.0
    band = band_for(percent)
    explanation = []
    capped = [c for c in CRITICAL_READINESS if clean[c] == 1]
    if capped and band in ("High readiness", "Moderate readiness"):
        band = "Early readiness"
        explanation.append("Band capped at 'Early readiness' because a critical category scored 1: " + ", ".join(capped) + ".")
    unknown = [c for c, v in clean.items() if v == 0]
    if unknown:
        explanation.append(f"{len(unknown)} categor{'y is' if len(unknown) == 1 else 'ies are'} unknown and excluded from the percentage: "
                           + ", ".join(unknown) + ". The result may change once they are assessed.")
    gaps = sorted([(v, c) for c, v in answered.items() if v <= 2])
    actions = [{"category": c, "score": v, "action": ACTIONS[c]} for v, c in gaps]
    explanation.insert(0, f"Score = sum of answered category scores / maximum possible ({len(answered)} x 5) = {percent}%.")
    if gaps:
        explanation.append("Lowest categories (score <= 2): " + ", ".join(f"{c} ({v})" for v, c in gaps) + ".")
    return {"percent": percent, "band": band, "scores": clean, "gaps": [c for _, c in gaps], "actions": actions,
            "explanation": explanation, "unknown": unknown}


def save_readiness(conn, actor, org_id, scores, notes=None):
    require(actor, "edit")
    res = evaluate(scores)
    with transaction(conn):
        rid = insert(conn, "readiness_assessments", {"org_id": org_id, "total_percent": res["percent"], "band": res["band"],
                                                       "summary": notes, "created_by": actor.name})
        for cat, v in res["scores"].items():
            note = (notes or {}).get(cat) if isinstance(notes, dict) else None
            insert(conn, "readiness_scores", {"assessment_id": rid, "category": cat, "score": v, "evidence_note": note})
        audit.log(conn, actor, "readiness.create", "readiness", rid, {"percent": res["percent"], "band": res["band"]})
    return rid, res


def latest_readiness(conn, org_id):
    head = one(conn, "SELECT * FROM readiness_assessments WHERE org_id = ? ORDER BY id DESC LIMIT 1", (org_id,))
    if not head:
        return None
    sc = {r["category"]: r["score"] for r in rows(conn, "SELECT category, score FROM readiness_scores WHERE assessment_id = ?", (head["id"],))}
    return {**head, "result": evaluate(sc)}
