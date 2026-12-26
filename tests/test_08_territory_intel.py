"""Market & Territory Intelligence: migration, seed, scoring, demand matching, offline/live strategy, page smoke."""
import io
import json
import shutil
import sqlite3
import urllib.error

import pytest
from streamlit.testing.v1 import AppTest

from db import migrations
from db.connection import connect
from services import marketplace, permissions, territory_intel as ti
from tests.conftest import ANALYST, ORIGINAL_DB, ROOT, VIEWER

COLUMNS = ["id", "territory_name", "region", "primary_industry", "active_accounts", "addressable_demand_inr", "ai_readiness_score",
           "top_pain_points", "recommended_ai_solutions", "opportunity_score", "strategy_summary", "updated_at"]
NAMES = ["Kakinada & Visakhapatnam Coastal Industrial Belt", "Hyderabad Pharma & Infrastructure Corridor",
         "Ahmedabad Engineering & Thermal Energy Hub", "Jamshedpur & Odisha Mining Belt", "Pune Automotive & Heavy Manufacturing Cluster"]


@pytest.fixture
def seeded(conn):
    from services.demo_seed import seed_territories
    seed_territories(conn)
    return conn


@pytest.fixture
def with_catalogue(seeded):
    marketplace.load_sample_categories(seeded, ANALYST)
    return seeded


def tid(conn, i):
    return conn.execute("SELECT id FROM territory_intelligence WHERE territory_name = ?", (NAMES[i],)).fetchone()[0]


# ---- migration & seed ------------------------------------------------------------------
def test_migration_creates_territory_table_with_exact_columns(conn):
    """Expected: table territory_intelligence exists with the 12 specified columns and a UNIQUE territory_name."""
    assert [r[1] for r in conn.execute("PRAGMA table_info(territory_intelligence)")] == COLUMNS
    conn.execute("INSERT INTO territory_intelligence (territory_name) VALUES ('X')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO territory_intelligence (territory_name) VALUES ('X')")


def test_migration_4_is_appended_and_repeatable(conn):
    assert migrations.MIGRATIONS[-1][0] == 4 and [m[0] for m in migrations.MIGRATIONS] == [1, 2, 3, 4]
    conn.executescript(migrations.V4_TERRITORY_INTEL)       # IF NOT EXISTS: re-running must not fail or wipe data
    conn.execute("INSERT INTO territory_intelligence (territory_name) VALUES ('keep me')")
    conn.commit()
    conn.executescript(migrations.V4_TERRITORY_INTEL)
    assert conn.execute("SELECT COUNT(*) FROM territory_intelligence").fetchone()[0] == 1


def test_scenario_upgrade_of_database_already_on_v3_keeps_all_data(tmp_path):
    """A user whose database is at version 3 upgrades seamlessly to 4."""
    p = tmp_path / "old.db"
    shutil.copy(ORIGINAL_DB, p)
    original = migrations.MIGRATIONS
    migrations.MIGRATIONS = original[:3]
    try:
        migrations.migrate(p, tmp_path / "bk")
    finally:
        migrations.MIGRATIONS = original
    c = connect(p)
    c.execute("INSERT INTO organisations (name) VALUES ('Kept Org')")
    c.commit()
    assert migrations.applied_versions(c) == {1, 2, 3}
    c.close()
    assert migrations.migrate(p, tmp_path / "bk")["applied"] == [4]
    c = connect(p)
    assert c.execute("SELECT COUNT(*) FROM organisations WHERE name='Kept Org'").fetchone()[0] == 1
    assert c.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 1 and c.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 2


def test_seed_creates_five_named_territories_idempotently(conn):
    from services.demo_seed import seed_territories
    assert seed_territories(conn) == 5 and seed_territories(conn) == 0
    names = [r[0] for r in conn.execute("SELECT territory_name FROM territory_intelligence ORDER BY id")]
    assert names == NAMES
    for t in ti.get_all_territories(conn):
        assert t["opportunity_score"] == ti.calculate_opportunity_score(t["addressable_demand_inr"], t["active_accounts"], t["ai_readiness_score"])
        assert t["strategy_summary"].startswith("[Illustrative demonstration data")


def test_seed_never_overwrites_user_edits(seeded):
    seeded.execute("UPDATE territory_intelligence SET active_accounts = 999 WHERE territory_name = ?", (NAMES[0],))
    seeded.commit()
    from services.demo_seed import seed_territories
    seed_territories(seeded)
    assert seeded.execute("SELECT active_accounts FROM territory_intelligence WHERE territory_name = ?", (NAMES[0],)).fetchone()[0] == 999


