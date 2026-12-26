import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header
from db.connection import rows
from services import discovery
from services.constants import INDUSTRIES


def render(ctx):
    c = ctx.conn
    header(ctx, "Business Problem Discovery", "Capture the business problem before thinking about any technology.", "search")
    tab_new, tab_list, tab_org = st.tabs(["New problem", "Problems & gaps", "Organisations"])

    with tab_org:
        orgs = discovery.list_organisations(c)
        ui.table(["Organisation", "Industry", "Size", "Location"], [[o["name"], o["industry"], o["size_band"], o["location"]] for o in orgs]) if orgs else ui.empty_state("No organisations", "Add one below.")
        if edit_guard(ctx):
            with st.form("org_form", clear_on_submit=True):
                ui.form_section("Add organisation")
                n = st.text_input("Organisation name*")
                a, b = st.columns(2)
                ind = a.selectbox("Industry", INDUSTRIES)
                size = b.selectbox("Size", ["Small", "Mid-size", "Large", "Unknown"])
                loc = a.text_input("Location")
                contact = b.text_input("Contact")
                if st.form_submit_button("Save organisation"):
                    ok, _ = attempt(discovery.create_organisation, c, ctx.actor, n, ind, size, loc, contact, success="Organisation saved.")
                    if ok:
                        st.rerun()
            legacy = _legacy_customers(c)
            if legacy:
                ui.subhead("Import from your legacy customers")
                st.caption(f"{len(legacy)} customer record(s) exist in your original database. Importing creates organisations; the original records are not changed.")
                if st.button("Import legacy customers as organisations", key="import_legacy"):
                    ok, res = attempt(discovery.import_legacy_customers, c, ctx.actor, legacy)
                    if ok:
                        st.success(f"Imported {res[0]}, skipped {res[1]} already imported.")

    with tab_new:
        orgs = discovery.list_organisations(c)
        if not orgs:
            ui.empty_state("Add an organisation first", "Use the Organisations tab.")
        elif edit_guard(ctx):
            with st.form("problem_form"):
                org = st.selectbox("Organisation*", [o["id"] for o in orgs], format_func=lambda i: next(o["name"] for o in orgs if o["id"] == i))
                title = st.text_input("Problem title*")
                desc = st.text_area("What is the problem?")
                a, b = st.columns(2)
                area = a.text_input("Process area")
                dept = b.text_input("Department")
                cur = st.text_area("How does the process work today?")
                pain = st.text_area("Pain points")
                a, b = st.columns(2)
                freq = a.text_input("How often does it happen?")
                urg = b.slider("Urgency (1 low - 5 high)", 1, 5, 3)
                impact = st.text_area("Business impact")
                a, b, c3 = st.columns(3)
                cost = a.number_input("Estimated annual cost of the problem (INR, 0 = unknown)", min_value=0.0, step=10000.0)
                basis = b.selectbox("Basis of that cost", ["Estimated", "Actual", "Unknown"])
                budget = c3.number_input("Budget available (INR, 0 = unknown)", min_value=0.0, step=10000.0)
                a, b = st.columns(2)
                data = a.selectbox("Is relevant data available?", ["Unknown", "None", "Limited", "Moderate", "Good"])
                pref = b.selectbox("Does the requester want AI?", ["Unsure", "Yes", "No"], help="Recorded for context only. It never influences the assessment.")
                ddesc = st.text_area("What data exists?")
                stake = st.text_area("Who is affected / involved?")
                cons = st.text_area("Constraints")
                succ = st.text_area("What would success look like?")
                if st.form_submit_button("Save problem"):
                    ok, pid = attempt(discovery.create_problem, c, ctx.actor, org, title, description=desc, process_area=area, department=dept,
                                      current_process=cur, pain_points=pain, frequency=freq, impact_description=impact,
                                      est_annual_cost=cost or None, cost_basis=basis if cost else "Unknown", data_available=data, data_description=ddesc,
                                      urgency=urg, stakeholders_text=stake, constraints_text=cons, success_criteria=succ, ai_preference=pref,
                                      budget=budget or None, success="Problem saved. Continue in Opportunity Assessment.")
                    if ok:
                        st.session_state["current_problem"] = pid

    with tab_list:
        probs = discovery.list_problems(c)
        if not probs:
            ui.empty_state("No problems recorded yet")
        for p in probs:
            gaps = discovery.discovery_gaps(p)
            ui.record_card(p["title"], f"Problem #{p['id']}", p["org_name"], badges=[f"Urgency {p['urgency']}" if p["urgency"] else "Urgency not set", ui.label_pill(p["cost_basis"])],
                           fields=[("Process area", p["process_area"]), ("Data available", p["data_available"]),
                                   ("Annual cost", "unknown" if p["est_annual_cost"] is None else f"INR {p['est_annual_cost']:,.0f}")],
                           blocks=[("Information still missing", ", ".join(gaps) if gaps else "None")])


def _legacy_customers(conn):
    try:
        return rows(conn, "SELECT id, company_name, category, location, contact_person FROM customers")
    except Exception:  # legacy table absent (e.g. demo workspace): nothing to import
        return []
