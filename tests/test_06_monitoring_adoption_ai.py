import io
import json
import urllib.error

import pytest

from ai import assistant, provider
from services import adoption, discovery, monitoring
from tests.conftest import ANALYST


def test_scenario_small_sample_makes_no_reliability_claim():
    m = monitoring.metrics(tp=3, fp=1, tn=10, fn=1)
    assert m["sufficient_sample"] is False and m["precision"] is None and m["recall"] is None and m["accuracy"] is None
    assert "Insufficient sample" in m["statements"][0]


def test_scenario_large_sample_rates_and_intervals():
    m = monitoring.metrics(tp=40, fp=10, tn=140, fn=10)
    assert m["precision"] == 0.8 and m["recall"] == 0.8 and m["false_alarm_rate"] == round(10 / 150, 3)
    lo, hi = m["ci"]["precision"]
    assert lo < 0.8 < hi and not m["alerts"]


def test_few_real_failures_warns_that_recall_is_unreliable():
    m = monitoring.metrics(tp=2, fp=1, tn=100, fn=0)
    assert any("very few events" in s for s in m["statements"]) and not any("missed" in a for a in m["alerts"])


def test_low_precision_and_high_override_raise_alerts():
    m = monitoring.metrics(tp=10, fp=40, tn=100, fn=5, alerts_raised=50, human_overrides=30)
    assert any("Precision" in a for a in m["alerts"]) and any("overrode" in a for a in m["alerts"])


@pytest.mark.parametrize("args", [dict(tp=-1, fp=0, tn=0, fn=0), dict(tp=0, fp=0, tn=0, fn=0, alerts_raised=1, human_overrides=2)])
def test_monitoring_input_validation(args):
    with pytest.raises(ValueError):
        monitoring.metrics(**args)


def test_wilson_interval_bounds():
    assert monitoring.wilson(0, 0) is None
    lo, hi = monitoring.wilson(5, 5)
    assert 0 <= lo < 1 and hi == 1.0


def test_performance_records_keep_labels(conn, project):
    monitoring.add_record(conn, ANALYST, project, "P1", 1, 1, 1, 1, 2, 1, data_label="Demonstration (simulated)")
    s = monitoring.summarise(conn, project)
    assert s["labels"] == ["Demonstration (simulated)"] and s["sample_size"] == 4


def test_simulated_vibration_is_deterministic_and_has_one_failure():
    a, b = monitoring.simulate_vibration(7), monitoring.simulate_vibration(7)
    assert a == b and len({r["machine_id"] for r in a if r["condition_label"] == "failure"}) == 1


def test_scenario_adoption_calculation(conn, project):
    adoption.add_adoption(conn, ANALYST, project, "Ops", 10, 8, 5, 4, "High")
    adoption.add_adoption(conn, ANALYST, project, "Ops", 10, 9, 7, 4, "Low")     # later snapshot replaces earlier for same group
    adoption.add_adoption(conn, ANALYST, project, "Maint", 10, 10, 10, 5)
    s = adoption.adoption_summary(conn, project)
    assert s["headcount"] == 20 and s["training_pct"] == 95.0 and s["adoption_pct"] == 85.0 and s["avg_satisfaction"] == 4.5


def test_adoption_rejects_impossible_counts(conn, project):
    with pytest.raises(ValueError):
        adoption.add_adoption(conn, ANALYST, project, "G", 5, 6, 1)
    with pytest.raises(ValueError):
        adoption.add_adoption(conn, ANALYST, project, "G", 5, 1, 9)


def test_stakeholder_quadrants_and_overdue(conn, project):
    assert adoption.grid_quadrant(5, 5) == "Manage closely" and adoption.grid_quadrant(5, 1) == "Keep satisfied"
    assert adoption.grid_quadrant(1, 5) == "Keep informed" and adoption.grid_quadrant(1, 1) == "Monitor"
    sid = adoption.add_stakeholder(conn, ANALYST, project, "Boss", 5, 5, attitude="Resistant")
    adoption.add_engagement(conn, ANALYST, sid, "2020-01-01", "met", next_action="follow up", next_date="2020-02-01")
    assert adoption.stakeholders(conn, project)[0]["at_risk"] is True and len(adoption.overdue_actions(conn, project)) == 1


def test_discovery_validation(conn):
    oid = discovery.create_organisation(conn, ANALYST, "O")
    with pytest.raises(discovery.ValidationError):
        discovery.create_problem(conn, ANALYST, oid, "  ")
    with pytest.raises(discovery.ValidationError):
        discovery.create_problem(conn, ANALYST, oid, "p", urgency=9)
    with pytest.raises(discovery.ValidationError):
        discovery.create_problem(conn, ANALYST, oid, "p", est_annual_cost=-5)
    with pytest.raises(discovery.ValidationError):
        discovery.create_problem(conn, ANALYST, oid, "p", bogus=1)


