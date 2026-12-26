"""Customer/Employee Adoption & Success (module 10) and Stakeholder Engagement (module 11)."""
from datetime import date

from db.connection import insert, one, rows, scalar, transaction
from services import audit
from services.permissions import require

ATTITUDES = ["Champion", "Supportive", "Neutral", "Sceptical", "Resistant", "Unknown"]


def add_adoption(conn, actor, project_id, group_name, headcount, trained, active_users, satisfaction=None,
                 resistance="Unknown", support_tickets=0, feedback=None, data_label="Actual"):
    require(actor, "edit")
    if not (group_name or "").strip():
        raise ValueError("User group name is required.")
    if headcount < 0 or trained < 0 or active_users < 0:
        raise ValueError("Counts cannot be negative.")
    if trained > headcount or active_users > headcount:
        raise ValueError("Trained and active users cannot exceed the group headcount.")
    with transaction(conn):
        rid = insert(conn, "adoption_records", {
            "project_id": project_id, "group_name": group_name.strip(), "headcount": headcount, "trained": trained,
            "active_users": active_users, "satisfaction": satisfaction, "resistance": resistance,
            "support_tickets": support_tickets, "feedback": feedback, "data_label": data_label, "created_by": actor.name})
        audit.log(conn, actor, "adoption.record", "adoption", rid, {"group": group_name, "label": data_label})
    return rid


def adoption_summary(conn, project_id):
    recs = rows(conn, "SELECT * FROM adoption_records WHERE project_id = ? ORDER BY id", (project_id,))
    if not recs:
        return None
    # latest record per group (records are snapshots over time)
    latest = {}
    for r in recs:
        latest[r["group_name"]] = r
    g = list(latest.values())
    head = sum(r["headcount"] for r in g)
    sat = [r["satisfaction"] for r in g if r["satisfaction"]]
    return {
        "groups": g, "headcount": head, "trained": sum(r["trained"] for r in g), "active": sum(r["active_users"] for r in g),
        "training_pct": round(sum(r["trained"] for r in g) / head * 100, 1) if head else None,
        "adoption_pct": round(sum(r["active_users"] for r in g) / head * 100, 1) if head else None,
        "avg_satisfaction": round(sum(sat) / len(sat), 2) if sat else None,
        "high_resistance_groups": [r["group_name"] for r in g if r["resistance"] == "High"],
        "tickets": sum(r["support_tickets"] for r in g),
        "labels": sorted({r["data_label"] for r in recs}),
        "history": recs,
    }


def add_stakeholder(conn, actor, project_id, name, influence, interest, role_title=None, department=None,
                    attitude="Unknown", concerns=None, support_needed=None, data_label="Actual"):
    require(actor, "edit")
    if not (name or "").strip():
        raise ValueError("Stakeholder name is required.")
    if attitude not in ATTITUDES:
        raise ValueError("Unknown attitude.")
    with transaction(conn):
        sid = insert(conn, "stakeholders", {
            "project_id": project_id, "name": name.strip(), "role_title": role_title, "department": department,
            "influence": influence, "interest": interest, "attitude": attitude, "concerns": concerns,
            "support_needed": support_needed, "data_label": data_label})
        audit.log(conn, actor, "stakeholder.create", "stakeholder", sid, {"name": name})
    return sid


def grid_quadrant(influence, interest):
    hi_i, hi_t = influence >= 4, interest >= 4
    if hi_i and hi_t:
        return "Manage closely"
    if hi_i:
        return "Keep satisfied"
    if hi_t:
        return "Keep informed"
    return "Monitor"


def stakeholders(conn, project_id):
    out = rows(conn, "SELECT * FROM stakeholders WHERE project_id = ? ORDER BY influence DESC, name", (project_id,))
    for s in out:
        s["quadrant"] = grid_quadrant(s["influence"], s["interest"])
        s["engagements"] = scalar(conn, "SELECT COUNT(*) FROM engagements WHERE stakeholder_id = ?", (s["id"],))
        s["at_risk"] = s["attitude"] in ("Sceptical", "Resistant") and s["influence"] >= 4
    return out


def add_engagement(conn, actor, stakeholder_id, engaged_on, summary, channel=None, outcome=None, next_action=None, next_date=None):
    require(actor, "edit")
    if not (summary or "").strip():
        raise ValueError("Engagement summary is required.")
    if not one(conn, "SELECT id FROM stakeholders WHERE id = ?", (stakeholder_id,)):
        raise ValueError("Stakeholder does not exist.")
    with transaction(conn):
        eid = insert(conn, "engagements", {"stakeholder_id": stakeholder_id, "engaged_on": engaged_on, "channel": channel,
                                           "summary": summary.strip(), "outcome": outcome, "next_action": next_action,
                                           "next_date": next_date, "created_by": actor.name})
        audit.log(conn, actor, "engagement.record", "engagement", eid, {"stakeholder_id": stakeholder_id})
    return eid


def engagements(conn, project_id):
    return rows(conn, "SELECT e.*, s.name AS stakeholder FROM engagements e JOIN stakeholders s ON s.id = e.stakeholder_id "
                      "WHERE s.project_id = ? ORDER BY e.engaged_on DESC, e.id DESC", (project_id,))


def overdue_actions(conn, project_id, today=None):
    today = (today or date.today()).isoformat()
    return rows(conn, "SELECT e.*, s.name AS stakeholder FROM engagements e JOIN stakeholders s ON s.id = e.stakeholder_id "
                      "WHERE s.project_id = ? AND e.next_date IS NOT NULL AND e.next_date < ? AND e.next_action IS NOT NULL ORDER BY e.next_date",
                (project_id, today))
