import sqlite3
from pathlib import Path
from datetime import date

import streamlit as st

from ui_theme import (
    section_header, subhead, kpi, kpi_grid, panel, progress_html, table, pill, empty_state,
)


DB_PATH = Path(__file__).resolve().parent / "equipsales360.db"

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_sales_targets_table():
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS monthly_sales_targets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_year INTEGER NOT NULL,
                target_month INTEGER NOT NULL,
                target_amount REAL NOT NULL DEFAULT 0,
                achieved_amount REAL NOT NULL DEFAULT 0,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(target_year, target_month)
            )
            """
        )


def get_monthly_sales_target(target_year, target_month):
    initialize_sales_targets_table()
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT target_amount, achieved_amount
            FROM monthly_sales_targets
            WHERE target_year = ? AND target_month = ?
            """,
            (int(target_year), int(target_month)),
        ).fetchone()
    return dict(row) if row else None


def get_annual_sales_targets(target_year):
    initialize_sales_targets_table()
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT target_month, target_amount, achieved_amount
            FROM monthly_sales_targets
            WHERE target_year = ?
            ORDER BY target_month
            """,
            (int(target_year),),
        ).fetchall()
    return [dict(row) for row in rows]


def save_monthly_sales_target(target_year, target_month, target_amount, achieved_amount):
    initialize_sales_targets_table()
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO monthly_sales_targets
                (target_year, target_month, target_amount, achieved_amount, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(target_year, target_month)
            DO UPDATE SET
                target_amount = excluded.target_amount,
                achieved_amount = excluded.achieved_amount,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                int(target_year),
                int(target_month),
                float(target_amount),
                float(achieved_amount),
            ),
        )


def initialize_territory_sales_targets_table():

    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS territory_monthly_sales_targets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                territory_id INTEGER NOT NULL,
                target_year INTEGER NOT NULL,
                target_month INTEGER NOT NULL,
                target_amount REAL NOT NULL DEFAULT 0,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(territory_id, target_year, target_month),
                FOREIGN KEY (territory_id)
                    REFERENCES territories(id)
                    ON DELETE RESTRICT
            )
        """)


def get_territory_monthly_target(territory_id, target_year, target_month):

    initialize_territory_sales_targets_table()

    with get_connection() as connection:
        row = connection.execute("""
            SELECT target_amount
            FROM territory_monthly_sales_targets
            WHERE territory_id = ?
              AND target_year = ?
              AND target_month = ?
        """, (
            int(territory_id),
            int(target_year),
            int(target_month)
        )).fetchone()

    return dict(row) if row else None