def test_legacy_customer_import_is_repeatable(conn):
    legacy = [{"id": 1, "company_name": "Old Co", "category": "Mining", "location": "X", "contact_person": "Y"}]
    assert discovery.import_legacy_customers(conn, ANALYST, legacy) == (1, 0)
    assert discovery.import_legacy_customers(conn, ANALYST, legacy) == (0, 1)


# ---- AI assistant & provider adapter -------------------------------------------------
def test_default_provider_is_demo_and_labelled(conn, problem):
    res = assistant.ask(conn, "t", assistant.TASKS[1], "", problem, env={})
    assert res["mode"] == "demo" and "Demo mode" in res["notice"] and "person must review" in res["text"]
    assert conn.execute("SELECT mode FROM assistant_log").fetchone()[0] == "demo"


def test_selected_provider_without_key_falls_back_visibly(conn, problem):
    res = assistant.ask(conn, "t", assistant.TASKS[0], "", problem, env={"AI_PROVIDER": "openai"})
    assert res["mode"] == "fallback" and "API key is not set" in res["notice"]


class _FakeResp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


def test_openai_request_shape_and_parsing(monkeypatch, conn, problem):
    seen = {}
    def fake(req, timeout):
        seen.update(url=req.full_url, headers=dict(req.header_items()), body=json.loads(req.data))
        return _FakeResp(json.dumps({"choices": [{"message": {"content": "LIVE TEXT"}}]}).encode())
    monkeypatch.setattr("urllib.request.urlopen", fake)
    res = assistant.ask(conn, "t", assistant.TASKS[4], "q?", problem, env={"AI_PROVIDER": "openai", "OPENAI_API_KEY": "sk-test"})
    assert res["mode"] == "live" and "LIVE TEXT" in res["text"] and "person must review" in res["text"]
    assert seen["url"] == provider.OPENAI_URL and seen["headers"]["Authorization"] == "Bearer sk-test"
    assert "never decide" in seen["body"]["messages"][0]["content"].lower() or "never decides" in seen["body"]["messages"][0]["content"].lower() or "you never decide" in seen["body"]["messages"][0]["content"].lower()


def test_anthropic_request_shape_and_parsing(monkeypatch, conn, problem):
    seen = {}
    def fake(req, timeout):
        seen.update(url=req.full_url, headers={k.lower(): v for k, v in req.header_items()}, body=json.loads(req.data))
        return _FakeResp(json.dumps({"content": [{"type": "text", "text": "CLAUDE TEXT"}]}).encode())
    monkeypatch.setattr("urllib.request.urlopen", fake)
    res = assistant.ask(conn, "t", assistant.TASKS[4], "q?", problem, env={"AI_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "k"})
    assert res["mode"] == "live" and "CLAUDE TEXT" in res["text"]
    assert seen["url"] == provider.ANTHROPIC_URL and seen["headers"]["x-api-key"] == "k" and seen["body"]["system"] and seen["body"]["max_tokens"]


@pytest.mark.parametrize("exc", [urllib.error.URLError("offline"), TimeoutError("slow")])
def test_live_failure_falls_back_and_is_logged(monkeypatch, conn, problem, exc):
    def boom(req, timeout): raise exc
    monkeypatch.setattr("urllib.request.urlopen", boom)
    res = assistant.ask(conn, "t", assistant.TASKS[1], "", problem, env={"AI_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "k"})
    assert res["mode"] == "fallback" and "failed" in res["notice"] and "Suggested discovery questions" in res["text"]


def test_malformed_live_reply_falls_back(monkeypatch, conn, problem):
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: _FakeResp(b'{"unexpected": 1}'))
    res = assistant.ask(conn, "t", assistant.TASKS[1], "", problem, env={"AI_PROVIDER": "openai", "OPENAI_API_KEY": "k"})
    assert res["mode"] == "fallback"


def test_provider_status_never_exposes_keys():
    st = provider.status({"AI_PROVIDER": "openai", "OPENAI_API_KEY": "sk-secret"})
    assert "sk-secret" not in json.dumps(st) and st["live_ready"] is True


def test_no_hardcoded_credentials_in_source():
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    pat = re.compile(r"(sk-[A-Za-z0-9]{20,}|sk-ant-[A-Za-z0-9-]{10,}|api[_-]?key\s*=\s*['\"][A-Za-z0-9]{16,})")
    for f in list(root.rglob("*.py")) + list(root.glob("*.md")) + list(root.glob(".env*")):
        if "backups" in f.parts:
            continue
        assert not pat.search(f.read_text(errors="ignore")), f


def test_assistant_prompt_forbids_deciding():
    t = assistant.SYSTEM_PROMPT.lower()
    for phrase in ("never approve investments", "sign contracts", "authorise payments", "accept risks", "never invent vendors"):
        assert phrase in t
