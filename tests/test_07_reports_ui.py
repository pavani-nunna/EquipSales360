"""Report content honesty and whole-app runtime tests (Streamlit AppTest)."""
import os
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from reports import builders, export
from tests.conftest import ORIGINAL_DB, ROOT

NAV = ["Dashboard", "Business Discovery", "Territory Intelligence", "Opportunity Assessment", "AI Readiness", "Solution Marketplace", "Solution Matching", "Solution Evaluation",
       "Business Case & ROI", "Project Management", "Adoption Planner", "Adoption & Success", "Stakeholder Engagement", "Performance Monitor",
       "Human Decision Centre", "AI Assistant", "Reports", "Legacy Data", "Settings"]


@pytest.fixture
def demo_conn(tmp_path, monkeypatch):
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_DEMO", str(tmp_path / "demo.db"))
    from db.connection import connect
    from services.workspace import ensure_workspace
    return connect(ensure_workspace("demo"))


def test_demo_reports_are_labelled_simulated(demo_conn):
    for key in ("adoption", "performance", "executive"):
        rep = builders.build(demo_conn, key, 1, True)
        text = export.to_csv(rep).decode("utf-8")
        assert "DEMONSTRATION DATA" in text and ("Simulated" in text)


def test_business_case_report_states_estimates_and_assumptions(demo_conn):
    rep = builders.build(demo_conn, "business_case", 1, True)
    assert [s["label"] for s in rep["sections"]] == ["Estimate", "Assumption"]


def test_performance_report_states_insufficient_sample(demo_conn):
    rep = builders.build(demo_conn, "performance", 1, True)
    assert any("Insufficient sample" in p for s in rep["sections"] for p in s["paragraphs"])


def test_report_unknown_type_and_problem_rejected(demo_conn):
    with pytest.raises(ValueError):
        builders.build(demo_conn, "nope", 1)
    with pytest.raises(ValueError):
        builders.build(demo_conn, "discovery", 999)


def test_pdf_handles_special_characters(demo_conn):
    rep = builders.build(demo_conn, "discovery", 1, True)
    rep["sections"][0]["paragraphs"].append("Cost ₹5,00,000 – “quoted” <b>&</b> unicode: é ü")
    assert export.to_pdf(rep)[:4] == b"%PDF"


def _app(tmp_path, monkeypatch, use_legacy_copy=False):
    main = tmp_path / "main.db"
    if use_legacy_copy:
        shutil.copy(ORIGINAL_DB, main)
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_MAIN", str(main))
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_DEMO", str(tmp_path / "demo.db"))
    monkeypatch.chdir(ROOT)
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()


@pytest.mark.parametrize("ws,legacy", [("main", False), ("main", True), ("demo", False)])
def test_all_19_pages_start_without_exceptions(tmp_path, monkeypatch, ws, legacy):
    at = _app(tmp_path, monkeypatch, legacy)
    at.sidebar.selectbox[0].set_value(ws)
    for page in NAV:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, (ws, page, [e.value for e in at.exception])
        assert not at.error, (ws, page, [e.value for e in at.error])


def test_legacy_data_page_shows_original_rows(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch, True)
    at.sidebar.radio[0].set_value("Legacy Data").run()
    assert not at.exception
    assert any("customers" in o for o in at.selectbox[0].options)


def test_viewer_role_is_read_only_in_ui(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch)
    at.sidebar.selectbox[1].set_value("Viewer")
    at.sidebar.radio[0].set_value("Business Discovery").run()
    assert not at.exception and any("read-only" in m.value for m in at.markdown)
    assert not any(b.label == "Save organisation" for b in at.button)


def test_create_organisation_and_problem_through_ui(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch)
    at.sidebar.radio[0].set_value("Business Discovery").run()
    at.text_input[0].set_value("UI Test Org")
    [b for b in at.button if b.label == "Save organisation"][0].click().run()
    assert not at.exception and not at.error
    from db.connection import connect
    c = connect(tmp_path / "main.db")
    assert c.execute("SELECT COUNT(*) FROM organisations WHERE name='UI Test Org'").fetchone()[0] == 1
    at.sidebar.radio[0].set_value("Business Discovery").run()
    form_inputs = {t.label: t for t in at.text_input}
    form_inputs["Problem title*"].set_value("UI problem")
    [b for b in at.button if b.label == "Save problem"][0].click().run()
    assert c.execute("SELECT COUNT(*) FROM problems WHERE title='UI problem'").fetchone()[0] == 1


def test_approver_can_decide_in_ui_but_analyst_cannot(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch)
    at.sidebar.selectbox[0].set_value("demo")
    from db.connection import connect
    from services import governance
    from tests.conftest import ANALYST
    c = connect(tmp_path / "demo.db")
    at.sidebar.radio[0].set_value("Dashboard").run()
    d = governance.request_decision(c, ANALYST, "other", "UI decision", "Do it", problem_id=1)
    at.sidebar.radio[0].set_value("Human Decision Centre").run()
    assert not any(b.label == "Approve" for b in at.button)             # Analyst: no decision buttons
    at.sidebar.selectbox[1].set_value("Approver").run()
    at.text_area[0].set_value("Looks fine").run() if at.text_area else None
    approve = [b for b in at.button if b.label == "Approve"]
    assert approve
    approve[0].click().run()
    assert not at.exception
    assert c.execute("SELECT status, decided_role FROM decisions WHERE id=?", (d,)).fetchone()[:] == ("Approved", "Approver")


def test_legacy_app_still_runs(tmp_path, monkeypatch):
    """The original 12-module app (renamed legacy_app.py) must still start. Uses a COPY of the original DB."""
    work = tmp_path / "legacy_proj"
    shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns("data", "__pycache__", ".pytest_cache", "backups"))
    shutil.copy(ORIGINAL_DB, work / "equipsales360.db")
    monkeypatch.chdir(work)
    at = AppTest.from_file(str(work / "legacy_app.py"), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    for page in [r for r in at.sidebar.radio[0].options]:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, (page, [e.value for e in at.exception])
