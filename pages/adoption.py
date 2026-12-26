import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header, problem_picker
from services import adoption, projects
from services.constants import DATA_LABELS


def project_for(ctx, p):
    return next((x for x in projects.list_projects(ctx.conn) if x["problem_id"] == p["id"]), None)


def render(ctx):
    header(ctx, "Customer & Employee Adoption and Success", "Are the intended users trained, using it, and satisfied? Records keep their data label.", "heart")
    p = problem_picker(ctx)
    if not p:
        return
    prj = project_for(ctx, p)
    if not prj:
        ui.empty_state("No project yet", "Create one in Project Management.")
        return
    s = adoption.adoption_summary(ctx.conn, prj["id"])
    if s:
        ui.kpi_grid([ui.kpi("Trained", f"{s['training_pct']}%", "check"), ui.kpi("Active users", f"{s['adoption_pct']}%", "users"),
                     ui.kpi("Avg satisfaction (1-5)", s["avg_satisfaction"] or "n/a", "heart"), ui.kpi("Support tickets", s["tickets"], "message")], 4)
        ui.note("Data labels in use: " + ", ".join(s["labels"]) + ". " + ("High resistance in: " + ", ".join(s["high_resistance_groups"]) if s["high_resistance_groups"] else "No group is marked high-resistance."))
        ui.table(["Group", "Headcount", "Trained", "Active", "Satisfaction", "Resistance", "Feedback", "Label"],
                 [[g["group_name"], g["headcount"], g["trained"], g["active_users"], g["satisfaction"], g["resistance"], g["feedback"], g["data_label"]] for g in s["groups"]], num_cols=(1, 2, 3))
    else:
        ui.empty_state("No adoption records yet")
    if edit_guard(ctx):
        with st.form("adopt_form", clear_on_submit=True):
            ui.form_section("Record adoption snapshot for a user group")
            a, b, d = st.columns(3)
            grp = a.text_input("User group*")
            hc = b.number_input("Headcount", 0, 100000, 0)
            tr = d.number_input("Trained", 0, 100000, 0)
            a, b, d = st.columns(3)
            act = a.number_input("Active users", 0, 100000, 0)
            sat = b.selectbox("Satisfaction (1-5, 0 = not recorded)", [0, 1, 2, 3, 4, 5])
            res = d.selectbox("Resistance", ["Unknown", "Low", "Medium", "High"])
            a, b = st.columns(2)
            tk = a.number_input("Support tickets", 0, 100000, 0)
            lab = b.selectbox("Data label", DATA_LABELS)
            fb = st.text_area("Feedback")
            if st.form_submit_button("Save snapshot"):
                ok, _ = attempt(adoption.add_adoption, ctx.conn, ctx.actor, prj["id"], grp, hc, tr, act, sat or None, res, tk, fb, lab, success="Saved.")
                if ok:
                    st.rerun()
