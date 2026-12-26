import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header
from services import discovery, readiness
from services.constants import READINESS_CATEGORIES


def render(ctx):
    header(ctx, "AI Readiness", "Twelve organisational categories. Low scores point to what to fix before investing.", "gauge")
    orgs = discovery.list_organisations(ctx.conn)
    if not orgs:
        ui.empty_state("No organisations", "Add one in Business Discovery.")
        return
    oid = st.selectbox("Organisation", [o["id"] for o in orgs], format_func=lambda i: next(o["name"] for o in orgs if o["id"] == i))
    cur = readiness.latest_readiness(ctx.conn, oid)
    if cur:
        r = cur["result"]
        ui.kpi_grid([ui.kpi("Readiness score", f"{r['percent']}%", "gauge"), ui.kpi("Band", r["band"], "shield"), ui.kpi("Categories below 3", len(r["gaps"]), "alert", tone="warning" if r["gaps"] else "default")], 3)
        ui.panel(ui.bars_html([(k, v, f"{v}/5" if v else "unknown") for k, v in r["scores"].items()], show_pct=False), "Scores by category", f"Assessed {cur['created_at']} by {cur['created_by']}")
        ui.checklist(r["explanation"], "How this score was reached")
        if r["actions"]:
            ui.subhead("Priority actions for the weakest categories")
            ui.table(["Category", "Score", "Suggested action"], [[a["category"], a["score"], a["action"]] for a in r["actions"]])
    else:
        ui.empty_state("No readiness assessment yet")
    if edit_guard(ctx):
        with st.form(f"ready_{oid}"):
            ui.form_section("New readiness assessment (0 = unknown)")
            sc, cols = {}, st.columns(2)
            for i, cat in enumerate(READINESS_CATEGORIES):
                sc[cat] = cols[i % 2].select_slider(cat, [0, 1, 2, 3, 4, 5], value=cur["result"]["scores"][cat] if cur else 0)
            if st.form_submit_button("Save readiness assessment"):
                ok, _ = attempt(readiness.save_readiness, ctx.conn, ctx.actor, oid, sc, success="Readiness saved.")
                if ok:
                    st.rerun()
