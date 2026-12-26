"""AI Project & Opportunity Management (module 9): 12-stage lifecycle with evidence gates.

Stages move one step forward at a time (any number back, with a note). Gates
prevent skipping the human approvals: a project cannot become 'Approved'
unless an approver actually approved its business case, and cannot start
implementation without an approved plan.
"""
from datetime import datetime

from db.connection import insert, one, rows, scalar, transaction, update
from services import audit, governance
from services.constants import PROJECT_STAGES
from services.permissions import require


class GateError(Exception):
    """A lifecycle gate is not satisfied (message says what is missing)."""


def create_project(conn, actor, problem_id, name=None, owner=None):
    require(actor, "edit")
    prob = one(conn, "SELECT * FROM problems WHERE id = ?", (problem_id,))
    if not prob:
        raise ValueError("Problem does not exist.")
    if scalar(conn, "SELECT COUNT(*) FROM ai_projects WHERE problem_id = ?", (problem_id,)):
        raise ValueError("A project already exists for this problem.")
    name = (name or prob["title"]).strip()
    with transaction(conn):
        pid = insert(conn, "ai_projects", {"org_id": prob["org_id"], "problem_id": problem_id, "name": name, "owner": owner or actor.name,
                                           "created_by": actor.name})
        insert(conn, "project_stage_history", {"project_id": pid, "from_stage": None, "to_stage": PROJECT_STAGES[0],
                                               "changed_by": actor.name, "note": "Project created"})
        audit.log(conn, actor, "project.create", "project", pid, {"name": name}, problem_id=problem_id)
    return pid


def get_project(conn, project_id):
    return one(conn, "SELECT pr.*, o.name AS org_name, p.title AS problem_title FROM ai_projects pr "
                     "JOIN organisations o ON o.id = pr.org_id JOIN problems p ON p.id = pr.problem_id WHERE pr.id = ?", (project_id,))


def list_projects(conn):
    return rows(conn, "SELECT pr.*, o.name AS org_name, p.title AS problem_title FROM ai_projects pr "
                      "JOIN organisations o ON o.id = pr.org_id JOIN problems p ON p.id = pr.problem_id ORDER BY pr.id DESC")


def check_gate(conn, project, target):
    """Return None if the project may enter *target*, else a message that says what is missing."""
    pid, prob = project["id"], project["problem_id"]
    if target == "Discovery completed":
        from services.discovery import discovery_gaps, get_problem
        gaps = discovery_gaps(get_problem(conn, prob))
        crit = [g for g in gaps if g in ("Problem description", "Business impact", "Success criteria")]
        if crit:
            return "Complete these discovery items first: " + ", ".join(crit) + "."
    if target == "AI assessment completed":
        if not scalar(conn, "SELECT COUNT(*) FROM assessments WHERE problem_id = ?", (prob,)):
            return "Complete an AI opportunity assessment first."
    if target == "Solution evaluated":
        if not scalar(conn, "SELECT COUNT(*) FROM evaluations WHERE problem_id = ?", (prob,)):
            return "Save a solution evaluation for this problem first."
    if target == "Business case prepared":
        if not scalar(conn, "SELECT COUNT(*) FROM business_cases WHERE problem_id = ?", (prob,)):
            return "Prepare a business case first."
    if target == "Approval pending":
        if not scalar(conn, "SELECT COUNT(*) FROM business_cases WHERE problem_id = ?", (prob,)):
            return "A business case is needed before approval can be requested."
    if target == "Approved":
        if not governance.approved(conn, "business_case", problem_id=prob):
            return "An approver has not yet approved the business case (see Human Decision Centre)."
    if target == "Implementation in progress":
        plan = one(conn, "SELECT id FROM plans WHERE project_id = ? AND status = 'Approved' LIMIT 1", (pid,))
        if not plan:
            return "An implementation plan must be approved by a human approver first."
    return None


def advance(conn, actor, project_id, target, note=None):
    require(actor, "edit")
    project = get_project(conn, project_id)
    if not project:
        raise ValueError("Project does not exist.")
    if target not in PROJECT_STAGES:
        raise ValueError("Unknown stage.")
    cur, new = PROJECT_STAGES.index(project["stage"]), PROJECT_STAGES.index(target)
    if new == cur:
        raise ValueError("The project is already in this stage.")
    if new > cur + 1:
        raise GateError(f"Stages cannot be skipped. Next stage is '{PROJECT_STAGES[cur + 1]}'.")
    if new < cur and not (note or "").strip():
        raise ValueError("Give a reason for moving the project back.")
    if new > cur:
        problem = check_gate(conn, project, target)
        if problem:
            raise GateError(problem)
    with transaction(conn):
        update(conn, "ai_projects", project_id, {"stage": target, "updated_at": datetime.now().isoformat(timespec="seconds")})
        insert(conn, "project_stage_history", {"project_id": project_id, "from_stage": project["stage"], "to_stage": target,
                                               "changed_by": actor.name, "note": note})
        audit.log(conn, actor, "project.stage_change", "project", project_id,
                  {"from": project["stage"], "to": target, "note": note}, problem_id=project["problem_id"])
        if target == "Approval pending" and not scalar(
                conn, "SELECT COUNT(*) FROM decisions WHERE decision_type='business_case' AND problem_id=? AND status='Pending'", (project["problem_id"],)):
            case = one(conn, "SELECT id, title FROM business_cases WHERE problem_id = ? ORDER BY id DESC LIMIT 1", (project["problem_id"],))
            did = insert(conn, "decisions", {
                "decision_type": "business_case", "problem_id": project["problem_id"], "project_id": project_id,
                "entity_type": "business_case", "entity_id": case["id"], "title": f"Approve business case: {case['title']}",
                "recommendation": "Proceed to implementation planning based on the business case. This is a request for human approval; the platform makes no investment decision.",
                "evidence": "See business case (Conservative / Expected / Optimistic scenarios) and assessment.",
                "assumptions": "As stated in the business case assumptions.", "requested_by": actor.name})
            audit.log(conn, actor, "decision.requested", "decision", did, {"type": "business_case", "auto": True}, problem_id=project["problem_id"])
    return target


def stage_history(conn, project_id):
    return rows(conn, "SELECT * FROM project_stage_history WHERE project_id = ? ORDER BY id", (project_id,))


def add_risk(conn, actor, title, likelihood, impact, problem_id=None, project_id=None, description=None, mitigation=None):
    require(actor, "edit")
    if not (title or "").strip():
        raise ValueError("Risk title is required.")
    with transaction(conn):
        rid = insert(conn, "risks", {"problem_id": problem_id, "project_id": project_id, "title": title.strip(), "description": description,
                                     "likelihood": likelihood, "impact": impact, "mitigation": mitigation, "created_by": actor.name})
        audit.log(conn, actor, "risk.create", "risk", rid, {"title": title, "score": likelihood * impact}, problem_id=problem_id)
    return rid


def list_risks(conn, project_id=None, problem_id=None):
    sql, params = "SELECT *, likelihood*impact AS score FROM risks WHERE 1=1", []
    if project_id:
        sql += " AND (project_id = ? OR problem_id IN (SELECT problem_id FROM ai_projects WHERE id = ?))"
        params += [project_id, project_id]
    if problem_id:
        sql += " AND problem_id = ?"
        params.append(problem_id)
    return rows(conn, sql + " ORDER BY score DESC, id", params)
