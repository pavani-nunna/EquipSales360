"""AI-Powered Market & Territory Intelligence page (4 tabs)."""
import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header
from services import territory_intel as ti

PRIORITY_TONE = {"High": "success", "Medium": "info", "Low": "neutral", "Not scored": "neutral"}
crore = lambda v: f"INR {v / 10_000_000:,.1f} Cr"


def _pick(territories, key):
    return st.selectbox("Territory", [t["id"] for t in territories], key=key,
                        format_func=lambda i: next(t["territory_name"] for t in territories if t["id"] == i))


def render(ctx):
    header(ctx, "Market & Territory Intelligence", "Where is the demand, how ready are customers, which solutions fit, and how should we approach them?", "map")
    c = ctx.conn
    terrs = ti.get_all_territories(c)
    tab1, tab2, tab3, tab4 = st.tabs(["Territory Opportunity Overview", "Customer & Market Discovery", "AI Solution Demand Matrix", "AI Sales Strategy & Playbook"])

    with tab1:
        _overview(ctx, terrs)
    with tab2:
        _discovery(ctx, terrs)
    with tab3:
        _matrix(ctx, terrs)
    with tab4:
        _strategy(ctx, terrs)


def _overview(ctx, terrs):
    s = ti.summary_stats(terrs)
    ui.note("The Opportunity Index (0-100) = 50% addressable demand (full at INR 50 Cr) + 20% active-account density (full at 100 accounts) + 30% AI readiness. "
            "It ranks territories for attention; it is not a sales forecast." + (" Figures in this workspace are illustrative demonstration data." if ctx.is_demo else ""))
    ui.kpi_grid([ui.kpi("Total addressable demand", crore(s["total_demand"]), "trending"),
                 ui.kpi("Average opportunity score", "n/a" if s["avg_score"] is None else s["avg_score"], "gauge"),
                 ui.kpi(f"High-priority territories (>= {ti.HIGH_PRIORITY:g})", s["high_priority"], "target", tone="success" if s["high_priority"] else "default")], 3)
    if terrs:
        import pandas as pd
        import plotly.express as px
        df = pd.DataFrame([{"Territory": t["territory_name"], "Opportunity score": t["opportunity_score"], "AI readiness": t["ai_readiness_score"],
                            "Demand (INR Cr)": round(t["addressable_demand_inr"] / 1e7, 1), "Accounts": t["active_accounts"]} for t in terrs])
        fig = px.bar(df, x="Opportunity score", y="Territory", orientation="h", color="AI readiness", color_continuous_scale=["#F9D9B0", "#F28C28", "#1F3A5F"],
                     hover_data=["Demand (INR Cr)", "Accounts"], range_x=[0, 100])
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig)
        ui.table(["Territory", "Region", "Industry", "Accounts", "Demand", "AI readiness", "Score", "Priority"],
                 [[t["territory_name"], t["region"], t["primary_industry"], t["active_accounts"], crore(t["addressable_demand_inr"]), f"{t['ai_readiness_score']:g}",
                   t["opportunity_score"], ui.pill(t["priority"], PRIORITY_TONE[t["priority"]])] for t in terrs], num_cols=(3, 4, 5, 6))
    else:
        ui.empty_state("No territories yet", "Add one below. The demonstration workspace has five illustrative territories.")
    if edit_guard(ctx):
        names = ["(new territory)"] + [t["territory_name"] for t in terrs]
        pick = st.selectbox("Add or update", names, key="ti_pick")
        cur = next((t for t in terrs if t["territory_name"] == pick), {})
        with st.form(f"ti_form_{pick}"):
            ui.form_section("Add / update territory")
            name = st.text_input("Territory name*", value=cur.get("territory_name", ""), disabled=bool(cur))
            a, b = st.columns(2)
            region = a.text_input("Region / state", value=cur.get("region") or "")
            industry = b.text_input("Primary industry", value=cur.get("primary_industry") or "")
            a, b, d = st.columns(3)
            accounts = a.number_input("Active accounts", 0, 1_000_000, int(cur.get("active_accounts") or 0))
            demand = b.number_input("Addressable demand (INR)", 0.0, 1e13, float(cur.get("addressable_demand_inr") or 0.0), step=1_000_000.0)
            ready = d.number_input("AI readiness (0-100)", 0.0, 100.0, float(cur.get("ai_readiness_score") or 0.0))
            pains = st.text_area("Top pain points (separate with semicolons)", value=cur.get("top_pain_points") or "")
            sols = st.text_area("Recommended solution categories", value=cur.get("recommended_ai_solutions") or "")
            if st.form_submit_button("Save territory"):
                ok, _ = attempt(ti.upsert_territory, ctx.conn, ctx.actor, {"territory_name": name or cur.get("territory_name"), "region": region, "primary_industry": industry,
                                                                       "active_accounts": accounts, "addressable_demand_inr": demand, "ai_readiness_score": ready,
                                                                       "top_pain_points": pains, "recommended_ai_solutions": sols}, success="Territory saved; the opportunity score was recalculated.")
                if ok:
                    st.rerun()


