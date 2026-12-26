import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header, problem_picker
from services import finance, marketplace as mk

N = lambda label, key, **kw: st.number_input(label, min_value=0.0, step=1000.0, key=key, **kw)


def render(ctx):
    header(ctx, "AI Business Case & ROI", "Three scenarios, three-year cost of ownership, and every assumption on the page.", "calculator")
    p = problem_picker(ctx)
    if not p:
        return
    c = ctx.conn
    ui.note("Figures are estimates built from your inputs. They are not forecasts. Enter only numbers you can source, and state their basis.")
    if edit_guard(ctx):
        sols = mk.list_solutions(c)
        with st.form("bc_form"):
            title = st.text_input("Business case title*", value=f"Business case: {p['title']}")
            sid = st.selectbox("Solution (optional)", [None] + [s["id"] for s in sols], format_func=lambda i: "None / not chosen" if i is None else next(s["name"] for s in sols if s["id"] == i))
            ui.form_section("One-time costs (INR)")
            cols = st.columns(3)
            inp = {k: cols[i % 3].number_input(finance.LABELS[k], min_value=0.0, step=1000.0, key=f"bc_{k}") for i, k in enumerate(finance.ONE_TIME)}
            ui.form_section("Recurring costs per year (INR)")
            cols = st.columns(3)
            inp.update({k: cols[i % 3].number_input(finance.LABELS[k], min_value=0.0, step=1000.0, key=f"bc_{k}") for i, k in enumerate(finance.RECURRING)})
            ui.form_section("Benefits per year at full run-rate")
            a, b, c3, d = st.columns(4)
            inp["downtime_hours_avoided"] = a.number_input("Downtime hours avoided", min_value=0.0, key="bc_dh")
            inp["cost_per_downtime_hour"] = b.number_input("Cost per downtime hour (INR)", min_value=0.0, step=1000.0, key="bc_cdh")
            inp["labour_hours_saved"] = c3.number_input("Labour hours saved", min_value=0.0, key="bc_lh")
            inp["labour_cost_per_hour"] = d.number_input("Labour cost per hour (INR)", min_value=0.0, step=50.0, key="bc_lc")
            a, b, c3 = st.columns(3)
            inp["quality_savings"] = a.number_input("Quality / scrap savings (INR)", min_value=0.0, step=1000.0, key="bc_q")
            inp["maintenance_savings"] = b.number_input("Maintenance savings (INR)", min_value=0.0, step=1000.0, key="bc_m")
            inp["other_benefit"] = c3.number_input("Other benefit (INR)", min_value=0.0, step=1000.0, key="bc_o")
            ui.form_section("Realisation and scenarios")
            a, b, c3 = st.columns(3)
            inp["realisation_pct"] = a.slider("Share of benefits actually realised (%)", 0, 100, 70)
            inp["year1_ramp_pct"] = b.slider("Share of benefits achieved in year 1 (%)", 0, 100, 50)
            inp["discount_rate_pct"] = c3.number_input("Discount rate for NPV (%, 0 = skip)", 0.0, 100.0, 0.0)
            basis_note = st.text_input("Basis of the main figures (e.g. 'finance records 2025', 'estimate by maintenance lead')")
            st.caption("Scenario multipliers: Conservative benefits x0.6 / costs x1.2; Expected x1 / x1; Optimistic benefits x1.3 / costs x0.9.")
            if st.form_submit_button("Calculate and save"):
                inp["basis"] = {"main figures": basis_note or "not stated"}
                ok, res = attempt(finance.save_business_case, c, ctx.actor, p["id"], title, inp, sid, success="Business case saved.")
                if ok:
                    st.rerun()
    cases = finance.list_business_cases(c, p["id"])
    if not cases:
        ui.empty_state("No business case yet")
        return
    pick = st.selectbox("Saved business cases", [x["id"] for x in cases], format_func=lambda i: next(f"{x['title']} (v{x['version']}, {x['created_at']})" for x in cases if x["id"] == i))
    bc = finance.load_business_case(c, pick)
    r = bc["results"]
    f = lambda v: "n/a" if v is None else f"{v:,.0f}"
    pay = lambda s: "not within 3 years" if r[s]["payback_months"] is None else f"{r[s]['payback_months']} months"
    ui.table(["Measure (INR, estimates)", "Conservative", "Expected", "Optimistic"], [
        ["One-time cost", *[f(r[s]["one_time_cost"]) for s in r]], ["Recurring cost / year", *[f(r[s]["recurring_annual_cost"]) for s in r]],
        ["3-year total cost of ownership", *[f(r[s]["tco_3yr"]) for s in r]], ["3-year benefit", *[f(r[s]["total_benefit_3yr"]) for s in r]],
        ["3-year net benefit", *[f(r[s]["net_benefit_3yr"]) for s in r]],
        ["ROI", *["n/a" if r[s]["roi_pct"] is None else f"{r[s]['roi_pct']}%" for s in r]], ["Payback", *[pay(s) for s in r]],
        ["Benefit fall that wipes out net benefit", *["n/a" if r[s]["benefit_drop_to_breakeven_pct"] is None else f"{r[s]['benefit_drop_to_breakeven_pct']}%" for s in r]],
    ], num_cols=(1, 2, 3))
    ui.checklist(bc["assumptions"], "Assumptions behind these numbers")
