"""ABC Manufacturing Ltd. demonstration case (ALL DATA FICTIONAL / SIMULATED).

Built through the real services, so the audit trail, gates and approvals are
genuine records of the demo workflow. Idempotent: running twice adds nothing.
No vendors or prices are invented; MechSense AI appears only as an experimental
technical reference that is not commercially validated.
"""
from datetime import date, timedelta

from db.connection import insert, scalar
from services import (adoption, discovery, evaluation, finance, governance, marketplace, monitoring, planner, projects,
                      readiness, scoring)
from services.permissions import Actor

ANALYST = Actor("Analyst (demonstration role)", "Analyst")
APPROVER = Actor("Approver (demonstration role)", "Approver")
DEMO = "DEMONSTRATION DATA"
SIM = "Demonstration (simulated)"


ILLUSTRATIVE = "[Illustrative demonstration data, not market research] "

# name, region, industry, accounts, demand INR, readiness 0-100, pain points, solution categories, strategy note
TERRITORIES = [
    ("Kakinada & Visakhapatnam Coastal Industrial Belt", "Andhra Pradesh", "Ports, fertiliser & process industry", 34, 420_000_000, 52,
     "Unplanned pump and conveyor downtime; corrosion-related equipment wear; manual compliance paperwork",
     "Predictive maintenance; Condition monitoring; Document AI",
     "Start with condition monitoring on critical rotating assets at two lead accounts."),
    ("Hyderabad Pharma & Infrastructure Corridor", "Telangana", "Pharmaceuticals & infrastructure", 58, 610_000_000, 68,
     "Manual batch records and regulatory documentation; skilled-operator attrition and training load; equipment reliability in utilities",
     "Document AI; Generative AI assistant; Predictive maintenance",
     "Lead with documentation and knowledge-assistant pilots; keep humans reviewing every regulated record."),
    ("Ahmedabad Engineering & Thermal Energy Hub", "Gujarat", "Engineering & thermal energy", 46, 380_000_000, 61,
     "Bearing failures and vibration on fans and turbines; unplanned stoppage in thermal units; manual inspection reporting",
     "Predictive maintenance; Condition monitoring; Document AI",
     "Position vibration-based monitoring alongside existing threshold alarms."),
    ("Jamshedpur & Odisha Mining Belt", "Jharkhand / Odisha", "Mining & steel", 29, 540_000_000, 41,
     "Heavy-equipment breakdowns and wear in harsh conditions; unplanned downtime in crushing and conveying; limited sensor data",
     "Condition monitoring; Predictive maintenance",
     "Readiness is low: lead with a data and sensor-coverage review before proposing predictive models."),
    ("Pune Automotive & Heavy Manufacturing Cluster", "Maharashtra", "Automotive & heavy manufacturing", 72, 720_000_000, 74,
     "Unplanned line stoppages from bearing and spindle failure; maintenance planning knowledge held by few engineers; supplier documentation workload",
     "Predictive maintenance; Generative AI assistant; Document AI",
     "Highest readiness: scope a conservative pilot business case with plant maintenance heads."),
]


def seed_territories(conn):
    """Idempotent (INSERT OR IGNORE) illustrative territories for the demonstration workspace. Returns rows added."""
    from services.territory_intel import calculate_opportunity_score
    before = conn.execute("SELECT COUNT(*) FROM territory_intelligence").fetchone()[0]
    for name, region, industry, accounts, demand, readiness, pains, sols, note in TERRITORIES:
        conn.execute(
            "INSERT OR IGNORE INTO territory_intelligence (territory_name, region, primary_industry, active_accounts, addressable_demand_inr, "
            "ai_readiness_score, top_pain_points, recommended_ai_solutions, opportunity_score, strategy_summary, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (name, region, industry, accounts, demand, readiness, pains, sols, calculate_opportunity_score(demand, accounts, readiness),
             ILLUSTRATIVE + note, "2026-01-01T00:00:00"))
    conn.commit()
    return conn.execute("SELECT COUNT(*) FROM territory_intelligence").fetchone()[0] - before


