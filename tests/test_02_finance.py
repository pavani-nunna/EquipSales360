"""Business case calculations, checked against hand calculations."""
import pytest

from services import finance

BASE = dict(implementation_cost=500_000, hardware_cost=300_000, license_annual=200_000,
            downtime_hours_avoided=100, cost_per_downtime_hour=20_000, realisation_pct=80, year1_ramp_pct=50)


def test_scenario_expected_case_matches_hand_calculation():
    """one-time 800k; recurring 200k; full benefit 100*20k*0.8 = 1.6M; Y1 800k. TCO = 800k+3*200k = 1.4M; benefit = 0.8+1.6+1.6 = 4.0M; net 2.6M; ROI 185.7%."""
    r = finance.compute_scenario(BASE)
    assert r["tco_3yr"] == 1_400_000 and r["total_benefit_3yr"] == 4_000_000 and r["net_benefit_3yr"] == 2_600_000
    assert r["roi_pct"] == 185.7
    assert r["payback_months"] == 13.7       # -200k after year 1, then 116,667/month


def test_scenario_three_scenarios_are_ordered():
    res = finance.compute_case(BASE)
    assert res["Conservative"]["net_benefit_3yr"] < res["Expected"]["net_benefit_3yr"] < res["Optimistic"]["net_benefit_3yr"]
    assert res["Conservative"]["tco_3yr"] > res["Expected"]["tco_3yr"] > res["Optimistic"]["tco_3yr"]


def test_scenario_poor_case_never_pays_back():
    r = finance.compute_scenario(dict(implementation_cost=1_000_000, license_annual=100_000, downtime_hours_avoided=1, cost_per_downtime_hour=10_000))
    assert r["payback_months"] is None and r["net_benefit_3yr"] < 0 and r["roi_pct"] < 0


def test_zero_cost_gives_no_roi_and_immediate_payback():
    r = finance.compute_scenario(dict(downtime_hours_avoided=10, cost_per_downtime_hour=1000))
    assert r["roi_pct"] is None and r["payback_months"] == 0.0


def test_zero_benefit_case():
    r = finance.compute_scenario(dict(implementation_cost=100_000))
    assert r["total_benefit_3yr"] == 0 and r["payback_months"] is None and r["benefit_drop_to_breakeven_pct"] is None


@pytest.mark.parametrize("bad", [dict(implementation_cost=-1), dict(realisation_pct=101), dict(year1_ramp_pct=-5),
                                 dict(license_annual="abc"), dict(other_benefit=float("nan")), dict(hardware_cost=True)])
def test_invalid_inputs_are_rejected_not_corrected(bad):
    with pytest.raises(ValueError):
        finance.compute_scenario(bad)


def test_npv_with_discount_rate():
    r = finance.compute_scenario({**BASE, "discount_rate_pct": 10})
    expected = sum((b - 200_000) / 1.1 ** (i + 1) for i, b in enumerate([800_000, 1_600_000, 1_600_000])) - 800_000
    assert r["npv"] == pytest.approx(expected, abs=1)


def test_assumptions_are_listed():
    a = finance.assumptions_text(BASE)
    assert any("Realisation" in x for x in a) and any("not forecasts" in x for x in a)


def test_business_case_roundtrip_and_versioning(conn, problem):
    from tests.conftest import ANALYST
    cid, _ = finance.save_business_case(conn, ANALYST, problem, "BC", BASE)
    cid2, _ = finance.save_business_case(conn, ANALYST, problem, "BC again", BASE)
    assert finance.load_business_case(conn, cid2)["version"] == 2
    assert finance.load_business_case(conn, cid)["results"]["Expected"]["roi_pct"] == 185.7
