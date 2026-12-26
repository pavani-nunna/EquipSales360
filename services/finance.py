"""AI Business Case & ROI (module 7): pure, tested calculation functions.

Horizon is fixed at three years. Money is in a single currency (INR in the UI).
All inputs are validated; invalid input raises ValueError (it is never silently
corrected). Results never claim certainty: they are scenario estimates built on
the assumptions returned with them.
"""
import json

from db.connection import insert, one, rows, transaction
from services import audit
from services.permissions import require

YEARS = 3
ONE_TIME = ["implementation_cost", "integration_cost", "training_cost", "data_preparation_cost", "hardware_cost", "other_one_time"]
RECURRING = ["license_annual", "cloud_annual", "support_annual", "maintenance_annual", "internal_staff_annual", "other_recurring"]
DEFAULT_MULTIPLIERS = {
    "Conservative": {"benefit": 0.6, "cost": 1.2},
    "Expected": {"benefit": 1.0, "cost": 1.0},
    "Optimistic": {"benefit": 1.3, "cost": 0.9},
}
LABELS = {
    "implementation_cost": "Implementation / set-up", "integration_cost": "Integration", "training_cost": "Training",
    "data_preparation_cost": "Data preparation", "hardware_cost": "Hardware / sensors", "other_one_time": "Other one-time",
    "license_annual": "Licences (per year)", "cloud_annual": "Cloud / hosting (per year)", "support_annual": "Vendor support (per year)",
    "maintenance_annual": "Maintenance (per year)", "internal_staff_annual": "Internal staff time (per year)", "other_recurring": "Other recurring (per year)",
}


def _num(inputs, key, lo=0.0, hi=None):
    v = inputs.get(key, 0)
    if v is None or v == "":
        v = 0
    if isinstance(v, bool):
        raise ValueError(f"'{key}' must be a number.")
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"'{key}' must be a number.") from None
    if v != v or v in (float("inf"), float("-inf")):
        raise ValueError(f"'{key}' must be a finite number.")
    if v < lo:
        raise ValueError(f"'{key}' cannot be below {lo:g}.")
    if hi is not None and v > hi:
        raise ValueError(f"'{key}' cannot be above {hi:g}.")
    return v


def validate_inputs(inputs):
    clean = {k: _num(inputs, k) for k in ONE_TIME + RECURRING}
    clean.update({
        "downtime_hours_avoided": _num(inputs, "downtime_hours_avoided"), "cost_per_downtime_hour": _num(inputs, "cost_per_downtime_hour"),
        "labour_hours_saved": _num(inputs, "labour_hours_saved"), "labour_cost_per_hour": _num(inputs, "labour_cost_per_hour"),
        "quality_savings": _num(inputs, "quality_savings"), "maintenance_savings": _num(inputs, "maintenance_savings"),
        "other_benefit": _num(inputs, "other_benefit"),
        "realisation_pct": _num(inputs, "realisation_pct", 0, 100) if "realisation_pct" in inputs else 100.0,
        "year1_ramp_pct": _num(inputs, "year1_ramp_pct", 0, 100) if "year1_ramp_pct" in inputs else 100.0,
        "discount_rate_pct": _num(inputs, "discount_rate_pct", 0, 100),
    })
    return clean


def annual_benefit(c):
    return (c["downtime_hours_avoided"] * c["cost_per_downtime_hour"] + c["labour_hours_saved"] * c["labour_cost_per_hour"]
            + c["quality_savings"] + c["maintenance_savings"] + c["other_benefit"])


