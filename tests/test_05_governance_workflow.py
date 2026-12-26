"""Human approval, permissions, audit trail, lifecycle gates and the full workflow."""
import sqlite3

import pytest

from services import audit, finance, governance, planner, projects, permissions
from services.projects import GateError
from tests.conftest import ADMIN, AI, ANALYST, APPROVER, VIEWER

BC = dict(implementation_cost=100_000, downtime_hours_avoided=50, cost_per_downtime_hour=10_000)


def _request(conn, problem, project=None):
    return governance.request_decision(conn, ANALYST, "business_case", "Approve BC", "Proceed", problem_id=problem, project_id=project, evidence="ev", assumptions="as")


@pytest.mark.parametrize("who", [AI, ANALYST, VIEWER])
def test_scenario_only_approvers_can_decide(conn, problem, who):
    d = _request(conn, problem)
    with pytest.raises(permissions.PermissionDenied):
        governance.decide(conn, who, d, "approve", "reason")
    assert governance.list_decisions(conn)[0]["status"] == "Pending"


def test_ai_principal_cannot_edit_or_administer():
    assert not permissions.can(AI, "decide") and not permissions.can(AI, "edit") and not permissions.can(AI, "admin")
    assert permissions.can(AI, "view")


def test_viewer_cannot_create_anything(conn):
    from services import discovery
    with pytest.raises(permissions.PermissionDenied):
        discovery.create_organisation(conn, VIEWER, "X")


def test_decision_requires_reason_and_modify_terms(conn, problem):
    d = _request(conn, problem)
    with pytest.raises(ValueError, match="reason"):
        governance.decide(conn, APPROVER, d, "approve", "  ")
    with pytest.raises(ValueError, match="modified terms"):
        governance.decide(conn, APPROVER, d, "modify", "why")


def test_decision_cannot_be_decided_twice_and_evidence_loop(conn, problem):
    d = _request(conn, problem)
    governance.decide(conn, APPROVER, d, "request_evidence", "Need supplier references")
    assert governance.list_decisions(conn)[0]["status"] == "Evidence requested"
    governance.resubmit_after_evidence(conn, ANALYST, d, "References attached")
    governance.decide(conn, APPROVER, d, "approve", "Now sufficient")
    with pytest.raises(ValueError, match="already"):
        governance.decide(conn, APPROVER, d, "reject", "changed mind")


def test_audit_trail_records_full_decision_context_and_chain_verifies(conn, problem):
    d = _request(conn, problem)
    governance.decide(conn, APPROVER, d, "reject", "Too risky", comments="c")
    e = [x for x in audit.entries(conn) if x["action"] == "decision.reject"][0]
    import json
    det = json.loads(e["details_json"])
    assert e["actor"] == "Test Approver" and e["actor_role"] == "Approver" and e["ts"]
    assert det["reason"] == "Too risky" and det["recommendation"] == "Proceed" and det["evidence"] == "ev" and det["assumptions"] == "as"
    assert audit.verify_chain(conn) == (True, None)


def test_audit_log_is_append_only(conn, problem):
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE audit_log SET actor = 'x'")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM audit_log")


def test_audit_tampering_is_detected(conn, problem):
    conn.execute("DROP TRIGGER audit_log_no_update")        # simulate an attacker with file access
    conn.execute("UPDATE audit_log SET actor = 'Mallory' WHERE id = 1")
    conn.commit()
    ok, bad = audit.verify_chain(conn)
    assert not ok and bad == 1


def test_acceptance_statistics(conn, problem):
    for v in ["approve", "approve", "reject", "modify"]:
        d = _request(conn, problem)
        governance.decide(conn, APPROVER, d, v, "r", modified_terms="m" if v == "modify" else None)
    s = governance.statistics(conn)
    assert (s["approved"], s["rejected"], s["modified"], s["accept_rate"], s["reject_rate"], s["modify_rate"]) == (2, 1, 1, 50.0, 25.0, 25.0)


def test_risk_acceptance_needs_approved_human_decision(conn, problem, project):
    rid = projects.add_risk(conn, ANALYST, "R", 3, 3, problem_id=problem, project_id=project)
    d = governance.request_decision(conn, ANALYST, "risk_acceptance", "Accept R", "accept", problem_id=problem)
    with pytest.raises(ValueError, match="approved"):
        governance.accept_risk(conn, ANALYST, rid, d)
    governance.decide(conn, APPROVER, d, "approve", "Residual risk tolerable")
    governance.accept_risk(conn, ANALYST, rid, d)
    assert projects.list_risks(conn, project_id=project)[0]["status"] == "Accepted by human decision"


def test_outcome_only_after_decision(conn, problem):
    d = _request(conn, problem)
    with pytest.raises(ValueError):
        governance.record_outcome(conn, ANALYST, d, "worked")
    governance.decide(conn, APPROVER, d, "approve", "ok")
    governance.record_outcome(conn, ANALYST, d, "worked")


def test_scenario_stages_cannot_be_skipped_or_gated_without_evidence(conn, problem, project):
    with pytest.raises(GateError, match="skipped"):
        projects.advance(conn, ANALYST, project, "Approved")
    projects.advance(conn, ANALYST, project, "Discovery completed")          # fixture has the required discovery fields
    with pytest.raises(GateError, match="assessment"):
        projects.advance(conn, ANALYST, project, "AI assessment completed")


def test_discovery_gate_requires_core_fields(conn):
    from services import discovery
    from tests.conftest import ANALYST as A
    oid = discovery.create_organisation(conn, A, "Thin Org")
    pid = discovery.create_problem(conn, A, oid, "Thin problem")
    prj = projects.create_project(conn, A, pid)
    with pytest.raises(GateError, match="discovery"):
        projects.advance(conn, A, prj, "Discovery completed")