def test_demo_workspace_gets_territories_but_main_workspace_does_not(tmp_path, monkeypatch):
    """No dummy data may be inserted into the user's own database."""
    from services.workspace import ensure_workspace
    shutil.copy(ORIGINAL_DB, tmp_path / "main.db")
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_MAIN", str(tmp_path / "main.db"))
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_DEMO", str(tmp_path / "demo.db"))
    assert connect(ensure_workspace("main")).execute("SELECT COUNT(*) FROM territory_intelligence").fetchone()[0] == 0
    assert connect(ensure_workspace("demo")).execute("SELECT COUNT(*) FROM territory_intelligence").fetchone()[0] == 5


# ---- opportunity score ---------------------------------------------------------------------
def test_scenario_opportunity_score_matches_hand_calculation():
    """INR 25 Cr demand (0.5), 50 accounts (0.5), readiness 60: 100 x (0.5x0.5 + 0.2x0.5 + 0.3x0.6) = 53.0."""
    assert ti.calculate_opportunity_score(250_000_000, 50, 60) == 53.0


def test_opportunity_score_bounds_and_caps():
    assert ti.calculate_opportunity_score(0, 0, 0) == 0.0
    assert ti.calculate_opportunity_score(5e9, 5000, 100) == 100.0          # ratios are capped at 1
    assert ti.calculate_opportunity_score(5e9, 100, 100) == 100.0


def test_opportunity_score_is_monotonic():
    base = ti.calculate_opportunity_score(100_000_000, 20, 40)
    assert ti.calculate_opportunity_score(200_000_000, 20, 40) > base
    assert ti.calculate_opportunity_score(100_000_000, 30, 40) > base
    assert ti.calculate_opportunity_score(100_000_000, 20, 50) > base


@pytest.mark.parametrize("args", [(-1, 1, 1), (1, -1, 1), (1, 1, -1), (1, 1, 101), ("x", 1, 1), (float("nan"), 1, 1), (None, 1, 1)])
def test_opportunity_score_rejects_invalid_input(args):
    with pytest.raises(ValueError):
        ti.calculate_opportunity_score(*args)


def test_priority_bands():
    assert [ti.priority_band(s) for s in (90, 70, 69.9, 50, 49.9, None)] == ["High", "High", "Medium", "Medium", "Low", "Not scored"]


# ---- CRUD -----------------------------------------------------------------------------------
def test_scenario_upsert_creates_then_updates_same_row_and_recomputes_score(conn):
    new = dict(territory_name="Test Belt", region="R", primary_industry="Cement", active_accounts=10, addressable_demand_inr=100_000_000, ai_readiness_score=50)
    a = ti.upsert_territory(conn, ANALYST, new)
    b = ti.upsert_territory(conn, ANALYST, {**new, "active_accounts": 40, "opportunity_score": 99.9})    # typed-in score must be ignored
    assert a == b and conn.execute("SELECT COUNT(*) FROM territory_intelligence").fetchone()[0] == 1
    t = ti.get_territory(conn, a)
    assert t["opportunity_score"] == ti.calculate_opportunity_score(100_000_000, 40, 50) != 99.9


def test_upsert_keeps_existing_summary_when_none_given(conn):
    d = dict(territory_name="T", active_accounts=1, addressable_demand_inr=1, ai_readiness_score=1, strategy_summary="keep")
    i = ti.upsert_territory(conn, ANALYST, d)
    ti.upsert_territory(conn, ANALYST, {**d, "strategy_summary": None})
    assert ti.get_territory(conn, i)["strategy_summary"] == "keep"


@pytest.mark.parametrize("bad", [dict(territory_name=" "), dict(territory_name="x", active_accounts=-1), dict(territory_name="x", active_accounts=2.5),
                                 dict(territory_name="x", ai_readiness_score=120), dict(territory_name="x", addressable_demand_inr=-5)])
def test_upsert_validation(conn, bad):
    with pytest.raises(ValueError):
        ti.upsert_territory(conn, ANALYST, bad)
    assert conn.execute("SELECT COUNT(*) FROM territory_intelligence").fetchone()[0] == 0


def test_upsert_needs_edit_permission_and_writes_audit(conn):
    with pytest.raises(permissions.PermissionDenied):
        ti.upsert_territory(conn, VIEWER, dict(territory_name="T"))
    ti.upsert_territory(conn, ANALYST, dict(territory_name="T"))
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE action='territory.create'").fetchone()[0] == 1


