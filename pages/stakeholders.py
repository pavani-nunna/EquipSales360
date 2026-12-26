from datetime import date

import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header, problem_picker
from pages.adoption import project_for
from services import adoption
from services.constants import DATA_LABELS


def render(ctx):
    header(ctx, "Stakeholder Engagement", "Who matters, how they feel, and what follow-ups are overdue.", "users")
    c = ctx.conn
    p = problem_picker(ctx)
    if not p:
        return
    prj = project_for(ctx, p)
    if not prj:
        ui.empty_state("No project yet", "Create one in Project Management.")
        return
    sh = adoption.stakeholders(c, prj["id"])
    od = adoption.overdue_actions(c, prj["id"])
    ui.kpi_grid([ui.kpi("Stakeholders", len(sh), "users"), ui.kpi("Influential but sceptical", sum(1 for s in sh if s["at_risk"]), "alert", tone="warning"),
                 ui.kpi("Overdue follow-ups", len(od), "clock", tone="warning" if od else "default")], 3)
    if sh:
        ui.table(["Name", "Role", "Influence", "Interest", "Attitude", "Approach", "Concerns", "Engagements", "Label"],
                 [[s["name"], s["role_title"], s["influence"], s["interest"], s["attitude"] + (" (at risk)" if s["at_risk"] else ""), s["quadrant"], s["concerns"], s["engagements"], s["data_label"]] for s in sh])
    for o in od:
        st.warning(f"Overdue: {o['stakeholder']} - {o['next_action']} (due {o['next_date']})")
    if edit_guard(ctx):
        l, r = st.columns(2)
        with l, st.form("sh_form", clear_on_submit=True):
            ui.form_section("Add stakeholder")
            n = st.text_input("Name*")
            role = st.text_input("Role / title")
            dep = st.text_input("Department")
            a, b = st.columns(2)
            inf = a.slider("Influence", 1, 5, 3)
            intr = b.slider("Interest", 1, 5, 3)
            att = st.selectbox("Attitude", adoption.ATTITUDES, index=5)
            con = st.text_area("Concerns")
            lab = st.selectbox("Data label", DATA_LABELS, key="sh_lab")
            if st.form_submit_button("Add stakeholder"):
                ok, _ = attempt(adoption.add_stakeholder, c, ctx.actor, prj["id"], n, inf, intr, role, dep, att, con, None, lab, success="Added.")
                if ok:
                    st.rerun()
        with r, st.form("eng_form", clear_on_submit=True):
            ui.form_section("Record engagement")
            if not sh:
                st.caption("Add a stakeholder first.")
            who = st.selectbox("Stakeholder", [s["id"] for s in sh], format_func=lambda i: next(s["name"] for s in sh if s["id"] == i)) if sh else None
            when = st.date_input("Date", value=date.today())
            ch = st.text_input("Channel")
            sm = st.text_area("What happened?*")
            na = st.text_input("Next action")
            nd = st.date_input("Next action due", value=None)
            if st.form_submit_button("Save engagement") and who:
                ok, _ = attempt(adoption.add_engagement, c, ctx.actor, who, when.isoformat(), sm, ch, None, na or None, nd.isoformat() if nd else None, success="Saved.")
                if ok:
                    st.rerun()
    eng = adoption.engagements(c, prj["id"])
    if eng:
        ui.subhead("Engagement log")
        ui.table(["Date", "Stakeholder", "Channel", "Summary", "Next action", "Due"], [[e["engaged_on"], e["stakeholder"], e["channel"], e["summary"], e["next_action"], e["next_date"]] for e in eng])
