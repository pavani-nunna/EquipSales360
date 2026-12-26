import streamlit as st

import ui_theme as ui
from components.common import header, problem_picker
from services import marketplace as mk, matching, readiness, scoring


def render(ctx):
    header(ctx, "AI Solution Matching", "Which catalogue entries fit this problem on stated criteria? Explainable, adjustable, never final.", "sparkles")
    p = problem_picker(ctx)
    if not p:
        return
    c = ctx.conn
    sols = mk.list_solutions(c)
    if not sols:
        ui.empty_state("The catalogue is empty", "Add solutions in Solution Marketplace first.")
        return
    a = scoring.latest_assessment(c, p["id"])
    rd = readiness.latest_readiness(c, p["org_id"])
    ui.note(matching.DISCLAIMER)
    with st.expander("Adjust criteria weights (0 switches a criterion off)"):
        weights, cols = {}, st.columns(4)
        for i, (k, w) in enumerate(matching.DEFAULT_WEIGHTS.items()):
            weights[k] = cols[i % 4].number_input(matching.LABELS[k], 0, 100, w, key=f"w_{k}")
    budget = st.number_input("Budget (INR, 0 = unknown)", min_value=0.0, value=float(p["budget"] or 0), step=10000.0)
    if not a:
        st.warning("No assessment yet, so the problem-type criterion is excluded. Complete the assessment for a fuller match.")
    out = matching.match(p, sols, weights, rd["result"]["percent"] if rd else None, budget or None, a["problem_nature"] if a else None)
    for i, r in enumerate(out["results"], 1):
        s = r["solution"]
        total = "not computable" if r["total"] is None else f"{r['total']} / 100"
        label = "Highest match by the stated criteria - requires human review" if i == 1 and r["total"] is not None else f"Rank {i}"
        with st.expander(f"{i}. {s['name']} - {total}", expanded=i == 1):
            st.caption(label)
            ui.table(["Criterion", "Weight", "Score", "Why"], [[matching.LABELS[k], r["weights_used"][k], v[0], v[1]] for k, v in r["criteria"].items() if k in r["weights_used"]])
            if r["excluded"]:
                st.markdown("**Not assessed (excluded, not guessed):**")
                for k, why in r["excluded"].items():
                    st.write(f"- {matching.LABELS[k]}: {why}")
            if r["missing_requirements"]:
                st.markdown("**Missing requirements / gaps:**")
                for m in r["missing_requirements"]:
                    st.write(f"- {m}")
            st.markdown("**Questions to ask the vendor / source:**")
            for q in r["vendor_questions"]:
                st.write(f"- {q}")
            st.caption(f"Information status: {s['verification_status']}")
