"""Report builders: each returns a common structure that CSV and PDF exporters share.

report = {title, subtitle, generated, workspace, is_demo,
          sections: [{heading, label, paragraphs: [str], tables: [{headers, rows}]}]}
section.label says what kind of content it is: Fact (recorded), Assumption, Estimate,
Simulated (demonstration data) or Verified. Nothing here is computed from invented data.
"""
import json
from datetime import datetime

from db.connection import one, rows
from services import adoption, finance, governance, monitoring, planner, projects, readiness, scoring
from services.constants import DECISION_TYPES

REPORT_TYPES = {
    "discovery": "Business Problem Discovery Report",
    "assessment": "AI Opportunity Assessment Report",
    "readiness": "AI Readiness Report",
    "evaluation": "Solution Evaluation & Comparison Report",
    "business_case": "AI Business Case & ROI Report",
    "roadmap": "Implementation Roadmap Report",
    "adoption": "Adoption & Success Report",
    "stakeholders": "Stakeholder Engagement Report",
    "performance": "Performance & Reliability Report",
    "governance": "Decision & Governance Audit Report",
    "executive": "Executive Summary",
}


def _sec(heading, label, paragraphs=None, tables=None):
    return {"heading": heading, "label": label, "paragraphs": paragraphs or [], "tables": tables or []}


def _t(headers, rows_):
    return {"headers": headers, "rows": [[("" if v is None else v) for v in r] for r in rows_]}


def _base(conn, key, problem, is_demo, extra_sub=""):
    return {"key": key, "title": REPORT_TYPES[key], "subtitle": f"{problem['org_name']} - {problem['title']}{extra_sub}",
            "generated": datetime.now().strftime("%Y-%m-%d %H:%M"), "is_demo": bool(is_demo), "sections": []}


def _project(conn, problem_id):
    return one(conn, "SELECT * FROM ai_projects WHERE problem_id = ?", (problem_id,))


def _label_of(rows_):
    labs = sorted({r["data_label"] for r in rows_}) if rows_ else []
    return "Simulated (demonstration data)" if any("simulated" in l for l in labs) else ("Fact (recorded)" if labs else "Fact (recorded)")


def territory_summary_section(conn, is_demo=False):
    """Section summarising Market & Territory Intelligence, or None when no territories are recorded."""
    from services import territory_intel as ti
    terrs = ti.get_all_territories(conn)
    if not terrs:
        return None
    st = ti.summary_stats(terrs)
    note = (f"{st['count']} territories; total addressable demand INR {st['total_demand'] / 1e7:,.1f} crore; average Opportunity Index {st['avg_score']}; "
            f"{st['high_priority']} at or above the high-priority threshold ({ti.HIGH_PRIORITY:g}). The index is a transparent ranking formula, not a forecast.")
    label = "Estimate (illustrative demonstration data)" if is_demo else "Estimate (user-entered figures)"
    return _sec("Market & territory intelligence", label, [note], [_t(["Territory", "Region", "Accounts", "Demand (INR Cr)", "AI readiness", "Opportunity score", "Priority"],
                                                                     [[t["territory_name"], t["region"], t["active_accounts"], round((t["addressable_demand_inr"] or 0) / 1e7, 1),
                                                                       t["ai_readiness_score"], t["opportunity_score"], t["priority"]] for t in terrs])])


