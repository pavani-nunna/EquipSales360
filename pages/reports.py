import streamlit as st

import ui_theme as ui
from components.common import attempt, header, problem_picker
from reports import builders, export


def render(ctx):
    header(ctx, "AI Transformation Reports", "Eleven report types with CSV and PDF export. Every section says whether it is fact, assumption, estimate or simulated.", "chart")
    p = problem_picker(ctx)
    if not p:
        return
    key = st.selectbox("Report", list(builders.REPORT_TYPES), format_func=builders.REPORT_TYPES.get)
    ok, rep = attempt(builders.build, ctx.conn, key, p["id"], ctx.is_demo)
    if not ok:
        return
    ui.subhead(rep["title"])
    st.caption(f"{rep['subtitle']} - generated {rep['generated']}")
    for s in rep["sections"]:
        st.markdown(f"**{s['heading']}**  \n`{s['label']}`")
        for para in s["paragraphs"]:
            if para:
                st.write(para)
        for t in s["tables"]:
            ui.table(t["headers"], t["rows"], strong_cols=()) if t["rows"] else st.caption("(no records)")
    a, b = st.columns(2)
    stem = f"{key}_problem_{p['id']}"
    a.download_button("Download CSV", export.to_csv(rep), f"{stem}.csv", "text/csv", key="dl_csv")
    ok, pdf = attempt(export.to_pdf, rep)
    if ok:
        b.download_button("Download PDF", pdf, f"{stem}.pdf", "application/pdf", key="dl_pdf")
