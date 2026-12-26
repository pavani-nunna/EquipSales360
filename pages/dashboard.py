import streamlit as st

import ui_theme as ui
from components.common import header
from db.connection import rows, scalar
from services import finance, governance, monitoring
from services.constants import CLASS_TONE, CLASSES, PROJECT_STAGES


def render(ctx):
    c = ctx.conn
    header(ctx, "Enterprise AI Transformation Dashboard", "Where AI opportunities stand, what needs a human decision, and how adoption is going.", "dashboard")
    probs = scalar(c, "SELECT COUNT(*) FROM problems")
    if not probs:
        ui.empty_state("Nothing here yet", "Start in Business Discovery to record a business problem, or switch the workspace to the ABC Manufacturing demonstration.")
    assessed = scalar(c, "SELECT COUNT(DISTINCT problem_id) FROM assessments")
    stats = governance.statistics(c)
    projects_n = scalar(c, "SELECT COUNT(*) FROM ai_projects")
    rd = rows(c, "SELECT o.name, r.total_percent, r.band FROM readiness_assessments r JOIN organisations o ON o.id=r.org_id "
                 "WHERE r.id IN (SELECT MAX(id) FROM readiness_assessments GROUP BY org_id)")
    ui.kpi_grid([
        ui.kpi("Business problems", probs, "search"), ui.kpi("Assessed for AI", f"{assessed} / {probs}", "target"),
        ui.kpi("AI projects", projects_n, "briefcase"), ui.kpi("Awaiting human decision", stats["pending"], "shield", tone="warning" if stats["pending"] else "default"),
    ], 4)
    left, right = st.columns(2)
    with left:
        cls = rows(c, "SELECT classification, COUNT(*) n FROM assessments WHERE id IN (SELECT MAX(id) FROM assessments GROUP BY problem_id) GROUP BY classification")
        counts = {r["classification"]: r["n"] for r in cls}
        pal = ["#2A9D8F", "#4F7CAC", "#1F3A5F", "#F28C28", "#D64545"]
        items = [(k, counts[k], pal[i]) for i, k in enumerate(CLASSES) if counts.get(k)]
        ui.panel(ui.donut_html(items, sum(counts.values()), "assessed") if items else "<div>No assessments yet.</div>",
                 "Opportunity classification", "Latest assessment per problem. Classification is advisory.")
    with right:
        stg = {r["stage"]: r["n"] for r in rows(c, "SELECT stage, COUNT(*) n FROM ai_projects GROUP BY stage")}
        its = [(s, stg[s], str(stg[s])) for s in PROJECT_STAGES if stg.get(s)]
        ui.panel(ui.bars_html(its) if its else "<div>No projects yet.</div>", "Projects by stage")
    l2, r2 = st.columns(2)
    with l2:
        body = ui.bars_html([(r["name"], r["total_percent"], f"{r['total_percent']:.0f}% - {r['band']}") for r in rd]) if rd else "<div>No readiness assessments yet.</div>"
        ui.panel(body, "AI readiness by organisation")
    with r2:
        if stats["final"]:
            txt = (f"Approved {stats['approved']}, modified {stats['modified']}, rejected {stats['rejected']}; "
                   f"{stats['evidence_requested']} sent back for evidence, {stats['pending']} pending. {stats['note']}")
        else:
            txt = "No final human decisions recorded yet."
        ui.panel(f"<div>{ui.esc(txt)}</div>", "Human decisions on recommendations")
    cases = rows(c, "SELECT bc.id, bc.title, p.title ptitle FROM business_cases bc JOIN problems p ON p.id=bc.problem_id "
                    "WHERE bc.id IN (SELECT MAX(id) FROM business_cases GROUP BY problem_id)")
    if cases:
        trs = []
        for bc in cases:
            e = finance.load_business_case(c, bc["id"])["results"]
            trs.append([bc["ptitle"], f"{e['Expected']['net_benefit_3yr']:,.0f}", "n/a" if e["Expected"]["roi_pct"] is None else f"{e['Expected']['roi_pct']}%",
                        "not within 3 yrs" if e["Expected"]["payback_months"] is None else f"{e['Expected']['payback_months']} mo"])
        ui.subhead("Business cases - Expected scenario (estimates, INR)")
        ui.table(["Problem", "3-yr net benefit", "ROI", "Payback"], trs, num_cols=(1, 2, 3))
    perf = rows(c, "SELECT DISTINCT data_label FROM performance_records")
    if perf:
        ui.note("Performance figures shown anywhere in the platform carry their data label: " + ", ".join(r["data_label"] for r in perf) + ".")
    legacy = scalar(c, "SELECT COUNT(*) FROM sqlite_master WHERE name='customers'")
    if legacy:
        ui.note("Your original industrial data (customers, leads, equipment ...) is preserved: see Legacy Data. The previous app still runs via legacy_app.py.")