def _discovery(ctx, terrs):
    if not terrs:
        ui.empty_state("No territories to explore")
    else:
        a, b = st.columns(2)
        region = a.selectbox("Region", ["All"] + sorted({t["region"] for t in terrs if t["region"]}))
        ind = b.selectbox("Primary industry", ["All"] + sorted({t["primary_industry"] for t in terrs if t["primary_industry"]}))
        shown = [t for t in terrs if (region == "All" or t["region"] == region) and (ind == "All" or t["primary_industry"] == ind)]
        if not shown:
            ui.empty_state("No territory matches these filters")
        for t in shown:
            per = t["addressable_demand_inr"] / t["active_accounts"] if t["active_accounts"] else None
            ui.record_card(t["territory_name"], f"Territory #{t['id']}", f"{t['region'] or '-'} - {t['primary_industry'] or '-'}",
                           badges=[ui.pill(f"{t['priority']} priority", PRIORITY_TONE[t["priority"]])],
                           fields=[("Active accounts", t["active_accounts"]), ("Demand per account", "n/a" if per is None else f"INR {per / 100000:,.1f} lakh"),
                                   ("AI readiness", f"{t['ai_readiness_score']:g} / 100"), ("Opportunity score", t["opportunity_score"])],
                           blocks=[("Operational bottlenecks (top pain points)", t["top_pain_points"]), ("Recommended solution categories", t["recommended_ai_solutions"])])
    legacy = ti.legacy_context(ctx.conn)
    ui.subhead("Your existing territory records (read-only, from the original app)")
    if legacy:
        ui.table(["Territory", "State", "District", "Customers", "Leads", "Open pipeline", "This year's target"],
                 [[t["territory_name"], t["state"], t["district"], t["customers"], t["leads"], f"INR {t['pipeline_inr']:,.0f}", f"INR {t['target_inr']:,.0f}"] for t in legacy], num_cols=(3, 4, 5, 6))
        st.caption("Read directly from your original tables; nothing is changed. To model a legacy territory here, add it above with its own demand and readiness figures.")
    else:
        st.caption("No original territory records in this workspace.")