def test_summary_stats_and_ordering(seeded):
    ts = ti.get_all_territories(seeded)
    assert [t["opportunity_score"] for t in ts] == sorted((t["opportunity_score"] for t in ts), reverse=True)
    s = ti.summary_stats(ts)
    assert s["count"] == 5 and s["total_demand"] == 2_670_000_000 and s["avg_score"] == 73.3 and s["high_priority"] == 2
    assert ti.summary_stats([]) == {"total_demand": 0, "count": 0, "avg_score": None, "high_priority": 0}


# ---- solution demand matching ---------------------------------------------------------------
def test_scenario_bearing_failure_territory_ranks_predictive_maintenance_first(with_catalogue):
    ranked = ti.analyze_solution_demand(with_catalogue, tid(with_catalogue, 4))        # Pune: bearing/spindle stoppages
    assert "predictive maintenance" in ranked[0]["name"].lower()
    assert [r["fit_score"] for r in ranked] == sorted((r["fit_score"] for r in ranked), reverse=True)
    assert all(r["why"] and r["verification_status"] for r in ranked)


def test_solutions_that_address_no_pain_point_are_not_returned(with_catalogue):
    i = ti.upsert_territory(with_catalogue, ANALYST, dict(territory_name="Downtime only", primary_industry="Cement", top_pain_points="Unplanned kiln downtime",
                                                          active_accounts=5, addressable_demand_inr=1e7, ai_readiness_score=50))
    names = " ".join(r["name"].lower() for r in ti.analyze_solution_demand(with_catalogue, i))
    assert "document" not in names and "knowledge" not in names and "predictive" in names


def test_empty_catalogue_gives_empty_ranking_and_unknown_territory_raises(seeded):
    assert ti.analyze_solution_demand(seeded, tid(seeded, 0)) == []
    with pytest.raises(ValueError):
        ti.analyze_solution_demand(seeded, 9999)


def test_impact_is_labelled_estimate_and_follows_assumptions(with_catalogue):
    t = tid(with_catalogue, 3)
    lo = ti.analyze_solution_demand(with_catalogue, t, {"avoidable_loss_per_customer": 1_000_000})[0]["impact"]
    hi = ti.analyze_solution_demand(with_catalogue, t, {"avoidable_loss_per_customer": 20_000_000})[0]["impact"]
    assert lo["label"].startswith("Estimate") and "ILLUSTRATIVE" in lo["cost_note"]
    assert hi["expected_roi_pct"] > lo["expected_roi_pct"] and lo["expected_payback_months"] is None      # weak case: no payback in 3 years


def test_impact_uses_recorded_cost_when_available(with_catalogue):
    marketplace.add_solution(with_catalogue, ANALYST, name="Priced condition monitoring", category="Condition monitoring", description="vibration condition monitoring",
                             cost_low=400_000, cost_high=600_000, cost_basis="Estimated")
    r = [x for x in ti.analyze_solution_demand(with_catalogue, tid(with_catalogue, 3)) if x["name"] == "Priced condition monitoring"][0]
    assert "midpoint of recorded range" in r["impact"]["cost_note"]


def test_legacy_equipment_library_is_matched_read_only(with_catalogue):
    with_catalogue.execute("CREATE TABLE equipment (id INTEGER PRIMARY KEY, manufacturer TEXT, model_name TEXT, equipment_type TEXT, primary_application TEXT, notes TEXT)")
    with_catalogue.execute("INSERT INTO equipment (manufacturer, model_name, equipment_type, primary_application) VALUES ('Acme','X1','Crusher','Mining breakdowns support')")
    with_catalogue.commit()
    ranked = ti.analyze_solution_demand(with_catalogue, tid(with_catalogue, 3))
    eq = [r for r in ranked if r["kind"].startswith("Equipment")]
    assert eq and eq[0]["name"] == "Acme X1" and "Keyword match only" in eq[0]["why"][0]


def test_legacy_context_reads_original_data_without_changing_it(legacy_copy, tmp_path):
    migrations.migrate(legacy_copy, tmp_path / "bk")
    c = connect(legacy_copy)
    ctx = ti.legacy_context(c)
    assert len(ctx) == 3 and sum(t["customers"] for t in ctx) + sum(t["leads"] for t in ctx) >= 0 and ctx[0]["territory_name"] == "Kakinada Territory"
    assert c.execute("SELECT COUNT(*) FROM territories").fetchone()[0] == 3


def test_legacy_context_is_empty_without_legacy_tables(conn):
    assert ti.legacy_context(conn) == []


# ---- sales strategy: offline and live ----------------------------------------------------------
def _no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network must not be touched in offline mode")
    monkeypatch.setattr("urllib.request.urlopen", boom)


