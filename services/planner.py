"""AI Adoption & Implementation Planner (module 13): editable 30/60/90-day plan with human approval."""
from db.connection import insert, one, rows, scalar, transaction, update
from services import audit, governance
from services.permissions import require

PHASES = ["Days 0-30", "Days 31-60", "Days 61-90"]
TASK_STATUSES = ["Not started", "In progress", "Blocked", "Done"]
TEMPLATE = {
    "Days 0-30": ["Confirm scope, success measures and named owner", "Agree data access and data-quality checks", "Complete security / privacy review",
                  "Identify user groups and plan communication", "Define human review and escalation procedure"],
    "Days 31-60": ["Run pilot on a limited scope with human review of every output", "Train pilot users", "Collect feedback and record errors found",
                   "Compare pilot results with the business-case assumptions"],
    "Days 61-90": ["Review pilot evidence with approvers before wider rollout", "Roll out to agreed groups", "Set up performance monitoring and reporting",
                   "Agree support model and handover"],
}


def create_plan(conn, actor, project_id, title=None, use_template=True):
    require(actor, "edit")
    prj = one(conn, "SELECT name FROM ai_projects WHERE id = ?", (project_id,))
    if not prj:
        raise ValueError("Project does not exist.")
    with transaction(conn):
        plan_id = insert(conn, "plans", {"project_id": project_id, "title": title or f"30/60/90-day plan: {prj['name']}", "created_by": actor.name})
        if use_template:
            for phase, tasks in TEMPLATE.items():
                for t in tasks:
                    insert(conn, "plan_tasks", {"plan_id": plan_id, "phase": phase, "title": t})
        audit.log(conn, actor, "plan.create", "plan", plan_id, {"template": use_template})
    return plan_id


def _touch(conn, actor, plan_id, what):
    """Editing an approved plan invalidates the approval (human must re-approve)."""
    plan = one(conn, "SELECT status FROM plans WHERE id = ?", (plan_id,))
    if plan["status"] in ("Approved", "Pending approval"):
        conn.execute("UPDATE plans SET status = 'Needs re-approval' WHERE id = ?", (plan_id,))
        audit.log(conn, actor, "plan.approval_invalidated", "plan", plan_id, {"because": what})


def add_task(conn, actor, plan_id, phase, title, owner=None, due_date=None, depends_on=None, notes=None):
    require(actor, "edit")
    if phase not in PHASES:
        raise ValueError("Unknown phase.")
    if not (title or "").strip():
        raise ValueError("Task title is required.")
    with transaction(conn):
        tid = insert(conn, "plan_tasks", {"plan_id": plan_id, "phase": phase, "title": title.strip(), "owner": owner,
                                          "due_date": due_date, "depends_on": depends_on, "notes": notes})
        _touch(conn, actor, plan_id, "task added")
        audit.log(conn, actor, "plan.task_add", "plan_task", tid, {"title": title})
    return tid


def update_task(conn, actor, task_id, **fields):
    require(actor, "edit")
    t = one(conn, "SELECT * FROM plan_tasks WHERE id = ?", (task_id,))
    if not t:
        raise ValueError("Task does not exist.")
    if "status" in fields and fields["status"] not in TASK_STATUSES:
        raise ValueError("Unknown task status.")
    if fields.get("depends_on") == task_id:
        raise ValueError("A task cannot depend on itself.")
    with transaction(conn):
        update(conn, "plan_tasks", task_id, fields)
        if set(fields) - {"status", "notes"}:   # progress updates do not invalidate approval; scope changes do
            _touch(conn, actor, t["plan_id"], "task edited")
        audit.log(conn, actor, "plan.task_update", "plan_task", task_id, fields)


def delete_task(conn, actor, task_id):
    require(actor, "edit")
    t = one(conn, "SELECT * FROM plan_tasks WHERE id = ?", (task_id,))
    if not t:
        raise ValueError("Task does not exist.")
    with transaction(conn):
        conn.execute("UPDATE plan_tasks SET depends_on = NULL WHERE depends_on = ?", (task_id,))
        conn.execute("DELETE FROM plan_tasks WHERE id = ?", (task_id,))
        _touch(conn, actor, t["plan_id"], "task removed")
        audit.log(conn, actor, "plan.task_delete", "plan_task", task_id, {"title": t["title"]})


def tasks(conn, plan_id):
    return rows(conn, "SELECT * FROM plan_tasks WHERE plan_id = ? ORDER BY phase, id", (plan_id,))


def plans_for(conn, project_id):
    return rows(conn, "SELECT * FROM plans WHERE project_id = ? ORDER BY id DESC", (project_id,))


def progress(conn, plan_id):
    ts = tasks(conn, plan_id)
    done = sum(1 for t in ts if t["status"] == "Done")
    return {"total": len(ts), "done": done, "blocked": sum(1 for t in ts if t["status"] == "Blocked"),
            "percent": round(done / len(ts) * 100, 1) if ts else 0.0}


def submit_for_approval(conn, actor, plan_id):
    require(actor, "edit")
    plan = one(conn, "SELECT * FROM plans WHERE id = ?", (plan_id,))
    if not plan:
        raise ValueError("Plan does not exist.")
    if plan["status"] == "Pending approval":
        raise ValueError("This plan is already waiting for approval.")
    if not tasks(conn, plan_id):
        raise ValueError("Add tasks before requesting approval.")
    prj = one(conn, "SELECT problem_id FROM ai_projects WHERE id = ?", (plan["project_id"],))
    ps = progress(conn, plan_id)
    did = governance.request_decision(
        conn, actor, "implementation_plan", f"Approve implementation plan: {plan['title']}",
        "Approve the 30/60/90-day plan for implementation. The platform has not verified feasibility of the dates or owners.",
        problem_id=prj["problem_id"], project_id=plan["project_id"], entity_type="plan", entity_id=plan_id,
        evidence=f"{ps['total']} tasks across three phases.", assumptions="Owners and dates are as entered by the planner.")
    with transaction(conn):
        conn.execute("UPDATE plans SET status = 'Pending approval' WHERE id = ?", (plan_id,))
    return did
