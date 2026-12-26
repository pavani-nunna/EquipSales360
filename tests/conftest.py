import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ORIGINAL_DB = ROOT / "backups" / "equipsales360_original.db"

from db.connection import connect  # noqa: E402
from db.migrations import migrate  # noqa: E402
from services.permissions import Actor  # noqa: E402

ANALYST = Actor("Test Analyst", "Analyst")
APPROVER = Actor("Test Approver", "Approver")
ADMIN = Actor("Test Admin", "Administrator")
VIEWER = Actor("Test Viewer", "Viewer")
AI = Actor("AI", "AI Assistant")


@pytest.fixture
def conn(tmp_path):
    p = tmp_path / "t.db"
    migrate(p, tmp_path / "bk")
    c = connect(p)
    yield c
    c.close()


@pytest.fixture
def legacy_copy(tmp_path):
    p = tmp_path / "legacy.db"
    shutil.copy(ORIGINAL_DB, p)
    return p


@pytest.fixture
def problem(conn):
    from services import discovery
    oid = discovery.create_organisation(conn, ANALYST, "Test Org", "Manufacturing")
    pid = discovery.create_problem(conn, ANALYST, oid, "Test problem", description="d", success_criteria="s", impact_description="i",
                                   data_available="Moderate", est_annual_cost=1_000_000)
    return pid


@pytest.fixture
def project(conn, problem):
    from services import projects
    return projects.create_project(conn, ANALYST, problem)


@pytest.fixture(autouse=True)
def _isolate_backups(tmp_path, monkeypatch):
    """Tests must never write into the project's real data/backups folder."""
    import db.migrations as m
    monkeypatch.setattr(m, "BACKUP_DIR", tmp_path / "auto_backups")