def compute_scenario(inputs, benefit_mult=1.0, cost_mult=1.0):
    """Compute one scenario. Returns a dict of results (all money in input currency)."""
    if benefit_mult < 0 or cost_mult < 0:
        raise ValueError("Scenario multipliers cannot be negative.")
    c = validate_inputs(inputs)
    one_time = sum(c[k] for k in ONE_TIME) * cost_mult
    recurring = sum(c[k] for k in RECURRING) * cost_mult
    full = annual_benefit(c) * (c["realisation_pct"] / 100) * benefit_mult
    benefits = [full * c["year1_ramp_pct"] / 100, full, full]
    costs = [one_time + recurring, recurring, recurring]
    net = [b - k for b, k in zip(benefits, costs)]
    cumulative, run = [], 0.0
    for n in net:
        run += n
        cumulative.append(run)
    tco = sum(costs)
    total_benefit = sum(benefits)
    net_benefit = total_benefit - tco
    roi = (net_benefit / tco * 100) if tco > 0 else None

    # Payback: one-time cost at month 0, then monthly net cash flow (benefit - recurring)/12.
    payback = None
    cum = -one_time
    if cum >= 0:
        payback = 0.0
    else:
        for m in range(1, YEARS * 12 + 1):
            monthly = (benefits[(m - 1) // 12] - recurring) / 12
            prev, cum = cum, cum + monthly
            if cum >= 0:
                payback = round((m - 1) + (-prev / monthly), 1)
                break
    r = c["discount_rate_pct"] / 100
    # NPV: one-time cost at t=0, yearly net operating cash flow discounted at year end.
    npv = (sum((benefits[i] - recurring) / (1 + r) ** (i + 1) for i in range(YEARS)) - one_time) if r > 0 else None
    breakeven_benefit_drop = (net_benefit / total_benefit * 100) if total_benefit > 0 and net_benefit > 0 else (0.0 if total_benefit > 0 else None)
    return {
        "one_time_cost": round(one_time, 2), "recurring_annual_cost": round(recurring, 2),
        "annual_benefit_full": round(full, 2), "benefits_by_year": [round(x, 2) for x in benefits],
        "costs_by_year": [round(x, 2) for x in costs], "net_by_year": [round(x, 2) for x in net],
        "cumulative_by_year": [round(x, 2) for x in cumulative], "tco_3yr": round(tco, 2),
        "total_benefit_3yr": round(total_benefit, 2), "net_benefit_3yr": round(net_benefit, 2),
        "roi_pct": None if roi is None else round(roi, 1), "payback_months": payback,
        "npv": None if npv is None else round(npv, 2), "benefit_drop_to_breakeven_pct": None if breakeven_benefit_drop is None else round(breakeven_benefit_drop, 1),
    }


def compute_case(inputs, multipliers=None):
    mult = {**DEFAULT_MULTIPLIERS, **(multipliers or {})}
    return {name: compute_scenario(inputs, m["benefit"], m["cost"]) for name, m in mult.items()}


def assumptions_text(inputs, multipliers=None, basis=None):
    c = validate_inputs(inputs)
    mult = {**DEFAULT_MULTIPLIERS, **(multipliers or {})}
    basis = basis or {}
    lines = [f"Horizon: {YEARS} years. One-time costs occur at the start; recurring costs apply each year.",
             f"Benefits at full run-rate: {annual_benefit(c):,.0f} per year before realisation. Realisation: {c['realisation_pct']:g}% of the estimated benefits are assumed to be achieved.",
             f"Year-1 benefit ramp-up: {c['year1_ramp_pct']:g}% of full benefits in year 1."]
    for name, m in mult.items():
        lines.append(f"{name} scenario: benefits x{m['benefit']:g}, costs x{m['cost']:g}.")
    if c["discount_rate_pct"] > 0:
        lines.append(f"NPV uses a discount rate of {c['discount_rate_pct']:g}%.")
    for k, v in basis.items():
        lines.append(f"Basis for {k}: {v}.")
    lines.append("All figures are estimates derived from the inputs above; they are not forecasts or guarantees.")
    return lines


def save_business_case(conn, actor, problem_id, title, inputs, solution_id=None, multipliers=None):
    require(actor, "edit")
    if not (title or "").strip():
        raise ValueError("A business case title is required.")
    results = compute_case(inputs, multipliers)          # validates inputs too
    payload = {"inputs": validate_inputs(inputs), "multipliers": {**DEFAULT_MULTIPLIERS, **(multipliers or {})},
               "basis": inputs.get("basis", {})}
    version = (one(conn, "SELECT COALESCE(MAX(version),0)+1 v FROM business_cases WHERE problem_id = ?", (problem_id,)) or {"v": 1})["v"]
    with transaction(conn):
        cid = insert(conn, "business_cases", {"problem_id": problem_id, "solution_id": solution_id, "title": title.strip(),
                                              "inputs_json": json.dumps(payload), "version": version, "created_by": actor.name})
        for scenario, res in results.items():
            insert(conn, "business_case_results", {"case_id": cid, "scenario": scenario, "results_json": json.dumps(res)})
        audit.log(conn, actor, "business_case.create", "business_case", cid,
                  {"title": title.strip(), "expected_roi_pct": results["Expected"]["roi_pct"], "version": version}, problem_id=problem_id)
    return cid, results


def load_business_case(conn, case_id):
    head = one(conn, "SELECT * FROM business_cases WHERE id = ?", (case_id,))
    if not head:
        return None
    payload = json.loads(head["inputs_json"])
    res = {r["scenario"]: json.loads(r["results_json"]) for r in rows(conn, "SELECT * FROM business_case_results WHERE case_id = ?", (case_id,))}
    return {**head, "payload": payload, "results": res,
            "assumptions": assumptions_text(payload["inputs"], payload["multipliers"], payload.get("basis"))}


def list_business_cases(conn, problem_id=None):
    sql, params = "SELECT * FROM business_cases", ()
    if problem_id:
        sql += " WHERE problem_id = ?"
        params = (problem_id,)
    return rows(conn, sql + " ORDER BY id DESC", params)
