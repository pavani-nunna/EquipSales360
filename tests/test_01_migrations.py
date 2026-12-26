"""Migration safety and legacy data preservation."""
import hashlib
import sqlite3

import pytest

from db import migrations
from db.connection import connect

LEGACY_COUNTS = {"customers": 1, "leads": 2, "territories": 3, "projects": 3, "site_assessments": 1, "equipment": 0, "after_sales": 1,
                 "field_activities": 0, "monthly_sales_targets": 0, "territory_monthly_sales_targets": 0}


def test_scenario_migrate_original_db_preserves_every_legacy_row(legacy_copy, tmp_path):
    """Expected: all legacy tables keep identical rows after migration."""
    before = sqlite3.connect(legacy_copy)
    dump_before = {t: before.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in LEGACY_COUNTS}
    before.close()
    migrations.migrate(legacy_copy, tmp_path / "bk")
    after = sqlite3.connect(legacy_copy)
    for t, n in LEGACY_COUNTS.items():
        assert after.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == n
        assert after.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() == dump_before[t]


def test_scenario_backup_created_before_migrating_existing_data(legacy_copy, tmp_path):
    res = migrations.migrate(legacy_copy, tmp_path / "bk")
    assert res["backup"] is not None and res["backup"].exists()
    b = sqlite3.connect(res["backup"])
    assert b.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 1
    assert "schema_migrations" not in {r[0] for r in b.execute("SELECT name FROM sqlite_master")}


def test_migration_is_idempotent(legacy_copy, tmp_path):
    migrations.migrate(legacy_copy, tmp_path / "bk")
    assert migrations.migrate(legacy_copy, tmp_path / "bk") == {"applied": [], "backup": None}


def test_fresh_database_needs_no_backup(tmp_path):
    res = migrations.migrate(tmp_path / "new.db", tmp_path / "bk")
    assert res["applied"] == [m[0] for m in migrations.MIGRATIONS] and res["backup"] is None


def test_original_db_file_in_backups_is_untouched():
    from tests.conftest import ORIGINAL_DB
    digest = hashlib.sha256(ORIGINAL_DB.read_bytes()).hexdigest()
    assert digest == "22f0549ad15fdbc6923114147a6a931732bd9e8efab19b0e5e4733de61cc7b23"


def test_failed_migration_rolls_back_and_is_not_recorded(tmp_path, monkeypatch):
    """Regression: a broken migration must leave no half-applied tables and must raise."""
    bad = migrations.MIGRATIONS + [(99, "broken", "CREATE TABLE half_done (id INTEGER); CREATE TABLE half_done (id INTEGER);")]
    monkeypatch.setattr(migrations, "MIGRATIONS", bad)
    with pytest.raises(sqlite3.OperationalError):
        migrations.migrate(tmp_path / "x.db", tmp_path / "bk")
    c = connect(tmp_path / "x.db")
    names = {r[0] for r in c.execute("SELECT name FROM sqlite_master")}
    assert "half_done" not in names
    assert 99 not in migrations.applied_versions(c)
    assert 3 in migrations.applied_versions(c)       # earlier migrations stay applied


def test_foreign_keys_enforced(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO problems (org_id, title) VALUES (999, 'x')")


def test_main_workspace_never_reset_by_demo_reset(tmp_path, monkeypatch):
    from services import workspace
    from tests.conftest import ADMIN
    p = tmp_path / "same.db"
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_MAIN", str(p))
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_DEMO", str(p))
    with pytest.raises(RuntimeError):
        workspace.reset_demo(ADMIN)
