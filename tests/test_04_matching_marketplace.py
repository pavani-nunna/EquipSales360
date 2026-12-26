import pytest

from services import evaluation, marketplace, matching
from tests.conftest import ANALYST


def test_catalogue_samples_contain_no_prices_or_vendors():
    for s in marketplace.sample_categories():
        assert s.get("cost_low") is None and s.get("cost_high") is None
        assert "to be sourced" in s["provider"] and s["verification_status"] == "Sample information"


def test_verified_status_requires_a_source(conn):
    with pytest.raises(ValueError, match="requires a source"):
        marketplace.add_solution(conn, ANALYST, name="X", verification_status="Verified")
    assert marketplace.add_solution(conn, ANALYST, name="X", verification_status="Verified", source_url="https://example.org/spec")


def test_costs_need_basis_and_sane_range(conn):
    with pytest.raises(ValueError):
        marketplace.add_solution(conn, ANALYST, name="Y", cost_low=10, cost_high=5)
    with pytest.raises(ValueError):
        marketplace.add_solution(conn, ANALYST, name="Y", cost_low=-1)


def test_invalid_verification_status_rejected(conn):
    with pytest.raises(ValueError):
        marketplace.add_solution(conn, ANALYST, name="Z", verification_status="Certified")


def _problem():
    return {"org_industry": "Manufacturing", "data_available": "Limited"}


def test_scenario_matching_explains_and_excludes_unknowns():
    sol = {"name": "S", "suits_natures": "Prediction / pattern recognition from data", "industries": "Manufacturing", "data_requirement_level": "High",
           "implementation_effort": "Medium", "maturity": "Established", "verification_status": "Sample information", "cost_low": None, "cost_high": None,
           "cost_basis": "Unverified", "data_requirements": "x", "integration_needs": "y", "limitations": "z"}
    out = matching.match(_problem(), [sol], problem_nature="Prediction / pattern recognition from data")
    r = out["results"][0]
    assert r["criteria"]["problem_fit"][0] == 100 and r["criteria"]["data_fit"][0] == 50     # Limited vs High = one level short... Limited(1) vs High(2)
    assert "budget_fit" in r["excluded"] and "readiness_fit" in r["excluded"]
    assert any("Data gap" in m for m in r["missing_requirements"]) and r["vendor_questions"]
    assert "human review" in out["disclaimer"] or "review" in out["disclaimer"]


def test_matching_orders_by_score_and_budget_fit():
    mk = lambda n, hi: {"name": n, "suits_natures": "", "industries": "All", "data_requirement_level": "Low", "implementation_effort": "Low", "maturity": "Established",
                        "verification_status": "Verified", "cost_low": hi / 2, "cost_high": hi, "cost_basis": "Verified"}
    out = matching.match(_problem(), [mk("pricey", 900), mk("cheap", 100)], budget=200)
    assert [r["solution"]["name"] for r in out["results"]] == ["cheap", "pricey"]


def test_matching_negative_weight_rejected():
    with pytest.raises(ValueError):
        matching.match(_problem(), [], weights={"data_fit": -1})


def test_evaluation_ranking_never_declares_winner_and_flags_close_results():
    crit = {"A": 10, "B": 1}
    rk = evaluation.rank({"S1": {"A": 4, "B": 4}, "S2": {"A": 4, "B": 3}}, crit)
    notes = evaluation.trade_offs(rk)
    assert rk[0]["name"] == "S1" and any("comparable" in n for n in notes)
    assert not any("winner" in n.lower() or "best" in n.lower() for n in notes)


def test_evaluation_unscored_criteria_excluded_and_listed():
    rk = evaluation.rank({"S": {"A": 5, "B": None}}, {"A": 50, "B": 50})
    assert rk[0]["total"] == 100.0 and rk[0]["not_scored"] == ["B"]


def test_evaluation_submit_creates_pending_decision_not_selection(conn, problem):
    from services import governance
    s = marketplace.add_solution(conn, ANALYST, name="Opt")
    eid = evaluation.save_evaluation(conn, ANALYST, problem, "E", {s: {"A": 3}}, {"A": 10})
    did = evaluation.submit_for_decision(conn, ANALYST, eid, s, "because")
    assert governance.list_decisions(conn)[0]["status"] == "Pending" and did
