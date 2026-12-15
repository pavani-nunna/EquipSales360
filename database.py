
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "equipsales360.db"


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection



def initialize_database():

    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT NOT NULL,
                category TEXT NOT NULL,
                location TEXT,
                contact_person TEXT,
                phone TEXT,
                email TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER,
                requirement TEXT NOT NULL,
                equipment_interest TEXT,
                estimated_value REAL DEFAULT 0,
                expected_purchase_date TEXT,
                source TEXT,
                stage TEXT NOT NULL DEFAULT 'New',
                next_follow_up TEXT,
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id)
                    REFERENCES customers(id)
                    ON DELETE SET NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS territories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                territory_name TEXT NOT NULL,
                state TEXT NOT NULL,
                district TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                territory_id INTEGER NOT NULL,
                project_name TEXT NOT NULL,
                project_type TEXT NOT NULL,
                organization TEXT,
                equipment_interest TEXT,
                estimated_units INTEGER DEFAULT 0,
                status TEXT DEFAULT 'Identified',
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (territory_id)
                    REFERENCES territories(id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS site_assessments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                customer_id INTEGER,
                assessment_date TEXT NOT NULL,
                site_location TEXT,
                terrain TEXT NOT NULL,
                material_type TEXT NOT NULL,
                operating_conditions TEXT,
                customer_requirement TEXT NOT NULL,
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id)
                    REFERENCES projects(id)
                    ON DELETE SET NULL,
                FOREIGN KEY (customer_id)
                    REFERENCES customers(id)
                    ON DELETE SET NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS equipment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                manufacturer TEXT NOT NULL,
                model_name TEXT NOT NULL,
                equipment_type TEXT NOT NULL,
                primary_application TEXT NOT NULL,
                operating_weight_t REAL,
                engine_power_kw REAL,
                bucket_capacity_m3 REAL,
                rated_payload_t REAL,
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # SAFE MIGRATION 1:
        # Add territory_id to customers only if it is missing.
        customer_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(customers)"
            ).fetchall()
        }

        if "territory_id" not in customer_columns:
            connection.execute("""
                ALTER TABLE customers
                ADD COLUMN territory_id INTEGER
                REFERENCES territories(id)
                ON DELETE SET NULL
            """)

        # SAFE MIGRATION 2:
        # Add territory_id and project_id to leads only if missing.
        lead_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(leads)"
            ).fetchall()
        }

        if "territory_id" not in lead_columns:
            connection.execute("""
                ALTER TABLE leads
                ADD COLUMN territory_id INTEGER
                REFERENCES territories(id)
                ON DELETE SET NULL
            """)

        if "project_id" not in lead_columns:
            connection.execute("""
                ALTER TABLE leads
                ADD COLUMN project_id INTEGER
                REFERENCES projects(id)
                ON DELETE SET NULL
            """)

        connection.commit()

    finally:
        connection.close()



def add_customer(company_name, category, location,
                 contact_person, phone, email,
                 territory_id=None):

    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO customers (
                company_name, category, location,
                contact_person, phone, email, territory_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            company_name, category, location,
            contact_person, phone, email, territory_id
        ))

        connection.commit()

    finally:
        connection.close()



def get_customers(search_text=""):

    connection = get_connection()

    try:
        if search_text.strip():
            search = f"%{search_text.strip()}%"

            return connection.execute("""
                SELECT
                    customers.*,
                    territories.territory_name
                FROM customers
                LEFT JOIN territories
                    ON customers.territory_id = territories.id
                WHERE customers.company_name LIKE ?
                   OR customers.location LIKE ?
                ORDER BY customers.id DESC
            """, (search, search)).fetchall()

        return connection.execute("""
            SELECT
                customers.*,
                territories.territory_name
            FROM customers
            LEFT JOIN territories
                ON customers.territory_id = territories.id
            ORDER BY customers.id DESC
        """).fetchall()

    finally:
        connection.close()




def add_lead(customer_id, requirement, equipment_interest,
              estimated_value, expected_purchase_date,
              source, stage, next_follow_up, notes,
              territory_id=None, project_id=None):

    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO leads (
                customer_id, requirement, equipment_interest,
                estimated_value, expected_purchase_date,
                source, stage, next_follow_up, notes,
                territory_id, project_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            customer_id, requirement, equipment_interest,
            estimated_value, expected_purchase_date,
            source, stage, next_follow_up, notes,
            territory_id, project_id
        ))

        connection.commit()

    finally:
        connection.close()



def get_leads(search_text="", stage="All"):

    connection = get_connection()

    try:
        query = """
            SELECT
                leads.*,
                customers.company_name,
                territories.territory_name,
                projects.project_name
            FROM leads
            LEFT JOIN customers
                ON leads.customer_id = customers.id
            LEFT JOIN territories
                ON leads.territory_id = territories.id
            LEFT JOIN projects
                ON leads.project_id = projects.id
            WHERE 1 = 1
        """

        parameters = []

        if search_text.strip():
            search = f"%{search_text.strip()}%"
            query += """
                AND (
                    leads.requirement LIKE ?
                    OR leads.equipment_interest LIKE ?
                    OR customers.company_name LIKE ?
                    OR territories.territory_name LIKE ?
                    OR projects.project_name LIKE ?
                )
            """
            parameters.extend([
                search, search, search, search, search
            ])

        if stage != "All":
            query += " AND leads.stage = ?"
            parameters.append(stage)

        query += " ORDER BY leads.id DESC"

        return connection.execute(
            query, parameters
        ).fetchall()

    finally:
        connection.close()