def _matrix(ctx, terrs):
    if not terrs:
        ui.empty_state("No territories yet")
        return
    tid = _pick(terrs, "ti_matrix_terr")
    ui.note("Solutions come only from your Solution Marketplace catalogue. ROI and payback are ESTIMATES per customer from the assumptions below, identical for every solution unless a cost is recorded for it. Replace them with real quotes and customer data.", "warn")
    with st.expander("Edit the illustrative assumptions", expanded=False):
        d = ti.DEFAULT_ASSUMPTIONS
        a, b, c3 = st.columns(3)
        assume = {"avoidable_loss_per_customer": a.number_input("Avoidable annual loss per customer (INR)", 0.0, 1e12, d["avoidable_loss_per_customer"], step=100000.0),
                  "benefit_capture_pct": b.slider("Share of that loss the solution avoids (%)", 0, 100, int(d["benefit_capture_pct"])),
                  "realisation_pct": c3.slider("Share of benefit actually realised (%)", 0, 100, int(d["realisation_pct"]))}
        a, b = st.columns(2)
        assume["default_one_time_cost"] = a.number_input("One-time cost if none recorded (INR)", 0.0, 1e12, d["default_one_time_cost"], step=50000.0)
        assume["default_annual_cost"] = b.number_input("Annual running cost (INR)", 0.0, 1e12, d["default_annual_cost"], step=50000.0)
    ok, ranked = attempt(ti.analyze_solution_demand, ctx.conn, tid, assume)
    if not ok:
        return
    if not ranked:
        ui.empty_state("No catalogue solution matches this territory's pain points", "Add or load solutions in Solution Marketplace, or refine the territory's pain points.")
        return
    fmt = lambda v, suf="": "n/a" if v is None else f"{v}{suf}"
    pay = lambda v: "not within 3 years" if v is None else f"{v} months"
    rows_ = []
    for r in ranked:
        i = r["impact"]
        rows_.append([r["name"], r["kind"], r["fit_score"], ui.label_pill(r["verification_status"]),
                      "n/a" if not i else f"{fmt(i['expected_roi_pct'], '%')} / {pay(i['expected_payback_months'])}",
                      "n/a" if not i else f"{fmt(i['conservative_roi_pct'], '%')} / {pay(i['conservative_payback_months'])}"])
    ui.table(["Solution", "Type", "Fit (0-100)", "Information status", "Expected ROI / payback (3-yr, estimate)", "Conservative ROI / payback"], rows_, num_cols=(2,))
    for r in ranked:
        with st.expander(f"Why: {r['name']}"):
            for w in r["why"]:
                st.write("- " + w)
            if r["impact"]:
                st.caption(r["impact"]["label"] + "; " + r["impact"]["cost_note"] + ".")


def _strategy(ctx, terrs):
    if not terrs:
        ui.empty_state("No territories yet")
        return
    a, b = st.columns(2)
    with a:
        tid = _pick(terrs, "ti_strat_terr")
    persona = b.selectbox("Buyer persona", ti.PERSONAS, key="ti_persona")
    if st.button("Generate sales brief", key="ti_generate"):
        ok, res = attempt(ti.generate_sales_strategy, ctx.conn, tid, persona, actor_name=ctx.actor.name)
        if ok:
            st.session_state["ti_strategy"] = res
    res = st.session_state.get("ti_strategy")
    if not res:
        st.caption("Choose a territory and persona, then generate. Works offline; a live AI provider is used only if you configured one in Settings.")
        return
    ui.note(res["notice"] + " " + res["review_note"], "warn" if res["mode"] != "live" else "info")
    ui.subhead("1. Executive value proposition")
    st.write(res["value_proposition"])
    ui.subhead("2. Top 3 consultative discovery questions")
    for i, q in enumerate(res["discovery_questions"], 1):
        st.write(f"{i}. {q}")
    ui.subhead("3. Tailored outreach message (email / LinkedIn)")
    st.code(f"Subject: {res['outreach']['subject']}\n\n{res['outreach']['body']}", language=None, wrap_lines=True)
    ui.subhead("4. Recommended next sales action")
    st.write(res["next_action"])
    full = ti.strategy_as_text(res)
    st.download_button("Download brief (.txt)", full.encode("utf-8"), f"sales_brief_{res['territory'][:30].replace(' ', '_')}.txt", "text/plain", key="ti_dl")
    with st.expander("Copy the whole brief"):
        st.code(full, language=None, wrap_lines=True)
    if ctx.can("edit") and st.button("Save value proposition as this territory's strategy summary", key="ti_save_summary"):
        attempt(ti.save_strategy_summary, ctx.conn, ctx.actor, tid, res["value_proposition"], success="Saved to the territory record.")
