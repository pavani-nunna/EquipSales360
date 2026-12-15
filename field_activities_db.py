import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "equipsales360.db"


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def _customer_name_column(connection):
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(customers)").fetchall()}
    for candidate in ("company_name", "name", "customer_name"):
        if candidate in columns:
            return candidate
    return None


def initialize_field_activities_table():
    with get_connection() as connection:
        connection.execute('''
            CREATE TABLE IF NOT EXISTS field_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER,
                activity_type TEXT NOT NULL,
                activity_date TEXT NOT NULL,
                location TEXT,
                contact_person TEXT,
                equipment_model TEXT,
                purpose TEXT,
                outcome TEXT,
                next_follow_up_date TEXT,
                status TEXT NOT NULL DEFAULT 'Planned',
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(id)
            )
        ''')
        connection.commit()


def get_customers_for_field_activities():
    with get_connection() as connection:
        name_column = _customer_name_column(connection)
        if not name_column:
            return []
        query = f'SELECT id, "{name_column}" AS customer_name FROM customers ORDER BY "{name_column}"'
        return [dict(row) for row in connection.execute(query).fetchall()]


def add_field_activity(
    customer_id, activity_type, activity_date, location="", contact_person="",
    equipment_model="", purpose="", outcome="", next_follow_up_date=None,
    status="Planned", notes=""
):
    with get_connection() as connection:
        connection.execute('''
            INSERT INTO field_activities (
                customer_id, activity_type, activity_date, location,
                contact_person, equipment_model, purpose, outcome,
                next_follow_up_date, status, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            customer_id, activity_type, activity_date, location, contact_person,
            equipment_model, purpose, outcome, next_follow_up_date, status, notes
        ))
        connection.commit()


def get_field_activities():
    with get_connection() as connection:
        name_column = _customer_name_column(connection)
        if name_column:
            query = f'''
                SELECT fa.*, c."{name_column}" AS customer_name
                FROM field_activities fa
                LEFT JOIN customers c ON c.id = fa.customer_id
                ORDER BY fa.activity_date DESC, fa.id DESC
            '''
        else:
            query = '''
                SELECT fa.*, NULL AS customer_name
                FROM field_activities fa
                ORDER BY fa.activity_date DESC, fa.id DESC
            '''
        return [dict(row) for row in connection.execute(query).fetchall()]