def build(conn, key, problem_id, is_demo=False):
    if key not in REPORT_TYPES:
        raise ValueError("Unknown report type.")
    p = one(conn, "SELECT p.*, o.name org_name, o.industry FROM problems p JOIN organisations o ON o.id = p.org_id WHERE p.id = ?", (problem_id,))
    if not p:
        raise ValueError("Problem does not exist.")
    r = _base(conn, key, p, is_demo)
    prj = _project(conn, problem_id)
    S = r["sections"]
    a = scoring.latest_assessment(conn, problem_id)

    def discovery():
        S.append(_sec("Problem record", "Fact (recorded)", tables=[_t(["Field", "Value"], [
            ["Organisation", p["org_name"]], ["Problem", p["title"]], ["Description", p["description"]], ["Process area", p["process_area"]],
            ["Current process", p["current_process"]], ["Pain points", p["pain_points"]], ["Frequency", p["frequency"]],
            ["Impact", p["impact_description"]], ["Data available", p["data_available"]], ["Success criteria", p["success_criteria"]],
            ["Stakeholders", p["stakeholders_text"]], ["Constraints", p["constraints_text"]]])]))
        S.append(_sec("Cost of the problem", "Estimate" if p["cost_basis"] != "Actual" else "Fact (recorded)",
                      [f"Estimated annual cost: {p['est_annual_cost'] if p['est_annual_cost'] is not None else 'not known'} (basis: {p['cost_basis']})."]))
        from services.discovery import discovery_gaps
        gaps = discovery_gaps(p)
        S.append(_sec("Information still missing", "Fact (recorded)", ["; ".join(gaps) if gaps else "No gaps identified."]))

    def assessment():
        if not a:
            S.append(_sec("Assessment", "Fact (recorded)", ["No assessment has been completed for this problem."]))
            return
        crit = [[label, a[f"s_{k}"] or "Unknown"] for k, label, _ in scoring.CRITERIA]
        S.append(_sec("Result", "Assumption (assessor judgement)", [f"Classification: {a['classification']}. Score {a['total_percent']}%. Confidence: {a['confidence']}. "
                                                                   f"Evidence basis: {a['evidence_basis']}. Problem nature: {a['problem_nature']}."],
                      [_t(["Criterion", "Score (1-5)"], crit)]))
        S.append(_sec("Why this classification", "Fact (rules applied)", (a["rationale"] or "").split("\n")))
        S.append(_sec("Assumptions and missing information", "Assumption", (a["assumptions"] or "").split("\n") + (a["missing_info"] or "").split("\n")))
        S.append(_sec("Note", "Fact", ["The classification does not use any stated preference for AI. It is advisory; a person decides."]))

    def readiness_():
        rd = readiness.latest_readiness(conn, p["org_id"])
        if not rd:
            S.append(_sec("Readiness", "Fact", ["No readiness assessment recorded for this organisation."]))
            return
        res = rd["result"]
        S.append(_sec("Result", "Assumption (assessor judgement)", [f"{res['percent']}% - {res['band']}."] + res["explanation"],
                      [_t(["Category", "Score (0 = unknown)"], [[c, v] for c, v in res["scores"].items()])]))
        S.append(_sec("Gaps and priority actions", "Fact (rules applied)", tables=[_t(["Category", "Score", "Suggested action"],
                                                                                [[x["category"], x["score"], x["action"]] for x in res["actions"]])]))

    def evaluation_():
        from services import evaluation
        evs = evaluation.list_evaluations(conn, problem_id)
        if not evs:
            S.append(_sec("Evaluation", "Fact", ["No solution evaluation recorded."]))
        for e in evs[:3]:
            ev = evaluation.load_evaluation(conn, e["id"])
            S.append(_sec(ev["name"], "Assumption (evaluator judgement)", [ev["note"]] + ev["trade_offs"],
                          [_t(["Solution", "Indicative score (0-100)", "Not scored"], [[x["name"], x["total"], ", ".join(x["not_scored"])] for x in ev["ranking"]])]))
        sols = rows(conn, "SELECT DISTINCT s.name, s.verification_status, s.cost_basis, s.source_note FROM evaluation_scores es "
                          "JOIN solutions s ON s.id = es.solution_id JOIN evaluations e ON e.id = es.evaluation_id WHERE e.problem_id = ?", (problem_id,))
        S.append(_sec("Information status of evaluated solutions", "Fact (recorded)", tables=[_t(["Solution", "Verification status", "Cost basis", "Source"],
                                                                                           [[x["name"], x["verification_status"], x["cost_basis"], x["source_note"]] for x in sols])]))

    def business_case():
        cases = finance.list_business_cases(conn, problem_id)
        if not cases:
            S.append(_sec("Business case", "Fact", ["No business case recorded."]))
            return
        c = finance.load_business_case(conn, cases[0]["id"])
        res = c["results"]
        fm = lambda v, pct=False: "n/a" if v is None else (f"{v:,.1f}%" if pct else f"{v:,.0f}")
        S.append(_sec(f"{c['title']} (v{c['version']})", "Estimate", ["All figures are scenario estimates. INR."], [_t(
            ["Measure", "Conservative", "Expected", "Optimistic"],
            [["One-time cost", *[fm(res[s]["one_time_cost"]) for s in finance.DEFAULT_MULTIPLIERS]],
             ["Annual recurring cost", *[fm(res[s]["recurring_annual_cost"]) for s in finance.DEFAULT_MULTIPLIERS]],
             ["3-year TCO", *[fm(res[s]["tco_3yr"]) for s in finance.DEFAULT_MULTIPLIERS]],
             ["3-year benefit", *[fm(res[s]["total_benefit_3yr"]) for s in finance.DEFAULT_MULTIPLIERS]],
             ["3-year net benefit", *[fm(res[s]["net_benefit_3yr"]) for s in finance.DEFAULT_MULTIPLIERS]],
             ["ROI %", *[fm(res[s]["roi_pct"], True) for s in finance.DEFAULT_MULTIPLIERS]],
             ["Payback (months)", *[("not within 3 years" if res[s]["payback_months"] is None else res[s]["payback_months"]) for s in finance.DEFAULT_MULTIPLIERS]]])]))
        S.append(_sec("Assumptions", "Assumption", c["assumptions"]))

    def roadmap():
        if not prj:
            S.append(_sec("Roadmap", "Fact", ["No project exists yet."]))
            return
        S.append(_sec("Project stage", "Fact (recorded)", [f"Current stage: {prj['stage']}."], [_t(["From", "To", "By", "Note", "When"],
                      [[h["from_stage"], h["to_stage"], h["changed_by"], h["note"], h["ts"]] for h in projects.stage_history(conn, prj["id"])])]))
        for pl in planner.plans_for(conn, prj["id"]):
            pr = planner.progress(conn, pl["id"])
            S.append(_sec(f"{pl['title']} [{pl['status']}]", "Assumption (planner)", [f"{pr['done']} of {pr['total']} tasks done ({pr['percent']}%)."],
                          [_t(["Phase", "Task", "Owner", "Due", "Status"], [[t["phase"], t["title"], t["owner"], t["due_date"], t["status"]] for t in planner.tasks(conn, pl["id"])])]))

    def adoption_():
        s = adoption.adoption_summary(conn, prj["id"]) if prj else None
        if not s:
            S.append(_sec("Adoption", "Fact", ["No adoption records."]))
            return
        lab = _label_of(s["history"])
        S.append(_sec("Summary", lab, [f"Trained {s['training_pct']}%, active {s['adoption_pct']}% of {s['headcount']} people. Average satisfaction: {s['avg_satisfaction']}. "
                                       f"High-resistance groups: {', '.join(s['high_resistance_groups']) or 'none'}."],
                      [_t(["Group", "Headcount", "Trained", "Active", "Satisfaction", "Resistance", "Data label"],
                          [[g["group_name"], g["headcount"], g["trained"], g["active_users"], g["satisfaction"], g["resistance"], g["data_label"]] for g in s["groups"]])]))

    def stakeholders_():
        if not prj:
            S.append(_sec("Stakeholders", "Fact", ["No project exists yet."]))
            return
        sh = adoption.stakeholders(conn, prj["id"])
        S.append(_sec("Stakeholder map", _label_of(sh), tables=[_t(["Name", "Department", "Influence", "Interest", "Attitude", "Approach", "At risk"],
                      [[x["name"], x["department"], x["influence"], x["interest"], x["attitude"], x["quadrant"], "Yes" if x["at_risk"] else ""] for x in sh])]))
        od = adoption.overdue_actions(conn, prj["id"])
        S.append(_sec("Overdue follow-ups", "Fact (recorded)", tables=[_t(["Stakeholder", "Action", "Due"], [[o["stakeholder"], o["next_action"], o["next_date"]] for o in od])]))

    def performance():
        m = monitoring.summarise(conn, prj["id"]) if prj else None
        if not m:
            S.append(_sec("Performance", "Fact", ["No performance records."]))
            return
        lab = "Simulated (demonstration data)" if any("simulated" in l for l in m["labels"]) else "Fact (recorded)"
        S.append(_sec("Counts", lab, [f"Sample size: {m['sample_size']} labelled cases over {m['periods']} periods."], [_t(["TP", "FP", "TN", "FN"], [[m["counts"][k] for k in ("tp", "fp", "tn", "fn")]])]))
        S.append(_sec("Reliability statements", "Fact (rules applied)", m["statements"] + m["alerts"]))

    def governance_():
        ds = governance.list_decisions(conn, problem_id=problem_id)
        st = governance.statistics(conn)
        S.append(_sec("Decisions", "Fact (recorded)", [st["note"]], [_t(["#", "Type", "Title", "Status", "Decided by", "Reason", "When"],
                      [[d["id"], DECISION_TYPES[d["decision_type"]], d["title"], d["status"], d["decided_by"], d["reason"], d["decided_at"]] for d in ds])]))
        S.append(_sec("Audit trail (this problem)", "Fact (recorded)", tables=[_t(["When", "Who", "Role", "Action"],
                      [[e["ts"], e["actor"], e["actor_role"], e["action"]] for e in __import__("services.audit", fromlist=["x"]).entries(conn, 100, problem_id)])]))

    def executive():
        cls = a["classification"] if a else "not yet assessed"
        S.append(_sec("Situation", "Fact (recorded)", [f"{p['title']} at {p['org_name']}. Assessment: {cls}." +
                                                       (f" Project stage: {prj['stage']}." if prj else " No project yet.")]))
        cases = finance.list_business_cases(conn, problem_id)
        if cases:
            c = finance.load_business_case(conn, cases[0]["id"])["results"]
            S.append(_sec("Financial view (scenario estimates)", "Estimate", [
                f"3-year net benefit: Conservative {c['Conservative']['net_benefit_3yr']:,.0f}; Expected {c['Expected']['net_benefit_3yr']:,.0f}; Optimistic {c['Optimistic']['net_benefit_3yr']:,.0f} INR. "
                f"Expected ROI {c['Expected']['roi_pct']}%. These depend on the assumptions in the business case."]))
        ds = governance.list_decisions(conn, problem_id=problem_id)
        S.append(_sec("Human decisions", "Fact (recorded)", [f"{sum(1 for d in ds if d['status'] == 'Approved')} approved, {sum(1 for d in ds if d['status'] == 'Pending')} pending, "
                                                               f"{sum(1 for d in ds if d['status'] == 'Rejected')} rejected."]))
        m = monitoring.summarise(conn, prj["id"]) if prj else None
        if m:
            S.append(_sec("Reliability", "Fact (rules applied)", m["statements"][:2]))
        ts = territory_summary_section(conn, is_demo)
        if ts:
            S.append(ts)
        if is_demo:
            S.append(_sec("Data status", "Simulated (demonstration data)", ["This workspace is a demonstration. All figures are fictional or simulated."]))

    {"discovery": discovery, "assessment": assessment, "readiness": readiness_, "evaluation": evaluation_, "business_case": business_case,
     "roadmap": roadmap, "adoption": adoption_, "stakeholders": stakeholders_, "performance": performance, "governance": governance_,
     "executive": executive}[key]()
    return r
