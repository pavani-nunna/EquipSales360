import streamlit as st

import ui_theme as ui
from components.common import attempt, edit_guard, header, problem_picker
from services import evaluation, marketplace as mk


def render(ctx):
    header(ctx, "Solution Evaluation & Comparison", "Score options side by side. The ranking is indicative; a human approver chooses.", "scale")
    p = problem_picker(ctx)
    if not p:
        return
    c = ctx.conn
    ui.note(evaluation.NOTE)
    sols = mk.list_solutions(c)
    if len(sols) < 1:
        ui.empty_state("No solutions to evaluate", "Add solutions in Solution Marketplace.")
        return
    if edit_guard(ctx):
        chosen = st.multiselect("Solutions to compare", [s["id"] for s in sols], format_func=lambda i: next(s["name"] for s in sols if s["id"] == i), key="eval_sel")
        name = st.text_input("Evaluation name", value="Solution comparison")
        if chosen:
            with st.form("eval_form"):
                weights, scores = {}, {sid: {} for sid in chosen}
                for crit, w in evaluation.DEFAULT_CRITERIA.items():
                    ui.subhead(crit)
                    cols = st.columns(len(chosen) + 1)
                    weights[crit] = cols[0].number_input("Weight", 0, 100, w, key=f"ew_{crit}")
                    for j, sid in enumerate(chosen, 1):
                        sname = next(s["name"] for s in sols if s["id"] == sid)
                        v = cols[j].select_slider(sname[:28], [0, 1, 2, 3, 4, 5], value=3, key=f"es_{crit}_{sid}", help="0-5; leave at 3 if neutral. Use 'Not scored' below to exclude.")
                        scores[sid][crit] = v
                skip = st.multiselect("Criteria to leave unscored (excluded from totals)", list(evaluation.DEFAULT_CRITERIA))
                if st.form_submit_button("Save evaluation"):
                    for sid in chosen:
                        for crit in skip:
                            scores[sid][crit] = None
                    ok, _ = attempt(evaluation.save_evaluation, c, ctx.actor, p["id"], name, scores, weights, success="Evaluation saved.")
                    if ok:
                        st.rerun()
    evs = evaluation.list_evaluations(c, p["id"])
    for e in evs:
        ev = evaluation.load_evaluation(c, e["id"])
        with st.expander(f"{ev['name']} - {ev['created_at']}", expanded=e is evs[0]):
            ui.table(["Solution", "Indicative score (0-100)", "Strong on", "Weak on", "Not scored"],
                     [[r["name"], r["total"], ", ".join(r["strengths"]), ", ".join(r["weaknesses"]), ", ".join(r["not_scored"])] for r in ev["ranking"]])
            for t in ev["trade_offs"]:
                st.write("- " + t)
            if ctx.can("edit"):
                names = {s["name"]: s["id"] for s in sols}
                pick = st.selectbox("Propose this solution for human decision", [r["name"] for r in ev["ranking"]], key=f"prop_{e['id']}")
                why = st.text_area("Reason for proposing it", key=f"why_{e['id']}")
                if st.button("Submit for decision", key=f"sub_{e['id']}"):
                    ok, _ = attempt(evaluation.submit_for_decision, c, ctx.actor, e["id"], names[pick], why,
                                    success="Submitted. An approver must decide in the Human Decision Centre. Nothing has been selected yet.")
