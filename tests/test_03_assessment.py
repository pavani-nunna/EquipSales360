"""AI opportunity classification and readiness scoring."""
import pytest

from services import readiness, scoring
from services.constants import CRITERIA_KEYS, READINESS_CATEGORIES

PRED = "Prediction / pattern recognition from data"


def S(**o):
    base = {k: 4 for k in CRITERIA_KEYS}
    base.update(o)
    return base


def test_scenario_predictive_maintenance_with_good_data_is_strong():
    assert scoring.classify(PRED, S(), "Measured data")["classification"] == "Strong AI Candidate"


def test_scenario_invoice_rules_are_traditional_automation():
    r = scoring.classify("Rule-based / deterministic process", S(pattern_complexity=1))
    assert r["classification"] == "Traditional Automation Candidate"


def test_scenario_ownership_problem_is_process_improvement_even_with_great_scores():
    assert scoring.classify("Process inefficiency or ownership problem", S())["classification"] == "Process Improvement Candidate"


def test_scenario_no_data_is_not_suitable():
    r = scoring.classify(PRED, S(data_availability=1))
    assert r["classification"] == "Not Currently Suitable for AI" and "data" in " ".join(r["rationale"]).lower()


def test_no_human_oversight_blocks_ai():
    assert scoring.classify(PRED, S(human_oversight=1))["classification"] == "Not Currently Suitable for AI"


def test_simple_patterns_prefer_traditional_automation():
    assert scoring.classify(PRED, S(pattern_complexity=2))["classification"] == "Traditional Automation Candidate"


def test_weak_key_criterion_prevents_strong():
    assert scoring.classify(PRED, S(data_quality=2))["classification"] == "Possible AI Candidate"


def test_unknown_key_criteria_cap_at_possible_and_are_listed():
    r = scoring.classify(PRED, S(data_quality=0))
    assert r["classification"] == "Possible AI Candidate" and any("Data quality" in m for m in r["missing_info"])


def test_low_scores_not_suitable():
    assert scoring.classify(PRED, S(**{k: 2 for k in CRITERIA_KEYS if k != "pattern_complexity"}))["classification"] == "Not Currently Suitable for AI"


def test_everything_unknown_is_not_suitable_and_low_confidence():
    r = scoring.classify(PRED, {})
    assert r["classification"] == "Not Currently Suitable for AI" and r["confidence"] == "Low" and len(r["missing_info"]) == 10


def test_unclear_problem_nature_never_strong():
    assert scoring.classify("Other / not yet clear", S())["classification"] != "Strong AI Candidate"


def test_scenario_user_wish_for_ai_does_not_change_result(conn, problem):
    """The stated preference for AI must not influence classification."""
    from services import discovery
    from tests.conftest import ANALYST
    sc = S(**{k: 2 for k in CRITERIA_KEYS if k != "pattern_complexity"})
    discovery.update_problem(conn, ANALYST, problem, ai_preference="Yes")
    a, _ = scoring.save_assessment(conn, ANALYST, problem, PRED, sc)
    discovery.update_problem(conn, ANALYST, problem, ai_preference="No")
    b, _ = scoring.save_assessment(conn, ANALYST, problem, PRED, sc)
    rows = scoring.assessment_history(conn, problem)
    assert rows[0]["classification"] == rows[1]["classification"] == "Not Currently Suitable for AI" and len(rows) == 2


@pytest.mark.parametrize("bad", [{"repetition": 6}, {"repetition": -1}, {"repetition": 2.5}, {"repetition": "3"}])
def test_invalid_scores_rejected(bad):
    with pytest.raises(ValueError):
        scoring.classify(PRED, bad)


def test_readiness_bands_and_gaps():
    res = readiness.evaluate({c: 4 for c in READINESS_CATEGORIES})
    assert res["band"] == "High readiness" and res["percent"] == 80.0 and not res["gaps"]
    low = readiness.evaluate({c: 2 for c in READINESS_CATEGORIES})
    assert low["band"] == "Early readiness" and len(low["actions"]) == 12


def test_readiness_critical_category_caps_band():
    sc = {c: 5 for c in READINESS_CATEGORIES}
    sc["Data availability"] = 1
    res = readiness.evaluate(sc)
    assert res["band"] == "Early readiness" and any("capped" in e for e in res["explanation"])


def test_readiness_unknown_excluded_and_explained():
    res = readiness.evaluate({"Data availability": 4})
    assert res["percent"] == 80.0 and len(res["unknown"]) == 11 and any("unknown" in e for e in res["explanation"])
