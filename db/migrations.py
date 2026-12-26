"""Versioned, idempotent schema migrations.

* Applied versions are recorded in ``schema_migrations``.
* Migrations only ADD tables / indexes / triggers. They never drop, rename or
  rewrite legacy tables (customers, leads, projects, ...), so the original
  industrial data is untouched.
* Before the first pending migration is applied to a database that already
  contains user tables, a timestamped copy is written to data/backups/.
* Each migration runs in one transaction; a failure rolls it back and raises.
"""
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from config.logging_setup import get_logger
from config.settings import BACKUP_DIR
from db.connection import connect

log = get_logger("migrations")

V1_BASELINE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

V2_CORE = """
CREATE TABLE app_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('Viewer','Analyst','Approver','Administrator')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE organisations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    industry TEXT,
    size_band TEXT,
    location TEXT,
    contact TEXT,
    notes TEXT,
    legacy_customer_id INTEGER,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);
CREATE UNIQUE INDEX ux_org_legacy_customer ON organisations(legacy_customer_id) WHERE legacy_customer_id IS NOT NULL;

CREATE TABLE problems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    org_id INTEGER NOT NULL REFERENCES organisations(id),
    title TEXT NOT NULL,
    description TEXT,
    process_area TEXT,
    department TEXT,
    current_process TEXT,
    pain_points TEXT,
    frequency TEXT,
    impact_description TEXT,
    est_annual_cost REAL,
    cost_basis TEXT NOT NULL DEFAULT 'Unknown' CHECK (cost_basis IN ('Actual','Estimated','Unknown')),
    data_available TEXT NOT NULL DEFAULT 'Unknown' CHECK (data_available IN ('None','Limited','Moderate','Good','Unknown')),
    data_description TEXT,
    urgency INTEGER CHECK (urgency BETWEEN 1 AND 5),
    stakeholders_text TEXT,
    constraints_text TEXT,
    success_criteria TEXT,
    ai_preference TEXT NOT NULL DEFAULT 'Unsure' CHECK (ai_preference IN ('Yes','No','Unsure')),
    budget REAL,
    status TEXT NOT NULL DEFAULT 'Open',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);

CREATE TABLE assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES problems(id),
    version INTEGER NOT NULL,
    problem_nature TEXT NOT NULL,
    s_repetition INTEGER NOT NULL DEFAULT 0,
    s_data_availability INTEGER NOT NULL DEFAULT 0,
    s_data_quality INTEGER NOT NULL DEFAULT 0,
    s_pattern_complexity INTEGER NOT NULL DEFAULT 0,
    s_business_impact INTEGER NOT NULL DEFAULT 0,
    s_feasibility INTEGER NOT NULL DEFAULT 0,
    s_risk_manageability INTEGER NOT NULL DEFAULT 0,
    s_human_oversight INTEGER NOT NULL DEFAULT 0,
    s_roi_potential INTEGER NOT NULL DEFAULT 0,
    s_org_readiness INTEGER NOT NULL DEFAULT 0,
    total_percent REAL,
    classification TEXT NOT NULL,
    rationale TEXT,
    assumptions TEXT,
    missing_info TEXT,
    confidence TEXT,
    evidence_basis TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT,
    UNIQUE (problem_id, version)
);

CREATE TABLE readiness_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    org_id INTEGER NOT NULL REFERENCES organisations(id),
    total_percent REAL,
    band TEXT,
    summary TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);
CREATE TABLE readiness_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assessment_id INTEGER NOT NULL REFERENCES readiness_assessments(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 5),
    evidence_note TEXT,
    UNIQUE (assessment_id, category)
);

CREATE TABLE solutions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT,
    provider TEXT,
    suits_natures TEXT,
    description TEXT,
    use_cases TEXT,
    industries TEXT,
    data_requirements TEXT,
    data_requirement_level TEXT CHECK (data_requirement_level IN ('Low','Medium','High') OR data_requirement_level IS NULL),
    integration_needs TEXT,
    deployment_model TEXT,
    cost_low REAL,
    cost_high REAL,
    cost_note TEXT,
    cost_basis TEXT NOT NULL DEFAULT 'Unverified',
    implementation_effort TEXT CHECK (implementation_effort IN ('Low','Medium','High') OR implementation_effort IS NULL),
    expected_benefits TEXT,
    limitations TEXT,
    risks TEXT,
    human_oversight_needs TEXT,
    maturity TEXT CHECK (maturity IN ('Established','Emerging','Experimental') OR maturity IS NULL),
    source_url TEXT,
    source_note TEXT,
    verification_status TEXT NOT NULL DEFAULT 'Unverified'
        CHECK (verification_status IN ('Verified','Based on supplied source','Sample information','Estimated','Unverified')),
    last_reviewed TEXT,
    is_sample INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);

CREATE TABLE evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES problems(id),
    name TEXT NOT NULL,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'Draft',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);
CREATE TABLE evaluation_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    evaluation_id INTEGER NOT NULL REFERENCES evaluations(id) ON DELETE CASCADE,
    solution_id INTEGER NOT NULL REFERENCES solutions(id),
    criterion TEXT NOT NULL,
    weight REAL NOT NULL CHECK (weight >= 0),
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 5),
    comment TEXT,
    UNIQUE (evaluation_id, solution_id, criterion)
);

CREATE TABLE business_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES problems(id),
    solution_id INTEGER REFERENCES solutions(id),
    title TEXT NOT NULL,
    inputs_json TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);
CREATE TABLE business_case_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES business_cases(id) ON DELETE CASCADE,
    scenario TEXT NOT NULL CHECK (scenario IN ('Conservative','Expected','Optimistic')),
    results_json TEXT NOT NULL,
    UNIQUE (case_id, scenario)
);

CREATE TABLE ai_projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    org_id INTEGER NOT NULL REFERENCES organisations(id),
    problem_id INTEGER NOT NULL REFERENCES problems(id),
    name TEXT NOT NULL,
    owner TEXT,
    stage TEXT NOT NULL DEFAULT 'Problem identified',
    solution_id INTEGER REFERENCES solutions(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);
CREATE TABLE project_stage_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES ai_projects(id),
    from_stage TEXT,
    to_stage TEXT NOT NULL,
    changed_by TEXT,
    note TEXT,
    ts TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_type TEXT NOT NULL CHECK (decision_type IN
        ('solution_selection','business_case','implementation_plan','risk_acceptance','project_closure','other')),
    problem_id INTEGER REFERENCES problems(id),
    project_id INTEGER REFERENCES ai_projects(id),
    entity_type TEXT,
    entity_id INTEGER,
    title TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    evidence TEXT,
    assumptions TEXT,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN
        ('Pending','Approved','Rejected','Evidence requested','Modified')),
    reason TEXT,
    comments TEXT,
    modified_terms TEXT,
    requested_by TEXT NOT NULL,
    requested_at TEXT NOT NULL DEFAULT (datetime('now')),
    decided_by TEXT,
    decided_role TEXT,
    decided_at TEXT,
    outcome TEXT,
    outcome_at TEXT
);
CREATE INDEX ix_decisions_status ON decisions(status);

CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    actor TEXT NOT NULL,
    actor_role TEXT,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id INTEGER,
    problem_id INTEGER,
    details_json TEXT,
    prev_hash TEXT NOT NULL,
    hash TEXT NOT NULL
);
CREATE TRIGGER audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TRIGGER audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;

CREATE TABLE risks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER REFERENCES problems(id),
    project_id INTEGER REFERENCES ai_projects(id),
    title TEXT NOT NULL,
    description TEXT,
    likelihood INTEGER NOT NULL CHECK (likelihood BETWEEN 1 AND 5),
    impact INTEGER NOT NULL CHECK (impact BETWEEN 1 AND 5),
    mitigation TEXT,
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open','Mitigating','Accepted by human decision','Closed')),
    accepted_decision_id INTEGER REFERENCES decisions(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);

CREATE TABLE plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES ai_projects(id),
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft','Pending approval','Approved','Rejected','Needs re-approval')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);
CREATE TABLE plan_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    phase TEXT NOT NULL CHECK (phase IN ('Days 0-30','Days 31-60','Days 61-90')),
    title TEXT NOT NULL,
    owner TEXT,
    due_date TEXT,
    status TEXT NOT NULL DEFAULT 'Not started' CHECK (status IN ('Not started','In progress','Blocked','Done')),
    depends_on INTEGER REFERENCES plan_tasks(id),
    notes TEXT
);

CREATE TABLE adoption_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES ai_projects(id),
    group_name TEXT NOT NULL,
    headcount INTEGER NOT NULL CHECK (headcount >= 0),
    trained INTEGER NOT NULL CHECK (trained >= 0),
    active_users INTEGER NOT NULL CHECK (active_users >= 0),
    satisfaction INTEGER CHECK (satisfaction BETWEEN 1 AND 5),
    resistance TEXT NOT NULL DEFAULT 'Unknown' CHECK (resistance IN ('Low','Medium','High','Unknown')),
    support_tickets INTEGER NOT NULL DEFAULT 0,
    feedback TEXT,
    data_label TEXT NOT NULL DEFAULT 'Actual' CHECK (data_label IN ('Actual','Estimated','Demonstration (simulated)')),
    recorded_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT,
    CHECK (trained <= headcount AND active_users <= headcount)
);

CREATE TABLE stakeholders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES ai_projects(id),
    name TEXT NOT NULL,
    role_title TEXT,
    department TEXT,
    influence INTEGER NOT NULL CHECK (influence BETWEEN 1 AND 5),
    interest INTEGER NOT NULL CHECK (interest BETWEEN 1 AND 5),
    attitude TEXT NOT NULL DEFAULT 'Unknown' CHECK (attitude IN ('Champion','Supportive','Neutral','Sceptical','Resistant','Unknown')),
    concerns TEXT,
    support_needed TEXT,
    data_label TEXT NOT NULL DEFAULT 'Actual' CHECK (data_label IN ('Actual','Estimated','Demonstration (simulated)')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE engagements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stakeholder_id INTEGER NOT NULL REFERENCES stakeholders(id) ON DELETE CASCADE,
    engaged_on TEXT NOT NULL,
    channel TEXT,
    summary TEXT NOT NULL,
    outcome TEXT,
    next_action TEXT,
    next_date TEXT,
    created_by TEXT
);

CREATE TABLE performance_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES ai_projects(id),
    period_label TEXT NOT NULL,
    tp INTEGER NOT NULL DEFAULT 0 CHECK (tp >= 0),
    fp INTEGER NOT NULL DEFAULT 0 CHECK (fp >= 0),
    tn INTEGER NOT NULL DEFAULT 0 CHECK (tn >= 0),
    fn INTEGER NOT NULL DEFAULT 0 CHECK (fn >= 0),
    alerts_raised INTEGER NOT NULL DEFAULT 0 CHECK (alerts_raised >= 0),
    human_overrides INTEGER NOT NULL DEFAULT 0 CHECK (human_overrides >= 0),
    downtime_hours REAL,
    notes TEXT,
    data_label TEXT NOT NULL DEFAULT 'Actual' CHECK (data_label IN ('Actual','Estimated','Demonstration (simulated)')),
    recorded_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT,
    CHECK (human_overrides <= alerts_raised)
);
CREATE TABLE issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES ai_projects(id),
    title TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('Low','Medium','High','Critical')),
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open','Investigating','Resolved')),
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT
);

CREATE TABLE assistant_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL DEFAULT (datetime('now')),
    actor TEXT,
    provider TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('demo','live','fallback')),
    task TEXT,
    prompt_summary TEXT,
    response_summary TEXT,
    note TEXT
);

CREATE TABLE app_settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE sample_vibration (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    day_index INTEGER NOT NULL,
    rms_mm_s REAL NOT NULL,
    peak_g REAL NOT NULL,
    temp_c REAL NOT NULL,
    condition_label TEXT NOT NULL CHECK (condition_label IN ('normal','degrading','failure')),
    is_simulated INTEGER NOT NULL DEFAULT 1
);
"""