def test_scenario_offline_strategy_has_all_four_parts_and_touches_no_network(with_catalogue, monkeypatch):
    _no_network(monkeypatch)
    s = ti.generate_sales_strategy(with_catalogue, tid(with_catalogue, 1), env={})
    assert s["mode"] == "demo" and "Offline template" in s["notice"] and s["persona"] == "Plant / Operations Head"
    assert s["value_proposition"] and len(s["discovery_questions"]) == 3 and s["outreach"]["subject"] and s["outreach"]["body"] and s["next_action"]
    assert "person must review" in s["review_note"]
    text = ti.strategy_as_text(s)
    assert all(h in text for h in ("EXECUTIVE VALUE PROPOSITION", "TOP 3 DISCOVERY QUESTIONS", "OUTREACH MESSAGE", "RECOMMENDED NEXT SALES ACTION"))


def test_offline_strategy_is_deterministic_and_persona_specific(with_catalogue):
    t = tid(with_catalogue, 4)
    a = ti.generate_sales_strategy(with_catalogue, t, "CFO / Finance Head", env={})
    b = ti.generate_sales_strategy(with_catalogue, t, "CFO / Finance Head", env={})
    m = ti.generate_sales_strategy(with_catalogue, t, "Maintenance Head", env={})
    assert {k: a[k] for k in ("value_proposition", "discovery_questions", "outreach", "next_action")} == {k: b[k] for k in ("value_proposition", "discovery_questions", "outreach", "next_action")}
    assert a["discovery_questions"][0] != m["discovery_questions"][0] and "payback" in a["discovery_questions"][0]


def test_offline_strategy_makes_no_invented_claims(with_catalogue):
    s = ti.generate_sales_strategy(with_catalogue, tid(with_catalogue, 1), env={})
    blob = json.dumps(s).lower()
    assert "%" not in s["value_proposition"] and "guarantee" not in blob and "case study" not in blob and "[your name]" in blob


@pytest.mark.parametrize("readiness,expect", [(30, "readiness review"), (55, "small, human-reviewed pilot"), (80, "discovery meeting")])
def test_next_action_depends_on_readiness(with_catalogue, readiness, expect):
    i = ti.upsert_territory(with_catalogue, ANALYST, dict(territory_name=f"R{readiness}", top_pain_points="Unplanned downtime", active_accounts=5,
                                                          addressable_demand_inr=1e8, ai_readiness_score=readiness, primary_industry="Cement"))
    assert expect in ti.generate_sales_strategy(with_catalogue, i, env={})["next_action"]


def test_strategy_with_no_catalogue_still_works(seeded):
    s = ti.generate_sales_strategy(seeded, tid(seeded, 0), env={})
    assert "No catalogue solution is matched yet" in s["value_proposition"] and s["top_solutions"] == []


def test_strategy_input_validation(with_catalogue):
    with pytest.raises(ValueError):
        ti.generate_sales_strategy(with_catalogue, tid(with_catalogue, 0), "  ", env={})
    with pytest.raises(ValueError):
        ti.generate_sales_strategy(with_catalogue, 9999, env={})


class _Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


GOOD = {"value_proposition": "VP live", "discovery_questions": ["q1", "q2", "q3"], "outreach": {"subject": "S live", "body": "B live"}, "next_action": "NA live"}


def test_live_provider_output_is_used_and_labelled_when_valid(with_catalogue, monkeypatch):
    """SIMULATED HTTP only: no real provider call is possible in this environment."""
    seen = {}
    def fake(req, timeout):
        seen["body"] = json.loads(req.data)
        return _Resp(json.dumps({"choices": [{"message": {"content": "Here you go:\n" + json.dumps(GOOD)}}]}).encode())
    monkeypatch.setattr("urllib.request.urlopen", fake)
    s = ti.generate_sales_strategy(with_catalogue, tid(with_catalogue, 1), env={"AI_PROVIDER": "openai", "OPENAI_API_KEY": "k"})
    assert s["mode"] == "live" and s["value_proposition"] == "VP live" and s["outreach"]["subject"] == "S live"
    user = seen["body"]["messages"][1]["content"]
    assert "invent no vendors" in user and "Hyderabad" in user


@pytest.mark.parametrize("reply", ["not json at all", json.dumps({"value_proposition": "x"}), json.dumps({**GOOD, "discovery_questions": ["only one"]})])
def test_unusable_live_output_falls_back_to_template(with_catalogue, monkeypatch, reply):
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: _Resp(json.dumps({"choices": [{"message": {"content": reply}}]}).encode()))
    s = ti.generate_sales_strategy(with_catalogue, tid(with_catalogue, 1), env={"AI_PROVIDER": "openai", "OPENAI_API_KEY": "k"})
    assert s["mode"] == "fallback" and "could not be used" in s["notice"] and len(s["discovery_questions"]) == 3 and s["value_proposition"] != "VP live"


