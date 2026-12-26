import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header, problem_picker
from pages.adoption import project_for
from services import monitoring
from services.constants import DATA_LABELS


def render(ctx):
    header(ctx, "AI Performance & Reliability Monitor", "Reliability is only claimed when the sample supports it.", "activity")
    c = ctx.conn
    p = problem_picker(ctx)
    if not p:
        return
    prj = project_for(ctx, p)
    if not prj:
        ui.empty_state("No project yet", "Create one in Project Management.")
        return
    m = monitoring.summarise(c, prj["id"])
    if m:
        lab = ", ".join(m["labels"])
        ui.note(f"Data labels: {lab}. Sample size: {m['sample_size']} labelled cases.", "brand" if "simulated" in lab else "info")
        fmt = lambda v: "n/a" if v is None else f"{v:.0%}"
        sub = lambda v: "insufficient sample" if v is None else None
        ui.kpi_grid([ui.kpi("Precision", fmt(m["precision"]), "target", sub=sub(m["precision"])), ui.kpi("Recall", fmt(m["recall"]), "search", sub=sub(m["recall"])),
                     ui.kpi("False-alarm rate", fmt(m["false_alarm_rate"]), "alert", sub=sub(m["false_alarm_rate"])), ui.kpi("Human override rate", fmt(m["human_correction_rate"]), "users", sub=sub(m["human_correction_rate"]))], 4)
        for s in m["statements"]:
            st.info(s)
        for a in m["alerts"]:
            st.warning(a)
        ci = m.get("ci")
        if ci:
            st.caption("95% confidence intervals (Wilson): " + "; ".join(f"{k} {v[0]:.0%}-{v[1]:.0%}" for k, v in ci.items() if v))
        recs = monitoring.records(c, prj["id"])
        ui.table(["Period", "TP", "FP", "TN", "FN", "Alerts", "Overrides", "Downtime h", "Label"],
                 [[r["period_label"], r["tp"], r["fp"], r["tn"], r["fn"], r["alerts_raised"], r["human_overrides"], r["downtime_hours"], r["data_label"]] for r in recs], num_cols=(1, 2, 3, 4, 5, 6))
    else:
        ui.empty_state("No performance records yet")
    if edit_guard(ctx):
        with st.form("perf_form", clear_on_submit=True):
            ui.form_section("Record a monitoring period")
            per = st.text_input("Period label*")
            cols = st.columns(4)
            tp, fp, tn, fn = (cols[i].number_input(n, 0, 1_000_000, 0) for i, n in enumerate(["True positives", "False positives", "True negatives", "False negatives"]))
            cols = st.columns(3)
            al = cols[0].number_input("Alerts raised", 0, 1_000_000, 0)
            ov = cols[1].number_input("Alerts overridden by people", 0, 1_000_000, 0)
            dt = cols[2].number_input("Downtime hours (0 = unknown)", 0.0, 100000.0, 0.0)
            lab = st.selectbox("Data label", DATA_LABELS)
            notes = st.text_input("Notes")
            if st.form_submit_button("Save period"):
                ok, _ = attempt(monitoring.add_record, c, ctx.actor, prj["id"], per, tp, fp, tn, fn, al, ov, dt or None, notes, lab, success="Saved.")
                if ok:
                    st.rerun()
        with st.form("issue_form", clear_on_submit=True):
            ui.form_section("Log an issue")
            t = st.text_input("Issue*")
            sev = st.selectbox("Severity", ["Low", "Medium", "High", "Critical"])
            if st.form_submit_button("Add issue"):
                ok, _ = attempt(monitoring.add_issue, c, ctx.actor, prj["id"], t, sev, success="Logged.")
                if ok:
                    st.rerun()
    iss = monitoring.issues(c, prj["id"])
    if iss:
        ui.subhead("Issues")
        ui.table(["Issue", "Severity", "Status", "Logged"], [[i["title"], i["severity"], i["status"], i["created_at"]] for i in iss])
    vib = [r for r in c.execute("SELECT machine_id, day_index, rms_mm_s, condition_label FROM sample_vibration ORDER BY machine_id, day_index")]
    if vib:
        import pandas as pd
        import plotly.express as px
        df = pd.DataFrame([dict(r) for r in vib])
        ui.subhead("Sample vibration data (SIMULATED - demonstration only)")
        st.caption("Synthetic data generated for the demonstration. Only one failure occurs, which is far too few to validate any model.")
        fig = px.line(df, x="day_index", y="rms_mm_s", color="machine_id", labels={"day_index": "Day", "rms_mm_s": "Vibration RMS (mm/s)"})
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig)