def save_territory_monthly_target(
    territory_id, target_year, target_month, target_amount
):

    initialize_territory_sales_targets_table()

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO territory_monthly_sales_targets (
                territory_id,
                target_year,
                target_month,
                target_amount,
                updated_at
            )
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)

            ON CONFLICT(territory_id, target_year, target_month)
            DO UPDATE SET
                target_amount = excluded.target_amount,
                updated_at = CURRENT_TIMESTAMP
        """, (
            int(territory_id),
            int(target_year),
            int(target_month),
            float(target_amount)
        ))

def render_sales_target_tracking():
    initialize_sales_targets_table()

    section_header("Monthly sales target tracking", None, 6)
    st.caption(
        "Enter the assigned monthly target and actual achieved sales. "
        "These figures are stored separately from the opportunity pipeline."
    )

    today = date.today()
    col1, col2 = st.columns(2)
    with col1:
        selected_month_name = st.selectbox(
            "Target month",
            MONTH_NAMES,
            index=today.month - 1,
            key="sales_target_month",
        )
    with col2:
        selected_year = st.number_input(
            "Target year",
            min_value=2020,
            max_value=2100,
            value=today.year,
            step=1,
            key="sales_target_year",
        )

    selected_month = MONTH_NAMES.index(selected_month_name) + 1
    existing = get_monthly_sales_target(selected_year, selected_month)

    default_target = float(existing["target_amount"]) if existing else 0.0
    default_achieved = float(existing["achieved_amount"]) if existing else 0.0

    with st.form("monthly_sales_target_form"):
        target_amount = st.number_input(
            "Monthly sales target (₹)",
            min_value=0.0,
            value=default_target,
            step=100000.0,
            format="%.2f",
        )
        achieved_amount = st.number_input(
            "Actual sales achieved (₹)",
            min_value=0.0,
            value=default_achieved,
            step=100000.0,
            format="%.2f",
        )
        save_clicked = st.form_submit_button("Save monthly target", type="primary")

    if save_clicked:
        save_monthly_sales_target(
            selected_year,
            selected_month,
            target_amount,
            achieved_amount,
        )
        st.success("Monthly sales target saved.")
        st.rerun()

    achievement = (
        (achieved_amount / target_amount) * 100
        if target_amount > 0
        else 0.0
    )
    remaining = max(target_amount - achieved_amount, 0.0)

    st.caption(f"Selected period: {selected_month_name} {int(selected_year)}")
    kpi_grid([
        kpi("Target", f"₹{target_amount:,.0f}", "target"),
        kpi("Achieved", f"₹{achieved_amount:,.0f}", "check", "success"),
        kpi("Achievement", f"{achievement:.1f}%", "trending", "info"),
        kpi("Remaining to target", f"₹{remaining:,.0f}", "rupee", "warning"),
    ], cols=4)
    if target_amount > 0:
        panel(progress_html(min(achievement, 100.0), "Monthly achievement", f"{achievement:.1f}%"))
    else:
        empty_state(
            "No monthly target entered",
            "Enter a monthly target greater than zero to see achievement progress.",
            "target",
        )

    st.caption(
        "Actual sales achieved is entered manually. It is not automatically inferred "
        "from Won opportunities because the current lead records do not establish "
        "a verified order booking date or invoiced sales value."
    )

    section_header("Annual sales target summary", None, 7)

    annual_records = get_annual_sales_targets(selected_year)
    annual_target = sum(float(row["target_amount"] or 0) for row in annual_records)
    annual_achieved = sum(float(row["achieved_amount"] or 0) for row in annual_records)
    annual_achievement = (
        annual_achieved / annual_target * 100 if annual_target > 0 else 0.0
    )
    annual_remaining = max(annual_target - annual_achieved, 0.0)

    st.caption(f"Annual summary: {int(selected_year)}")
    kpi_grid([
        kpi("Recorded annual target", f"₹{annual_target:,.0f}", "target"),
        kpi("Annual sales achieved", f"₹{annual_achieved:,.0f}", "check", "success"),
        kpi("Annual achievement", f"{annual_achievement:.1f}%", "trending", "info"),
        kpi("Annual target remaining", f"₹{annual_remaining:,.0f}", "rupee", "warning"),
    ], cols=4)

    if annual_target > 0:
        panel(progress_html(min(annual_achievement, 100.0), "Annual achievement", f"{annual_achievement:.1f}%"))
    else:
        empty_state(
            "No annual summary yet",
            "Save monthly targets to build the annual summary. "
            "The annual figures are calculated from saved monthly records.",
            "chart",
        )

    subhead("Month-by-month performance")
    if annual_records:
        records_by_month = {
            int(row["target_month"]): row for row in annual_records
        }
        month_rows = []
        for month_number, month_name in enumerate(MONTH_NAMES, start=1):
            row = records_by_month.get(month_number)
            if row:
                month_target = float(row["target_amount"] or 0)
                month_achieved = float(row["achieved_amount"] or 0)
                month_pct = (
                    month_achieved / month_target * 100
                    if month_target > 0 else 0.0
                )
                month_rows.append([
                    month_name,
                    f"₹{month_target:,.0f}",
                    f"₹{month_achieved:,.0f}",
                    f"{month_pct:.1f}%",
                ])
            else:
                month_rows.append([month_name, "—", "—", pill("No monthly target saved", "neutral")])
        table(["Month", "Target", "Achieved", "Achievement"], month_rows, num_cols=(1, 2, 3))
    else:
        st.caption("No monthly target records are saved for this year yet.")


    section_header("Territory-wise monthly sales targets", None, 8)

    initialize_territory_sales_targets_table()

    with get_connection() as connection:
        territory_rows = connection.execute("""
            SELECT id, territory_name, state, district
            FROM territories
            ORDER BY territory_name
        """).fetchall()

    territory_options = [
        (
            f"{row['territory_name']} - {row['district']}, {row['state']}",
            row["id"]
        )
        for row in territory_rows
    ]

    if not territory_options:
        st.info(
            "Add a territory in Territory Intelligence "
            "before setting territory-wise targets."
        )

    else:
        selected_territory = st.selectbox(
            "Select territory for monthly target",
            territory_options,
            format_func=lambda item: item[0],
            key="territory_target_selection"
        )

        existing_territory_target = get_territory_monthly_target(
            selected_territory[1],
            selected_year,
            selected_month
        )

        default_territory_target = (
            float(existing_territory_target["target_amount"])
            if existing_territory_target
            else 0.0
        )

        with st.form("territory_monthly_target_form"):
            territory_target_amount = st.number_input(
                "Territory monthly sales target (₹)",
                min_value=0.0,
                value=default_territory_target,
                step=100000.0,
                format="%.2f"
            )

            save_territory_target = st.form_submit_button(
                "Save Territory Target"
            )

        if save_territory_target:
            save_territory_monthly_target(
                selected_territory[1],
                selected_year,
                selected_month,
                territory_target_amount
            )

            st.success("Territory monthly target saved successfully!")
            st.rerun()
