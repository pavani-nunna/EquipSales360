"""Human Decision & AI Governance Centre (module 15).

Rules enforced here (not only in the UI):
* Only a human with the 'decide' permission can approve, reject, request evidence or modify.
* The AI principal can never decide; neither can Analysts/Viewers.
* Every decision needs a written reason.
* Every step is written to the append-only, hash-chained audit trail.
"""
from datetime import datetime

from db.connection import insert, one, rows, scalar, transaction, update
from services import audit
from services.constants import DECISION_TYPES
from services.permissions import PermissionDenied, require

VERDICTS = {"approve": "Approved", "reject": "Rejected", "request_evidence": "Evidence requested", "modify": "Modified"}


def request_decision(conn, actor, decision_type, title, recommendation, problem_id=None, project_id=None,
                     entity_type=None, entity_id=None, evidence=None, assumptions=None):
    """Create a PENDING decision. Anyone with edit rights can ask; only an approver can answer."""
    require(actor, "edit")
    if decision_type not in DECISION_TYPES:
        raise ValueError("Unknown decision type.")
    if not (title or "").strip() or not (recommendation or "").strip():
        raise ValueError("A title and a recommendation are required.")
    with transaction(conn):
        did = insert(conn, "decisions", {
            "decision_type": decision_type, "problem_id": problem_id, "project_id": project_id,
            "entity_type": entity_type, "entity_id": entity_id, "title": title.strip(),
            "recommendation": recommendation.strip(), "evidence": evidence, "assumptions": assumptions,
            "requested_by": actor.name})
        audit.log(conn, actor, "decision.requested", "decision", did,
                  {"type": decision_type, "recommendation": recommendation[:500], "evidence": evidence, "assumptions": assumptions},
                  problem_id=problem_id)
    return did


def decide(conn, actor, decision_id, verdict, reason, comments=None, modified_terms=None):
    require(actor, "decide")           # AI / Viewer / Analyst are refused here
    if verdict not in VERDICTS:
        raise ValueError(f"Verdict must be one of {sorted(VERDICTS)}.")
    if not (reason or "").strip():
        raise ValueError("A written reason is required for every decision.")
    if verdict == "modify" and not (modified_terms or "").strip():
        raise ValueError("State the modified terms when modifying a recommendation.")
    d = one(conn, "SELECT * FROM decisions WHERE id = ?", (decision_id,))
    if not d:
        raise ValueError("Decision does not exist.")
    if d["status"] in ("Approved", "Rejected", "Modified"):
        raise ValueError(f"This decision is already {d['status']}; raise a new request to revisit it.")
    status = VERDICTS[verdict]
    with transaction(conn):
        update(conn, "decisions", decision_id, {
            "status": status, "reason": reason.strip(), "comments": comments, "modified_terms": modified_terms,
            "decided_by": actor.name, "decided_role": actor.role, "decided_at": datetime.now().isoformat(timespec="seconds")})
        audit.log(conn, actor, f"decision.{verdict}", "decision", decision_id,
                  {"status": status, "reason": reason.strip(), "comments": comments, "modified_terms": modified_terms,
                   "recommendation": d["recommendation"], "evidence": d["evidence"], "assumptions": d["assumptions"]},
                  problem_id=d["problem_id"])
        if d["decision_type"] == "implementation_plan" and d["entity_type"] == "plan":
            plan_status = {"Approved": "Approved", "Modified": "Approved", "Rejected": "Rejected", "Evidence requested": "Draft"}[status]
            # Only applies if the plan was not edited after submission (edits set 'Needs re-approval').
            conn.execute("UPDATE plans SET status = ? WHERE id = ? AND status = 'Pending approval'", (plan_status, d["entity_id"]))
    return status


def resubmit_after_evidence(conn, actor, decision_id, new_evidence):
    """After 'Evidence requested', the requester adds evidence and the decision returns to Pending."""
    require(actor, "edit")
    d = one(conn, "SELECT * FROM decisions WHERE id = ?", (decision_id,))
    if not d or d["status"] != "Evidence requested":
        raise ValueError("Only decisions awaiting evidence can be resubmitted.")
    if not (new_evidence or "").strip():
        raise ValueError("Provide the additional evidence.")
    with transaction(conn):
        update(conn, "decisions", decision_id, {"status": "Pending", "evidence": ((d["evidence"] or "") + "\n[Added] " + new_evidence.strip())})
        audit.log(conn, actor, "decision.evidence_added", "decision", decision_id, {"added": new_evidence.strip()}, problem_id=d["problem_id"])


