import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header, problem_picker
from services import scoring
from services.constants import CLASS_TONE, CRITERIA, PROBLEM_NATURES

EVIDENCE = ["Measured data", "Documented evidence", "Estimated", "Opinion / unvalidated"]


def render(ctx):
    header(ctx, "AI Opportunity Assessment", "Is AI actually the right tool? Ten criteria, a transparent rule set and an honest classification.", "target")
    p = problem_picker(ctx)
    if not p:
        return
    ui.note("The classification never uses the wish to use AI. Traditional automation or process improvement is often the better answer, and this tool will say so.")
    cur = scoring.latest_assessment(ctx.conn, p["id"])
    if cur:
        _show(cur)
    if edit_guard(ctx):
        with st.form(f"assess_{p['id']}"):
            ui.form_section("New assessment (creates a new version)")
            nature = st.selectbox("What is the nature of the problem?", PROBLEM_NATURES,
                                  index=PROBLEM_NATURES.index(cur["problem_nature"]) if cur else 0)
            scores = {}
            cols = st.columns(2)
            for i, (key, label, helptext) in enumerate(CRITERIA):
                default = cur[f"s_{key}"] if cur else 0
                scores[key] = cols[i % 2].select_slider(label, options=[0, 1, 2, 3, 4, 5], value=default, help=helptext + " 0 = unknown.")
            basis = st.selectbox("What is the evidence behind these scores?", EVIDENCE, index=2)
            if st.form_submit_button("Run assessment"):
                ok, res = attempt(scoring.save_assessment, ctx.conn, ctx.actor, p["id"], nature, scores, basis, success="Assessment saved.")
                if ok:
                    st.rerun()
    hist = scoring.assessment_history(ctx.conn, p["id"])
    if len(hist) > 1:
        ui.subhead("Earlier versions")
        ui.table(["Version", "Classification", "Score", "Confidence", "By", "When"],
                 [[h["version"], h["classification"], f"{h['total_percent']}%", h["confidence"], h["created_by"], h["created_at"]] for h in hist])


def _show(a):
    ui.record_card(a["classification"], f"Assessment v{a['version']}", a["problem_nature"], badges=[ui.pill(a["classification"], CLASS_TONE[a["classification"]]), f"Confidence: {a['confidence']}"],
                   fields=[("Score", f"{a['total_percent']}%"), ("Evidence basis", a["evidence_basis"]), ("Assessed by", a["created_by"])],
                   blocks=[("Why this result", a["rationale"]), ("Assumptions", a["assumptions"]), ("Missing information", a["missing_info"] or "None")])