def update_lead_stage(lead_id, new_stage):

    connection = get_connection()

    try:
        connection.execute("""
            UPDATE leads
            SET stage = ?
            WHERE id = ?
        """, (new_stage, lead_id))

        connection.commit()

    finally:
        connection.close()

def add_territory(territory_name, state, district):
    connection = get_connection()

    try:
        existing = connection.execute("""
            SELECT id FROM territories
            WHERE LOWER(territory_name) = LOWER(?)
            AND LOWER(state) = LOWER(?)
            AND LOWER(district) = LOWER(?)
        """, (
            territory_name.strip(),
            state.strip(),
            district.strip()
        )).fetchone()

        if existing:
            return False

        connection.execute("""
            INSERT INTO territories (
                territory_name, state, district
            )
            VALUES (?, ?, ?)
        """, (
            territory_name.strip(),
            state.strip(),
            district.strip()
        ))

        connection.commit()
        return True

    finally:
        connection.close()

def get_territories():
    connection = get_connection()
    try:
        return connection.execute("""
            SELECT * FROM territories
            ORDER BY territory_name
        """).fetchall()
    finally:
        connection.close()


def add_project(territory_id, project_name, project_type,
                organization, equipment_interest,
                estimated_units, status, notes):

    connection = get_connection()

    try:
        existing = connection.execute("""
            SELECT id FROM projects
            WHERE territory_id = ?
            AND LOWER(TRIM(project_name)) = LOWER(TRIM(?))
        """, (territory_id, project_name)).fetchone()

        if existing:
            return False

        connection.execute("""
            INSERT INTO projects (
                territory_id, project_name, project_type,
                organization, equipment_interest,
                estimated_units, status, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            territory_id, project_name.strip(), project_type,
            organization, equipment_interest,
            estimated_units, status, notes
        ))

        connection.commit()
        return True

    finally:
        connection.close()

def get_projects():
    connection = get_connection()
    try:
        return connection.execute("""
            SELECT
                projects.*,
                territories.territory_name,
                territories.state,
                territories.district
            FROM projects
            JOIN territories
                ON projects.territory_id = territories.id
            ORDER BY projects.id DESC
        """).fetchall()
    finally:
        connection.close()


def add_site_assessment(project_id, customer_id, assessment_date,
                       site_location, terrain, material_type,
                       operating_conditions, customer_requirement, notes):
    """Save a site assessment without changing existing customer/project records."""
    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO site_assessments (
                project_id, customer_id, assessment_date, site_location,
                terrain, material_type, operating_conditions,
                customer_requirement, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            project_id, customer_id, assessment_date, site_location,
            terrain, material_type, operating_conditions,
            customer_requirement, notes
        ))

        connection.commit()

    finally:
        connection.close()


def get_site_assessments(search_text=""):
    connection = get_connection()

    try:
        query = """
            SELECT
                site_assessments.*,
                projects.project_name,
                customers.company_name
            FROM site_assessments
            LEFT JOIN projects
                ON site_assessments.project_id = projects.id
            LEFT JOIN customers
                ON site_assessments.customer_id = customers.id
            WHERE 1 = 1
        """

        parameters = []

        if search_text.strip():
            search = f"%{search_text.strip()}%"
            query += """
                AND (
                    site_assessments.site_location LIKE ?
                    OR site_assessments.terrain LIKE ?
                    OR site_assessments.material_type LIKE ?
                    OR projects.project_name LIKE ?
                    OR customers.company_name LIKE ?
                )
            """
            parameters.extend([search, search, search, search, search])

        query += " ORDER BY site_assessments.id DESC"

        return connection.execute(query, parameters).fetchall()

    finally:
        connection.close()


def add_equipment(manufacturer, model_name, equipment_type,
                  primary_application, operating_weight_t,
                  engine_power_kw, bucket_capacity_m3,
                  rated_payload_t, notes):
    """Add an equipment record; avoid duplicate manufacturer/model entries."""
    connection = get_connection()

    try:
        existing = connection.execute("""
            SELECT id FROM equipment
            WHERE LOWER(TRIM(manufacturer)) = LOWER(TRIM(?))
              AND LOWER(TRIM(model_name)) = LOWER(TRIM(?))
        """, (manufacturer, model_name)).fetchone()

        if existing:
            return False

        connection.execute("""
            INSERT INTO equipment (
                manufacturer, model_name, equipment_type,
                primary_application, operating_weight_t,
                engine_power_kw, bucket_capacity_m3,
                rated_payload_t, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            manufacturer.strip(), model_name.strip(), equipment_type,
            primary_application.strip(), operating_weight_t,
            engine_power_kw, bucket_capacity_m3,
            rated_payload_t, notes.strip()
        ))

        connection.commit()
        return True

    finally:
        connection.close()


def get_equipment(search_text="", equipment_type="All"):
    """Return equipment records with optional text and category filters."""
    connection = get_connection()

    try:
        query = "SELECT * FROM equipment WHERE 1 = 1"
        parameters = []

        if search_text.strip():
            search = f"%{search_text.strip()}%"
            query += """
                AND (
                    manufacturer LIKE ?
                    OR model_name LIKE ?
                    OR equipment_type LIKE ?
                    OR primary_application LIKE ?
                )
            """
            parameters.extend([search, search, search, search])

        if equipment_type != "All":
            query += " AND equipment_type = ?"
            parameters.append(equipment_type)

        query += " ORDER BY manufacturer, model_name"

        return connection.execute(query, parameters).fetchall()

    finally:
        connection.close()
