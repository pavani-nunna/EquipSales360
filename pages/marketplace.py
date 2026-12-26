import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header
from services import marketplace as mk
from services.constants import VERIFICATION_STATUSES, PROBLEM_NATURES


def render(ctx):
    header(ctx, "AI Solution & Vendor Marketplace", "A catalogue you build and verify. The platform never invents vendors, prices or claims.", "store")
    ui.note("Every entry shows how reliable its information is. 'Sample information' entries are generic category descriptions written for this application, not vendor claims. Verify everything with the supplier.")
    c = ctx.conn
    a, b, d = st.columns([2, 2, 3])
    ver = a.selectbox("Verification status", ["All"] + VERIFICATION_STATUSES)
    cats = ["All"] + mk.categories(c)
    cat = b.selectbox("Category", cats)
    q = d.text_input("Search")
    sols = mk.list_solutions(c, None if ver == "All" else ver, None if cat == "All" else cat, q or None)
    if not sols:
        ui.empty_state("No solutions in the catalogue", "Add your own below, or load the generic sample categories.")
    for s in sols:
        cost = "not provided" if s["cost_low"] is None and s["cost_high"] is None else f"INR {s['cost_low'] or 0:,.0f} - {s['cost_high'] or 0:,.0f} ({s['cost_basis']})"
        ui.record_card(s["name"], f"Solution #{s['id']}", f"{s['category'] or 'Uncategorised'} - {s['provider'] or 'provider not recorded'}",
                       badges=[ui.label_pill(s["verification_status"]), s["maturity"] or "Maturity unknown"],
                       fields=[("Cost", cost), ("Data need", s["data_requirement_level"]), ("Effort", s["implementation_effort"]), ("Last reviewed", s["last_reviewed"])],
                       blocks=[("Description", s["description"]), ("Limitations", s["limitations"]), ("Risks", s["risks"]),
                               ("Human oversight", s["human_oversight_needs"]), ("Source", s["source_url"] or s["source_note"])])
    if edit_guard(ctx):
        if st.button("Load generic sample categories (no vendors, no prices)", key="load_samples"):
            ok, n = attempt(mk.load_sample_categories, c, ctx.actor)
            if ok:
                st.success(f"Added {n} sample categories.")
                st.rerun()
        with st.form("sol_form", clear_on_submit=True):
            ui.form_section("Add a solution")
            name = st.text_input("Name*")
            x, y = st.columns(2)
            category = x.text_input("Category")
            provider = y.text_input("Provider / vendor")
            suits = st.multiselect("Problem types it is intended for", PROBLEM_NATURES)
            desc = st.text_area("Description")
            use = st.text_area("Use cases")
            x, y = st.columns(2)
            inds = x.text_input("Industries (comma separated, or All)")
            deploy = y.text_input("Deployment model")
            dreq = st.text_area("Data requirements")
            x, y, z = st.columns(3)
            dlevel = x.selectbox("Data requirement level", ["", "Low", "Medium", "High"])
            effort = y.selectbox("Implementation effort", ["", "Low", "Medium", "High"])
            mat = z.selectbox("Maturity", ["", "Established", "Emerging", "Experimental"])
            integ = st.text_area("Integration needs")
            x, y, z = st.columns(3)
            lo = x.number_input("Cost low (INR, 0 = not provided)", min_value=0.0, step=10000.0)
            hi = y.number_input("Cost high (INR, 0 = not provided)", min_value=0.0, step=10000.0)
            cbasis = z.selectbox("Basis of cost", ["Unverified", "Estimated", "Based on supplied source", "Verified"])
            lim = st.text_area("Limitations")
            risks = st.text_area("Risks")
            over = st.text_area("Human oversight needs")
            x, y = st.columns(2)
            url = x.text_input("Source URL")
            snote = y.text_input("Source note")
            status = st.selectbox("Verification status", VERIFICATION_STATUSES, index=4)
            if st.form_submit_button("Add solution"):
                ok, _ = attempt(mk.add_solution, c, ctx.actor, name=name, category=category, provider=provider, suits_natures=", ".join(suits), description=desc,
                                use_cases=use, industries=inds, deployment_model=deploy, data_requirements=dreq,
                                data_requirement_level=dlevel or None, implementation_effort=effort or None, maturity=mat or None,
                                integration_needs=integ, cost_low=lo or None, cost_high=hi or None, cost_basis=cbasis, limitations=lim, risks=risks,
                                human_oversight_needs=over, source_url=url, source_note=snote, verification_status=status, success="Solution added.")
                if ok:
                    st.rerun()
