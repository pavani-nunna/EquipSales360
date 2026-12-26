"""Read-only view of the original industrial-sales data (nothing here writes)."""
import sqlite3

import streamlit as st

import ui_theme as ui
from components.common import header
from config.settings import MAIN_DB

LEGACY_TABLES = ["customers", "leads", "territories", "projects", "site_assessments", "equipment", "after_sales", "field_activities",
                 "monthly_sales_targets", "territory_monthly_sales_targets"]


def render(ctx):
    header(ctx, "Legacy Data (archive)", "Your original EquipSales360 records, preserved and read-only here.", "archive")
    ui.note("The previous 12-module industrial app is unchanged and still runs: python -m streamlit run legacy_app.py. This page only displays its records.")
    if ctx.is_demo:
        ui.empty_state("The demonstration workspace has no legacy data", "Switch to 'My workspace' to browse your original records.")
        return
    import pandas as pd
    conn = sqlite3.connect(f"file:{ctx.conn.execute('PRAGMA database_list').fetchone()[2]}?mode=ro", uri=True)
    try:
        present = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        tabs = [t for t in LEGACY_TABLES if t in present]
        if not tabs:
            ui.empty_state("No legacy tables found in this database")
            return
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tabs}
        ui.kpi_grid([ui.kpi(t.replace("_", " ").title(), counts[t], "archive") for t in tabs[:4]], 4)
        pick = st.selectbox("Table", tabs, format_func=lambda t: f"{t} ({counts[t]} rows)")
        df = pd.read_sql_query(f"SELECT * FROM {pick}", conn)
        if df.empty:
            ui.empty_state(f"'{pick}' has no records")
        else:
            st.dataframe(df, hide_index=True)
            st.download_button("Download this table as CSV", df.to_csv(index=False).encode("utf-8-sig"), f"legacy_{pick}.csv", "text/csv", key=f"dl_{pick}")
    finally:
        conn.close()
