import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header, problem_picker
from services import planner, projects


def render(ctx):
    header(ctx, "AI Adoption & Implementation Planner", "An editable 30/60/90-day plan. Starting implementation needs human approval of the plan.", "route")
    c = ctx.conn
    p = problem_picker(ctx)
    if not p:
        return
    prj = next((x for x in projects.list_projects(c) if x["problem_id"] == p["id"]), None)
    if not prj:
        ui.empty_state("Create a project first", "Use Project Management.")
        return
    plans = planner.plans_for(c, prj["id"])
    if not plans and edit_guard(ctx):
        if st.button("Create 30/60/90-day plan from template", key="mk_plan"):
            ok, _ = attempt(planner.create_plan, c, ctx.actor, prj["id"], success="Plan created from the editable template.")
            if ok:
                st.rerun()
    for pl in plans[:1]:
        pr = planner.progress(c, pl["id"])
        ui.kpi_grid([ui.kpi("Plan status", pl["status"], "shield", tone="success" if pl["status"] == "Approved" else "warning"),
                     ui.kpi("Tasks done", f"{pr['done']} / {pr['total']}", "check"), ui.kpi("Blocked", pr["blocked"], "alert")], 3)
        if pl["status"] == "Needs re-approval":
            ui.note("The plan changed after approval/submission, so it needs to be approved again.", "warn")
        ts = planner.tasks(c, pl["id"])
        for phase in planner.PHASES:
            ui.subhead(phase)
            for t in [x for x in ts if x["phase"] == phase]:
                cols = st.columns([5, 2, 2, 2])
                cols[0].write(t["title"] + (f"  _(owner: {t['owner']})_" if t["owner"] else ""))
                new = cols[1].selectbox("Status", planner.TASK_STATUSES, index=planner.TASK_STATUSES.index(t["status"]), key=f"ts_{t['id']}", label_visibility="collapsed")
                owner = cols[2].text_input("Owner", t["owner"] or "", key=f"to_{t['id']}", label_visibility="collapsed", placeholder="owner")
                if ctx.can("edit") and cols[3].button("Save", key=f"tsave_{t['id']}"):
                    fields = {"status": new}
                    if owner != (t["owner"] or ""):
                        fields["owner"] = owner or None
                    ok, _ = attempt(planner.update_task, c, ctx.actor, t["id"], **fields)
                    if ok:
                        st.rerun()
        if edit_guard(ctx):
            with st.form("task_add", clear_on_submit=True):
                ui.form_section("Add task")
                a, b, d = st.columns(3)
                ph = a.selectbox("Phase", planner.PHASES)
                ow = b.text_input("Owner")
                due = d.text_input("Due date (YYYY-MM-DD)")
                title = st.text_input("Task*")
                if st.form_submit_button("Add task"):
                    ok, _ = attempt(planner.add_task, c, ctx.actor, pl["id"], ph, title, ow or None, due or None, success="Task added (an approved plan will need re-approval).")
                    if ok:
                        st.rerun()
            if pl["status"] in ("Draft", "Needs re-approval", "Rejected") and st.button("Submit plan for human approval", key="sub_plan"):
                ok, _ = attempt(planner.submit_for_approval, c, ctx.actor, pl["id"], success="Submitted. An approver decides in the Human Decision Centre.")
                if ok:
                    st.rerun()