def seed_demo(conn):
    seed_territories(conn)          # independent of the ABC case so older demo databases also receive it
    if scalar(conn, "SELECT COUNT(*) FROM organisations WHERE is_demo = 1"):
        return False
    oid = discovery.create_organisation(conn, ANALYST, "ABC Manufacturing Ltd.", "Manufacturing", "Mid-size", "Fictional plant",
                                        notes=f"{DEMO}: fictional company used to demonstrate the platform.", is_demo=True)
    pid = discovery.create_problem(
        conn, ANALYST, oid, "Unexpected bearing failures causing unplanned downtime",
        description=f"[{DEMO}] Bearings on the main production line fail without warning, stopping the line.",
        process_area="Maintenance of rotating equipment", department="Maintenance & Production",
        current_process="Time-based inspections every 4 weeks; failures usually found when the line stops.",
        pain_points="Unplanned stoppages, rush spare-part orders, scrap from interrupted batches.",
        frequency="Several incidents per year (illustrative)", impact_description="Lost production hours and emergency repair cost.",
        est_annual_cost=3_600_000, cost_basis="Estimated", data_available="Limited",
        data_description="Maintenance log; vibration measured manually on rounds; no continuous sensors yet (illustrative).",
        urgency=4, stakeholders_text="Maintenance lead, Production manager, Plant manager, Finance controller",
        constraints_text="Limited IT staff; no budget approved yet.", success_criteria="Fewer unplanned bearing stoppages with engineer-reviewed alerts.",
        ai_preference="Yes", budget=2_000_000)
    scoring.save_assessment(conn, ANALYST, pid, "Prediction / pattern recognition from data", dict(
        repetition=4, data_availability=2, data_quality=3, pattern_complexity=4, business_impact=4, feasibility=4,
        risk_manageability=4, human_oversight=5, roi_potential=4, org_readiness=3), "Estimated")
    readiness.save_readiness(conn, ANALYST, oid, {
        "Leadership support and sponsorship": 4, "Strategy and business alignment": 4, "Data availability": 2, "Data quality and governance": 3,
        "Data infrastructure and integration": 2, "Technical skills and AI literacy": 2, "IT infrastructure and security": 3,
        "Process maturity and documentation": 3, "Change management capability": 3, "Employee openness and trust": 3,
        "Budget and funding": 3, "Risk, ethics and governance": 2})
    marketplace.load_sample_categories(conn, ANALYST)
    marketplace.add_solution(
        conn, ANALYST, name="MechSense AI (experimental technical reference)", category="Predictive maintenance", provider="In-house prototype (reference only)",
        suits_natures="Prediction / pattern recognition from data", description="Experimental vibration-analysis prototype used here only as a technical reference. "
        "NOT commercially validated; no performance, price or availability claim is made.", industries="Manufacturing",
        data_requirement_level="High", implementation_effort="High", maturity="Experimental", verification_status="Unverified",
        limitations="Not commercially validated; evidence limited to internal experiments.", source_note="Internal reference; no independent verification.",
        is_sample=1)
    sols = {s["name"]: s["id"] for s in marketplace.list_solutions(conn)}
    s1 = sols["Vibration-based predictive maintenance (generic category)"]
    s2 = sols["Threshold / schedule-based condition monitoring (generic category)"]
    s3 = sols["MechSense AI (experimental technical reference)"]
    crit = list(evaluation.DEFAULT_CRITERIA)
    scores = {s1: dict(zip(crit, [4, 2, 3, 3, 3, 4, 3, 5, 4, 3])), s2: dict(zip(crit, [3, 5, 4, 5, 5, 4, 3, 5, 2, 5])),
              s3: dict(zip(crit, [3, 2, 2, None, 2, 2, 1, 4, 2, 2]))}
    eid = evaluation.save_evaluation(conn, ANALYST, pid, "Bearing monitoring options (demonstration scores)", scores, dict(evaluation.DEFAULT_CRITERIA),
                                     notes=f"{DEMO}: scores are illustrative judgements.")
    evaluation.submit_for_decision(conn, ANALYST, eid, s1, "Pilot predictive monitoring on one line, keeping threshold alarms as a safety net.")
    dec = governance.list_decisions(conn, status="Pending")[0]
    governance.decide(conn, APPROVER, dec["id"], "approve", "Approve a limited pilot only; revisit after pilot evidence.",
                      comments="Threshold alarms stay in place during the pilot.")
    prj = projects.create_project(conn, ANALYST, pid, "Predictive bearing monitoring pilot", owner="Maintenance lead (fictional)")
    inputs = dict(implementation_cost=400_000, integration_cost=250_000, training_cost=100_000, data_preparation_cost=150_000,
                  hardware_cost=500_000, license_annual=300_000, cloud_annual=100_000, support_annual=80_000,
                  internal_staff_annual=120_000, downtime_hours_avoided=60, cost_per_downtime_hour=30_000, maintenance_savings=200_000,
                  realisation_pct=70, year1_ramp_pct=50, basis={"downtime cost per hour": "Estimated (illustrative)", "all costs": "Estimated (illustrative); no vendor quotes"})
    finance.save_business_case(conn, ANALYST, pid, "Predictive bearing monitoring - business case (demonstration)", inputs, solution_id=s1)
    projects.add_risk(conn, ANALYST, "False alarms reduce engineer trust", 3, 3, problem_id=pid, project_id=prj, mitigation="Review alert thresholds monthly with engineers.")
    projects.add_risk(conn, ANALYST, "Too few historical failures to validate the model", 4, 4, problem_id=pid, project_id=prj,
                      mitigation="Run alongside threshold alarms; collect labelled failures before relying on it.")
    for stage in ["Discovery completed", "AI assessment completed", "Solution evaluated", "Business case prepared", "Approval pending"]:
        projects.advance(conn, ANALYST, prj, stage, "Demo walkthrough")
    d = governance.list_decisions(conn, status="Pending", problem_id=pid)[0]
    governance.decide(conn, APPROVER, d["id"], "approve", "Business case accepted as a basis for a limited pilot; assumptions to be re-tested.")
    projects.advance(conn, ANALYST, prj, "Approved", "Business case approved by approver")
    plan = planner.create_plan(conn, ANALYST, prj)
    planner.submit_for_approval(conn, ANALYST, plan)
    d = governance.list_decisions(conn, status="Pending", problem_id=pid)[0]
    governance.decide(conn, APPROVER, d["id"], "approve", "Plan is proportionate for a pilot.")
    for stage in ["Implementation in progress", "Testing", "Employee adoption", "Completed", "Monitoring"]:
        projects.advance(conn, ANALYST, prj, stage, "Demo walkthrough")
    for i, t in enumerate(planner.tasks(conn, plan)):
        if i < 9:
            planner.update_task(conn, ANALYST, t["id"], status="Done")
    adoption.add_adoption(conn, ANALYST, prj, "Maintenance technicians", 12, 11, 9, 4, "Medium", 7, "Want clearer alert explanations (simulated).", SIM)
    adoption.add_adoption(conn, ANALYST, prj, "Production supervisors", 8, 5, 3, 3, "High", 4, "Worry about stopping the line on a false alarm (simulated).", SIM)
    sh = [("Maintenance lead", "Maintenance", 4, 5, "Champion"), ("Production manager", "Production", 5, 4, "Sceptical"),
          ("Plant manager", "Operations", 5, 3, "Supportive"), ("Finance controller", "Finance", 4, 2, "Neutral")]
    ids = [adoption.add_stakeholder(conn, ANALYST, prj, n, i, t, role_title="(fictional)", department=dep, attitude=att, data_label=SIM) for n, dep, i, t, att in sh]
    today = date.today()
    adoption.add_engagement(conn, ANALYST, ids[1], (today - timedelta(days=10)).isoformat(), "Walked through pilot scope and false-alarm handling (simulated).",
                            "Meeting", "Wants evidence before wider rollout", "Share pilot results", (today - timedelta(days=2)).isoformat())
    monitoring.add_record(conn, ANALYST, prj, "Month 1 (simulated)", 1, 2, 9, 0, 3, 1, 6, "Simulated: very few events", SIM)
    monitoring.add_record(conn, ANALYST, prj, "Month 2 (simulated)", 1, 2, 8, 1, 3, 1, 2, "Simulated", SIM)
    monitoring.add_issue(conn, ANALYST, prj, "Sensor on BRG-C intermittently drops readings (simulated)", "Medium")
    monitoring.load_vibration(conn, "ABC demo (synthetic)", monitoring.simulate_vibration())
    return True