V3_SEED_USERS = """
INSERT OR IGNORE INTO app_users (name, role) VALUES
 ('Viewer (demonstration role)', 'Viewer'),
 ('Analyst (demonstration role)', 'Analyst'),
 ('Approver (demonstration role)', 'Approver'),
 ('Administrator (demonstration role)', 'Administrator');
"""

V4_TERRITORY_INTEL = """
CREATE TABLE IF NOT EXISTS territory_intelligence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    territory_name TEXT UNIQUE,
    region TEXT,
    primary_industry TEXT,
    active_accounts INTEGER,
    addressable_demand_inr REAL,
    ai_readiness_score REAL,
    top_pain_points TEXT,
    recommended_ai_solutions TEXT,
    opportunity_score REAL,
    strategy_summary TEXT,
    updated_at TEXT
);
"""

MIGRATIONS = [
    (1, "baseline: migration tracking", V1_BASELINE),
    (2, "AI platform core tables", V2_CORE),
    (3, "seed demonstration roles", V3_SEED_USERS),
    (4, "territory & market intelligence", V4_TERRITORY_INTEL),
]
LATEST_VERSION = MIGRATIONS[-1][0]


def _table_names(conn):
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def applied_versions(conn):
    if "schema_migrations" not in _table_names(conn):
        return set()
    return {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}