def test_scenario_cannot_reach_approved_without_human_approval(conn, problem, project):
    from services import scoring, evaluation, marketplace
    projects.advance(conn, ANALYST, project, "Discovery completed")
    scoring.save_assessment(conn, ANALYST, problem, "Prediction / pattern recognition from data", {"repetition": 4})
    projects.advance(conn, ANALYST, project, "AI assessment completed")
    s = marketplace.add_solution(conn, ANALYST, name="S")
    evaluation.save_evaluation(conn, ANALYST, problem, "E", {s: {"A": 3}}, {"A": 1})
    projects.advance(conn, ANALYST, project, "Solution evaluated")
    with pytest.raises(GateError, match="business case"):
        projects.advance(conn, ANALYST, project, "Business case prepared")
    finance.save_business_case(conn, ANALYST, problem, "BC", BC)
    projects.advance(conn, ANALYST, project, "Business case prepared")
    projects.advance(conn, ANALYST, project, "Approval pending")
    pend = governance.list_decisions(conn, status="Pending")
    assert len(pend) == 1 and pend[0]["decision_type"] == "business_case"      # auto-created request
    with pytest.raises(GateError, match="approver"):
        projects.advance(conn, ANALYST, project, "Approved")
    governance.decide(conn, APPROVER, pend[0]["id"], "approve", "ok")
    projects.advance(conn, ANALYST, project, "Approved")
    with pytest.raises(GateError, match="plan"):
        projects.advance(conn, ANALYST, project, "Implementation in progress")


def test_rejected_business_case_blocks_approved_stage(conn, problem, project):
    from services import scoring, evaluation, marketplace
    projects.advance(conn, ANALYST, project, "Discovery completed")
    scoring.save_assessment(conn, ANALYST, problem, "Prediction / pattern recognition from data", {"repetition": 4})
    projects.advance(conn, ANALYST, project, "AI assessment completed")
    s = marketplace.add_solution(conn, ANALYST, name="S")
    evaluation.save_evaluation(conn, ANALYST, problem, "E", {s: {"A": 3}}, {"A": 1})
    projects.advance(conn, ANALYST, project, "Solution evaluated")
    finance.save_business_case(conn, ANALYST, problem, "BC", BC)
    projects.advance(conn, ANALYST, project, "Business case prepared")
    projects.advance(conn, ANALYST, project, "Approval pending")
    governance.decide(conn, APPROVER, governance.list_decisions(conn, status="Pending")[0]["id"], "reject", "No")
    with pytest.raises(GateError):
        projects.advance(conn, ANALYST, project, "Approved")


def test_moving_back_needs_reason(conn, project):
    projects.advance(conn, ANALYST, project, "Discovery completed")
    with pytest.raises(ValueError):
        projects.advance(conn, ANALYST, project, "Problem identified")
    projects.advance(conn, ANALYST, project, "Problem identified", "new facts")


def test_one_project_per_problem(conn, problem, project):
    with pytest.raises(ValueError, match="already"):
        projects.create_project(conn, ANALYST, problem)


def test_plan_approval_and_invalidation_on_edit(conn, project, problem):
    plan = planner.create_plan(conn, ANALYST, project)
    assert len(planner.tasks(conn, plan)) == 13
    planner.submit_for_approval(conn, ANALYST, plan)
    d = governance.list_decisions(conn, status="Pending")[0]
    governance.decide(conn, APPROVER, d["id"], "approve", "ok")
    assert planner.plans_for(conn, project)[0]["status"] == "Approved"
    planner.add_task(conn, ANALYST, plan, "Days 0-30", "New scope item")
    assert planner.plans_for(conn, project)[0]["status"] == "Needs re-approval"
    t = planner.tasks(conn, plan)[0]
    planner.update_task(conn, ANALYST, t["id"], status="Done")      # progress does not invalidate
    assert planner.progress(conn, plan)["done"] == 1


def test_stale_plan_decision_cannot_approve_edited_plan(conn, project):
    plan = planner.create_plan(conn, ANALYST, project)
    planner.submit_for_approval(conn, ANALYST, plan)
    planner.add_task(conn, ANALYST, plan, "Days 31-60", "late change")      # edited while pending
    governance.decide(conn, APPROVER, governance.list_decisions(conn, status="Pending")[0]["id"], "approve", "ok")
    assert planner.plans_for(conn, project)[0]["status"] == "Needs re-approval"


def test_task_dependency_rules(conn, project):
    plan = planner.create_plan(conn, ANALYST, project)
    t = planner.tasks(conn, plan)[0]
    with pytest.raises(ValueError, match="itself"):
        planner.update_task(conn, ANALYST, t["id"], depends_on=t["id"])


def test_full_demo_workflow_end_to_end(tmp_path, monkeypatch):
    """Discovery -> assessment -> evaluation -> business case -> approval -> plan -> adoption -> monitoring -> reports, via the real seed."""
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_DEMO", str(tmp_path / "demo.db"))
    from db.connection import connect
    from reports import builders, export
    from services.workspace import ensure_workspace
    c = connect(ensure_workspace("demo"))
    prj = projects.list_projects(c)[0]
    assert prj["stage"] == "Monitoring"
    assert [h["to_stage"] for h in projects.stage_history(c, prj["id"])][-1] == "Monitoring"
    assert audit.verify_chain(c) == (True, None)
    assert governance.statistics(c)["approved"] == 3
    for key in builders.REPORT_TYPES:
        rep = builders.build(c, key, prj["problem_id"], True)
        assert export.to_pdf(rep)[:4] == b"%PDF" and export.to_csv(rep)
    assert ensure_workspace("demo") and c.execute("SELECT COUNT(*) FROM organisations").fetchone()[0] == 1
