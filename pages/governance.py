import streamlit as st

import ui_theme as ui
from components.common import attempt, header
from services import audit, governance
from services.constants import DECISION_TYPES

TONE = {"Pending": "warning", "Approved": "success", "Rejected": "danger", "Evidence requested": "info", "Modified": "brand"}


def render(ctx):
    header(ctx, "Human Decision & AI Governance Centre", "Recommendations wait here for a person. The AI never approves, signs, pays or accepts risk.", "shield")
    c = ctx.conn
    st_ = governance.statistics(c)
    f = lambda v: "n/a" if v is None else f"{v}%"
    ui.kpi_grid([ui.kpi("Pending", st_["pending"], "clock", tone="warning" if st_["pending"] else "default"), ui.kpi("Approved", f"{st_['approved']} ({f(st_['accept_rate'])})", "check"),
                 ui.kpi("Modified", f"{st_['modified']} ({f(st_['modify_rate'])})", "layers"), ui.kpi("Rejected", f"{st_['rejected']} ({f(st_['reject_rate'])})", "alert")], 4)
    st.caption(st_["note"])
    tab_q, tab_all, tab_audit = st.tabs(["Needs a decision", "All decisions", "Audit trail"])
    with tab_q:
        pending = governance.list_decisions(c, status="Pending") + governance.list_decisions(c, status="Evidence requested")
        if not pending:
            ui.empty_state("Nothing waiting for a decision")
        if not ctx.can("decide"):
            ui.note(f"Your role ({ctx.actor.role}) cannot decide. Choose Approver or Administrator in the sidebar to decide.", "warn")
        for d in pending:
            with st.expander(f"#{d['id']} {d['title']} - {d['status']}", expanded=True):
                st.markdown(f"**Type:** {DECISION_TYPES[d['decision_type']]}  \n**Requested by:** {d['requested_by']} on {d['requested_at']}")
                st.markdown(f"**Recommendation:** {d['recommendation']}")
                st.markdown(f"**Evidence:** {d['evidence'] or 'none supplied'}")
                st.markdown(f"**Assumptions:** {d['assumptions'] or 'none stated'}")
                if d["status"] == "Evidence requested":
                    st.info(f"Evidence was requested: {d['reason']}")
                    if ctx.can("edit"):
                        ev = st.text_area("Add evidence", key=f"ev_{d['id']}")
                        if st.button("Resubmit with evidence", key=f"rs_{d['id']}"):
                            ok, _ = attempt(governance.resubmit_after_evidence, c, ctx.actor, d["id"], ev, success="Resubmitted.")
                            if ok:
                                st.rerun()
                    continue
                if ctx.can("decide"):
                    reason = st.text_area("Your reason (required)", key=f"re_{d['id']}")
                    mod = st.text_input("Modified terms (only when modifying)", key=f"mo_{d['id']}")
                    cm = st.text_input("Comments", key=f"cm_{d['id']}")
                    cols = st.columns(4)
                    for col, (label, verdict) in zip(cols, [("Approve", "approve"), ("Reject", "reject"), ("Request evidence", "request_evidence"), ("Modify", "modify")]):
                        if col.button(label, key=f"{verdict}_{d['id']}"):
                            ok, _ = attempt(governance.decide, c, ctx.actor, d["id"], verdict, reason, cm or None, mod or None, success=f"Recorded: {label}.")
                            if ok:
                                st.rerun()
    with tab_all:
        ds = governance.list_decisions(c)
        ui.table(["#", "Type", "Title", "Status", "Decided by", "Reason", "Outcome"], [[d["id"], DECISION_TYPES[d["decision_type"]], d["title"], ui.pill(d["status"], TONE[d["status"]]), d["decided_by"], d["reason"], d["outcome"]] for d in ds]) if ds else ui.empty_state("No decisions yet")
        done = [d for d in ds if d["status"] != "Pending" and not d["outcome"]]
        if done and ctx.can("edit"):
            pick = st.selectbox("Record what happened after a decision", [d["id"] for d in done], format_func=lambda i: next(f"#{d['id']} {d['title']}" for d in done if d["id"] == i))
            out = st.text_area("Outcome")
            if st.button("Save outcome", key="save_outcome"):
                ok, _ = attempt(governance.record_outcome, c, ctx.actor, pick, out, success="Outcome recorded.")
                if ok:
                    st.rerun()
    with tab_audit:
        ok, bad = audit.verify_chain(c)
        (st.success if ok else st.error)("Audit chain verified: no entry has been altered." if ok else f"Audit chain BROKEN at entry {bad}.")
        es = audit.entries(c, 300)
        ui.table(["#", "When", "Who", "Role", "Action", "Entity"], [[e["id"], e["ts"], e["actor"], e["actor_role"], e["action"], f"{e['entity_type']} {e['entity_id']}"] for e in es])