def pending_versions(conn):
    done = applied_versions(conn)
    return [m[0] for m in MIGRATIONS if m[0] not in done]


def make_backup(db_path, reason="manual", backup_dir=None):
    """Copy the database file (using SQLite's online backup API) and return the copy's path."""
    db_path = Path(db_path)
    backup_dir = Path(backup_dir or BACKUP_DIR)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    target = backup_dir / f"{db_path.stem}_{reason}_{stamp}.db"
    src = sqlite3.connect(str(db_path))
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return target


def migrate(db_path, backup_dir=None):
    """Bring the database at *db_path* to the latest version. Safe to call repeatedly.

    Returns a dict: {"applied": [versions], "backup": path-or-None}.
    """
    db_path = Path(db_path)
    existed = db_path.exists() and db_path.stat().st_size > 0
    conn = connect(db_path)
    applied, backup = [], None
    try:
        pending = [m for m in MIGRATIONS if m[0] in pending_versions(conn)]
        if not pending:
            return {"applied": [], "backup": None}
        has_user_tables = existed and any(not t.startswith("sqlite_") for t in _table_names(conn))
        if has_user_tables:
            conn.commit()
            backup = make_backup(db_path, "pre_migration", backup_dir)
            log.info("pre-migration backup written: %s", backup)
        for version, name, sql in pending:
            try:
                conn.executescript("BEGIN;\n" + sql + "\n")
                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (?, ?)", (version, name)
                )
                conn.commit()
            except Exception:
                conn.rollback()
                log.exception("migration %s failed and was rolled back", version)
                raise
            applied.append(version)
            log.info("applied migration %s (%s) to %s", version, name, db_path.name)
        return {"applied": applied, "backup": backup}
    finally:
        conn.close()
