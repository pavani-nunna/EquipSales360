"""After-sales database helpers for EquipSales360.

This module adds a separate after_sales table to the existing SQLite database.
It does not modify or replace existing customer, lead, territory, project,
site-assessment, or equipment tables.
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("equipsales360.db")


def get_connection():
    """Open the EquipSales360 database."""
    return sqlite3.connect(DB_PATH)


def initialize_after_sales_table():
    """Create the after_sales table if it does not already exist."""
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS after_sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER,
                equipment_model TEXT,
                serial_number TEXT,
                delivery_date TEXT,
                activity_type TEXT NOT NULL,
                concern_details TEXT,
                follow_up_date TEXT,
                satisfaction TEXT,
                future_requirement TEXT,
                notes TEXT,
                activity_date TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(id)
            )
            """
        )


def get_customer_options():
    """Return existing customers as (id, company_name) pairs."""
    with get_connection() as connection:
        return connection.execute(
            "SELECT id, company_name FROM customers ORDER BY company_name"
        ).fetchall()


def add_after_sales_activity(
    customer_id,
    equipment_model,
    serial_number,
    delivery_date,
    activity_type,
    concern_details,
    follow_up_date,
    satisfaction,
    future_requirement,
    notes,
    activity_date,
):
    """Save one after-sales/customer-relationship activity."""
    initialize_after_sales_table()
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO after_sales (
                customer_id, equipment_model, serial_number, delivery_date,
                activity_type, concern_details, follow_up_date, satisfaction,
                future_requirement, notes, activity_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                equipment_model,
                serial_number,
                delivery_date,
                activity_type,
                concern_details,
                follow_up_date,
                satisfaction,
                future_requirement,
                notes,
                activity_date,
            ),
        )


def get_after_sales_activities():
    """Return saved activities with their customer names."""
    initialize_after_sales_table()
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT
                a.id,
                COALESCE(c.company_name, 'Customer not linked'),
                a.equipment_model,
                a.serial_number,
                a.activity_type,
                a.activity_date,
                a.follow_up_date,
                a.satisfaction,
                a.concern_details,
                a.future_requirement,
                a.notes
            FROM after_sales AS a
            LEFT JOIN customers AS c ON c.id = a.customer_id
            ORDER BY a.activity_date DESC, a.id DESC
            """
        ).fetchall()
