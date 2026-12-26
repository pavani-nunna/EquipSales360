"""Solution Evaluation & Comparison (module 6).

Produces an INDICATIVE weighted ranking and trade-off text. It never declares a
winner: choosing a solution requires a human decision recorded in governance.
"""
from db.connection import insert, one, rows, transaction
from services import audit, governance
from services.permissions import require

DEFAULT_CRITERIA = {
    "Technical fit": 20, "Data requirements fit": 15, "Integration ease": 10, "Total cost (higher score = lower cost)": 15,
    "Implementation effort (higher = easier)": 10, "Risk (higher = lower risk)": 10, "Source reliability": 5,
    "Human oversight fit": 10, "Scalability": 5, "Time to value": 5,
}
NOTE = ("Indicative ranking only. Scores are human judgements entered by the evaluator. The platform does not select a solution; "
        "the final choice requires a recorded human decision.")


def rank(scores_by_solution, weights):
    """scores_by_solution: {solution_name: {criterion: score 0-5 or None}}. Unscored criteria are excluded per solution and listed."""
    if not weights or sum(weights.values()) <= 0:
        raise ValueError("At least one criterion needs a weight above zero.")
    if any(w < 0 for w in weights.values()):
        raise ValueError("Weights cannot be negative.")
    out = []
    for name, sc in scores_by_solution.items():
        used = {c: v for c, v in sc.items() if v is not None and weights.get(c, 0) > 0}
        wsum = sum(weights[c] for c in used)
        total = round(sum(weights[c] * v for c, v in used.items()) / (5 * wsum) * 100, 1) if wsum else None
        not_scored = [c for c in weights if sc.get(c) is None and weights[c] > 0]
        ranked_c = sorted(used.items(), key=lambda kv: kv[1])
        weak = [c for c, v in ranked_c if v <= 2][:3]
        strong = [c for c, v in reversed(ranked_c) if v >= 4][:3]
        out.append({"name": name, "total": total, "strengths": strong, "weaknesses": weak, "not_scored": not_scored})
    out.sort(key=lambda r: (r["total"] is None, -(r["total"] or 0), r["name"]))
    return out


def trade_offs(ranking):
    notes = []
    for r in ranking:
        bits = []
        if r["strengths"]:
            bits.append("strong on " + ", ".join(r["strengths"]))
        if r["weaknesses"]:
            bits.append("weak on " + ", ".join(r["weaknesses"]))
        if r["not_scored"]:
            bits.append(f"{len(r['not_scored'])} criteria not yet scored")
        notes.append(f"{r['name']}: " + ("; ".join(bits) if bits else "no strong or weak criteria identified") + ".")
    if len(ranking) >= 2 and ranking[0]["total"] is not None and ranking[1]["total"] is not None:
        gap = round(ranking[0]["total"] - ranking[1]["total"], 1)
        if gap < 5:
            notes.append(f"The top two are within {gap} points: the difference is smaller than the uncertainty in human scoring, so treat them as comparable.")
    return notes


def save_evaluation(conn, actor, problem_id, name, scores_by_solution_id, weights, notes=None):
    """scores_by_solution_id: {solution_id: {criterion: score or None}}"""
    require(actor, "edit")
    if not (name or "").strip():
        raise ValueError("Evaluation name is required.")
    if len(scores_by_solution_id) < 1:
        raise ValueError("Select at least one solution to evaluate.")
    for sc in scores_by_solution_id.values():
        for c, v in sc.items():
            if v is not None and (not isinstance(v, int) or not 0 <= v <= 5):
                raise ValueError(f"Score for '{c}' must be a whole number 0-5.")
    with transaction(conn):
        eid = insert(conn, "evaluations", {"problem_id": problem_id, "name": name.strip(), "notes": notes, "created_by": actor.name})
        for sid, sc in scores_by_solution_id.items():
            for crit, v in sc.items():
                if v is None:
                    continue
                insert(conn, "evaluation_scores", {"evaluation_id": eid, "solution_id": sid, "criterion": crit,
                                                   "weight": weights.get(crit, 0), "score": v})
        audit.log(conn, actor, "evaluation.create", "evaluation", eid,
                  {"solutions": list(scores_by_solution_id), "criteria": len(weights)}, problem_id=problem_id)
    return eid


def load_evaluation(conn, evaluation_id):
    head = one(conn, "SELECT * FROM evaluations WHERE id = ?", (evaluation_id,))
    if not head:
        return None
    sc = rows(conn, "SELECT es.*, s.name AS solution_name FROM evaluation_scores es JOIN solutions s ON s.id = es.solution_id "
                    "WHERE evaluation_id = ?", (evaluation_id,))
    weights = {r["criterion"]: r["weight"] for r in sc}
    by_name = {}
    for r in sc:
        by_name.setdefault(r["solution_name"], {})[r["criterion"]] = r["score"]
    ranking = rank(by_name, weights) if weights else []
    return {**head, "weights": weights, "scores": by_name, "ranking": ranking, "trade_offs": trade_offs(ranking), "note": NOTE}


def list_evaluations(conn, problem_id=None):
    sql, params = "SELECT * FROM evaluations", ()
    if problem_id:
        sql += " WHERE problem_id = ?"
        params = (problem_id,)
    return rows(conn, sql + " ORDER BY id DESC", params)


def submit_for_decision(conn, actor, evaluation_id, preferred_solution_id, rationale, project_id=None):
    """Create a PENDING governance decision proposing a solution. A human approver decides."""
    require(actor, "edit")
    ev = load_evaluation(conn, evaluation_id)
    if not ev:
        raise ValueError("Evaluation does not exist.")
    sol = one(conn, "SELECT name, verification_status FROM solutions WHERE id = ?", (preferred_solution_id,))
    if not sol:
        raise ValueError("Solution does not exist.")
    if not (rationale or "").strip():
        raise ValueError("Give the reason for proposing this solution.")
    evidence = "Indicative ranking: " + "; ".join(f"{r['name']} {r['total']}" for r in ev["ranking"]) + \
               f". Information status of proposed solution: {sol['verification_status']}."
    return governance.request_decision(
        conn, actor, "solution_selection", f"Select solution: {sol['name']}", rationale.strip(), problem_id=ev["problem_id"],
        project_id=project_id, entity_type="evaluation", entity_id=evaluation_id, evidence=evidence,
        assumptions="Scores are evaluator judgements; vendor claims not independently verified unless status says so.")