@pytest.mark.parametrize("env,exc", [({"AI_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "k"}, urllib.error.URLError("offline")), ({"AI_PROVIDER": "openai"}, None)])
def test_live_failure_or_missing_key_falls_back_visibly(with_catalogue, monkeypatch, env, exc):
    if exc:
        def boom(req, timeout): raise exc
        monkeypatch.setattr("urllib.request.urlopen", boom)
    s = ti.generate_sales_strategy(with_catalogue, tid(with_catalogue, 1), env=env)
    assert s["mode"] == "fallback" and s["value_proposition"] and len(s["discovery_questions"]) == 3


def test_strategy_attempts_are_logged(with_catalogue):
    ti.generate_sales_strategy(with_catalogue, tid(with_catalogue, 1), env={}, actor_name="tester")
    r = with_catalogue.execute("SELECT actor, mode, task FROM assistant_log").fetchone()
    assert tuple(r) == ("tester", "demo", "Territory sales strategy")


def test_save_strategy_summary(with_catalogue):
    i = tid(with_catalogue, 0)
    ti.save_strategy_summary(with_catalogue, ANALYST, i, "New summary")
    assert ti.get_territory(with_catalogue, i)["strategy_summary"] == "New summary"
    with pytest.raises(permissions.PermissionDenied):
        ti.save_strategy_summary(with_catalogue, VIEWER, i, "x")


# ---- reports -------------------------------------------------------------------------------------
def test_report_section_helper_and_executive_report(tmp_path, monkeypatch):
    from reports import builders, export
    from services.workspace import ensure_workspace
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_DEMO", str(tmp_path / "demo.db"))
    c = connect(ensure_workspace("demo"))
    sec = builders.territory_summary_section(c, True)
    assert sec["label"].startswith("Estimate (illustrative") and len(sec["tables"][0]["rows"]) == 5
    rep = builders.build(c, "executive", 1, True)
    assert "Market & territory intelligence" in [s["heading"] for s in rep["sections"]] and export.to_pdf(rep)[:4] == b"%PDF"


def test_report_section_is_none_without_territories(conn):
    from reports import builders
    assert builders.territory_summary_section(conn) is None


# ---- page import and smoke ---------------------------------------------------------------------------
def test_page_module_imports_and_exposes_render():
    import importlib
    assert callable(importlib.import_module("pages.territory_intel").render)


def _app(tmp_path, monkeypatch, ws):
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_MAIN", str(tmp_path / "main.db"))
    monkeypatch.setenv("EQUIPSALES_DB_OVERRIDE_DEMO", str(tmp_path / "demo.db"))
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    at.sidebar.selectbox[0].set_value(ws)
    at.sidebar.radio[0].set_value("Territory Intelligence").run()
    return at


def test_page_renders_empty_workspace_with_four_tabs(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch, "main")
    assert not at.exception and not at.error
    assert [t.label for t in at.tabs] == ["Territory Opportunity Overview", "Customer & Market Discovery", "AI Solution Demand Matrix", "AI Sales Strategy & Playbook"]


def test_page_renders_demo_with_kpis_and_generates_offline_brief(tmp_path, monkeypatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    at = _app(tmp_path, monkeypatch, "demo")
    assert not at.exception and not at.error
    page = " ".join(m.value for m in at.markdown)
    assert "Total addressable demand" in page and "INR 267.0 Cr" in page and "Pune Automotive" in page
    gen = [b for b in at.button if b.label == "Generate sales brief"][0]
    gen.click().run()
    assert not at.exception and not at.error
    page = " ".join(m.value for m in at.markdown)
    assert "Offline template" in page and "Executive value proposition" in page
    assert any("Subject:" in c.value for c in at.code)


def test_page_add_territory_through_form_writes_row(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch, "main")
    inputs = {t.label: t for t in at.text_input}
    inputs["Territory name*"].set_value("UI Territory")
    [b for b in at.button if b.label == "Save territory"][0].click().run()
    assert not at.exception and not at.error
    assert connect(tmp_path / "main.db").execute("SELECT territory_name FROM territory_intelligence").fetchall()[0][0] == "UI Territory"


def test_viewer_cannot_see_territory_form(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch, "main")
    at.sidebar.selectbox[1].set_value("Viewer").run()
    assert not any(b.label == "Save territory" for b in at.button)