def record_outcome(conn, actor, decision_id, outcome):
    """Record what actually happened after a decision (for learning and acceptance statistics)."""
    require(actor, "edit")
    if not (outcome or "").strip():
        raise ValueError("Describe the outcome.")
    d = one(conn, "SELECT status, problem_id FROM decisions WHERE id = ?", (decision_id,))
    if not d or d["status"] == "Pending":
        raise ValueError("An outcome can only be recorded for a decided item.")
    with transaction(conn):
        update(conn, "decisions", decision_id, {"outcome": outcome.strip(), "outcome_at": datetime.now().isoformat(timespec="seconds")})
        audit.log(conn, actor, "decision.outcome_recorded", "decision", decision_id, {"outcome": outcome.strip()}, problem_id=d["problem_id"])


def accept_risk(conn, actor, risk_id, decision_id):
    """A risk can only be marked 'Accepted' by pointing at an APPROVED human risk-acceptance decision."""
    require(actor, "edit")
    d = one(conn, "SELECT * FROM decisions WHERE id = ?", (decision_id,))
    if not d or d["decision_type"] != "risk_acceptance" or d["status"] != "Approved":
        raise ValueError("Risk acceptance requires an approved 'Risk acceptance' decision from a human approver.")
    with transaction(conn):
        update(conn, "risks", risk_id, {"status": "Accepted by human decision", "accepted_decision_id": decision_id})
        audit.log(conn, actor, "risk.accepted", "risk", risk_id, {"decision_id": decision_id}, problem_id=d["problem_id"])


def list_decisions(conn, status=None, problem_id=None, project_id=None):
    sql, params = "SELECT * FROM decisions WHERE 1=1", []
    if status:
        sql += " AND status = ?"
        params.append(status)
    if problem_id:
        sql += " AND problem_id = ?"
        params.append(problem_id)
    if project_id:
        sql += " AND (project_id = ? OR problem_id IN (SELECT problem_id FROM ai_projects WHERE id = ?))"
        params += [project_id, project_id]
    return rows(conn, sql + " ORDER BY id DESC", params)


def approved(conn, decision_type, problem_id=None, project_id=None, entity_type=None, entity_id=None):
    sql = "SELECT * FROM decisions WHERE decision_type = ? AND status IN ('Approved','Modified')"
    params = [decision_type]
    if problem_id:
        sql += " AND problem_id = ?"
        params.append(problem_id)
    if project_id:
        sql += " AND (project_id = ? OR project_id IS NULL)"
        params.append(project_id)
    if entity_type:
        sql += " AND entity_type = ? AND entity_id = ?"
        params += [entity_type, entity_id]
    return one(conn, sql + " ORDER BY id DESC LIMIT 1", params)


def statistics(conn):
    """Acceptance statistics over DECIDED items (human decisions on recommendations)."""
    counts = {r["status"]: r["n"] for r in rows(conn, "SELECT status, COUNT(*) n FROM decisions GROUP BY status")}
    decided = sum(counts.get(s, 0) for s in ("Approved", "Rejected", "Modified", "Evidence requested"))
    final = sum(counts.get(s, 0) for s in ("Approved", "Rejected", "Modified"))
    pct = lambda n: round(n / final * 100, 1) if final else None
    return {"pending": counts.get("Pending", 0), "approved": counts.get("Approved", 0), "modified": counts.get("Modified", 0),
            "rejected": counts.get("Rejected", 0), "evidence_requested": counts.get("Evidence requested", 0),
            "decided": decided, "final": final, "accept_rate": pct(counts.get("Approved", 0)),
            "modify_rate": pct(counts.get("Modified", 0)), "reject_rate": pct(counts.get("Rejected", 0)),
            "note": "Rates are over final decisions (approved + modified + rejected). With few decisions they are not statistically meaningful."}
