import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header, problem_picker
from services import projects
from services.constants import PROJECT_STAGES


def render(ctx):
    header(ctx, "AI Project & Opportunity Management", "Twelve stages. Human approvals cannot be skipped.", "briefcase")
    c = ctx.conn
    p = problem_picker(ctx)
    if not p:
        return
    prj = next((x for x in projects.list_projects(c) if x["problem_id"] == p["id"]), None)
    if not prj:
        ui.empty_state("No project for this problem yet")
        if edit_guard(ctx) and st.button("Create AI project", key="mk_prj"):
            ok, _ = attempt(projects.create_project, c, ctx.actor, p["id"], success="Project created.")
            if ok:
                st.rerun()
        return
    idx = PROJECT_STAGES.index(prj["stage"])
    ui.render('<div class="eq-stage-strip">' + "".join(
        f'<div class="eq-stage" style="--c:{"#F28C28" if i == idx else ("#2A9D8F" if i < idx else "#CBD5E1")}"><div class="eq-stage-name">{i + 1}. {ui.esc(s)}</div></div>'
        for i, s in enumerate(PROJECT_STAGES)) + "</div>")
    ui.kpi_grid([ui.kpi("Current stage", prj["stage"], "route"), ui.kpi("Owner", prj["owner"] or "-", "users"), ui.kpi("Stage", f"{idx + 1} of 12", "layers")], 3)
    if edit_guard(ctx):
        a, b = st.columns(2)
        if idx < len(PROJECT_STAGES) - 1:
            nxt = PROJECT_STAGES[idx + 1]
            with a:
                st.write(f"Next stage: **{nxt}**")
                note = st.text_input("Note (optional)", key="adv_note")
                if st.button(f"Advance to '{nxt}'", key="adv"):
                    ok, _ = attempt(projects.advance, c, ctx.actor, prj["id"], nxt, note, success=f"Moved to {nxt}.")
                    if ok:
                        st.rerun()
        if idx > 0:
            with b:
                back = st.selectbox("Move back to", PROJECT_STAGES[:idx], index=idx - 1, key="back_to")
                why = st.text_input("Reason (required)", key="back_why")
                if st.button("Move back", key="back"):
                    ok, _ = attempt(projects.advance, c, ctx.actor, prj["id"], back, why, success="Moved back.")
                    if ok:
                        st.rerun()
    ui.subhead("Stage history")
    ui.table(["From", "To", "By", "Note", "When"], [[h["from_stage"], h["to_stage"], h["changed_by"], h["note"], h["ts"]] for h in projects.stage_history(c, prj["id"])])
    ui.subhead("Risks")
    rs = projects.list_risks(c, project_id=prj["id"])
    ui.table(["Risk", "L", "I", "Score", "Status", "Mitigation"], [[r["title"], r["likelihood"], r["impact"], r["score"], r["status"], r["mitigation"]] for r in rs]) if rs else st.caption("No risks recorded.")
    if edit_guard(ctx):
        with st.form("risk_form", clear_on_submit=True):
            t = st.text_input("Risk*")
            a, b = st.columns(2)
            l = a.slider("Likelihood", 1, 5, 3)
            i = b.slider("Impact", 1, 5, 3)
            m = st.text_input("Mitigation")
            if st.form_submit_button("Add risk"):
                ok, _ = attempt(projects.add_risk, c, ctx.actor, t, l, i, problem_id=p["id"], project_id=prj["id"], mitigation=m, success="Risk added.")
                if ok:
                    st.rerun()
