"""AI Solution Matching (module 5): transparent, weighted, explainable.

Output is "highest match by the stated criteria" - never "the best solution".
Criteria that cannot be assessed from the available data are EXCLUDED and
listed, rather than guessed. A person must review every result.
"""
DEFAULT_WEIGHTS = {"problem_fit": 30, "data_fit": 20, "readiness_fit": 15, "industry_fit": 10, "budget_fit": 10,
                   "maturity": 10, "information_reliability": 5}
LABELS = {"problem_fit": "Problem-type fit", "data_fit": "Data requirement vs data available",
          "readiness_fit": "Organisational readiness vs implementation effort", "industry_fit": "Industry fit",
          "budget_fit": "Budget fit", "maturity": "Solution maturity", "information_reliability": "Reliability of the information about the solution"}
DATA_RANK = {"None": 0, "Limited": 1, "Moderate": 2, "Good": 3}
NEED_RANK = {"Low": 0, "Medium": 1, "High": 2}
REQUIRED_READINESS = {"Low": 40, "Medium": 60, "High": 75}
MATURITY = {"Established": 100, "Emerging": 60, "Experimental": 20}
RELIABILITY = {"Verified": 100, "Based on supplied source": 80, "Estimated": 50, "Sample information": 30, "Unverified": 20}
DISCLAIMER = ("Matching is based only on the criteria listed and on the information entered. It is a starting point for human review, "
              "not a recommendation to buy. Verify every claim with the supplier.")


def _csv(text):
    return [t.strip().lower() for t in (text or "").replace(";", ",").split(",") if t.strip()]


def score_solution(problem, solution, readiness_percent=None, budget=None, problem_nature=None):
    """Return {"criteria": {key: {score, explanation}}, "excluded": {key: reason}}."""
    crit, excl = {}, {}

    suits = _csv(solution.get("suits_natures"))
    if problem_nature and suits:
        ok = problem_nature.lower() in suits
        crit["problem_fit"] = (100 if ok else 0, f"Solution is intended for: {solution['suits_natures']}. Problem nature: {problem_nature}.")
    else:
        excl["problem_fit"] = "Needs an assessment (problem nature) and the solution's intended problem types."

    inds = _csv(solution.get("industries"))
    industry = (problem.get("org_industry") or "").lower()
    if inds and industry:
        ok = "all" in inds or any(industry in i or i in industry for i in inds)
        crit["industry_fit"] = (100 if ok else 30, f"Solution industries: {solution['industries']}. Organisation industry: {problem['org_industry']}.")
    else:
        excl["industry_fit"] = "Industry unknown for the organisation or the solution."

    have, need = DATA_RANK.get(problem.get("data_available")), NEED_RANK.get(solution.get("data_requirement_level"))
    if have is not None and need is not None:
        shortfall = need - have
        score = 100 if shortfall <= 0 else (50 if shortfall == 1 else 10)
        crit["data_fit"] = (score, f"Data available: {problem['data_available']}; solution needs: {solution['data_requirement_level']} data volume/quality.")
    else:
        excl["data_fit"] = "Data availability of the problem or data requirement of the solution is unknown."

    req = REQUIRED_READINESS.get(solution.get("implementation_effort"))
    if readiness_percent is not None and req is not None:
        score = 100 if readiness_percent >= req else max(0, round(100 - 4 * (req - readiness_percent)))
        crit["readiness_fit"] = (score, f"Readiness {readiness_percent}% vs {req}% typically needed for '{solution['implementation_effort']}' effort.")
    else:
        excl["readiness_fit"] = "No readiness assessment for this organisation, or implementation effort unknown."

    hi, lo = solution.get("cost_high"), solution.get("cost_low")
    if budget is not None and (hi is not None or lo is not None):
        top = hi if hi is not None else lo
        bottom = lo if lo is not None else hi
        if top <= budget:
            crit["budget_fit"] = (100, f"Stated cost up to {top:,.0f} is within budget {budget:,.0f} ({solution['cost_basis']}).")
        elif bottom <= budget:
            crit["budget_fit"] = (60, f"Cost range {bottom:,.0f}-{top:,.0f} overlaps budget {budget:,.0f} ({solution['cost_basis']}).")
        else:
            crit["budget_fit"] = (10, f"Lowest stated cost {bottom:,.0f} exceeds budget {budget:,.0f} ({solution['cost_basis']}).")
    else:
        excl["budget_fit"] = "No budget given or no cost information for the solution (the platform does not invent prices)."

    if solution.get("maturity") in MATURITY:
        crit["maturity"] = (MATURITY[solution["maturity"]], f"Maturity: {solution['maturity']}.")
    else:
        excl["maturity"] = "Maturity not recorded."

    crit["information_reliability"] = (RELIABILITY[solution["verification_status"]],
                                       f"Information status: {solution['verification_status']}.")
    return {"criteria": crit, "excluded": excl}


def match(problem, solutions, weights=None, readiness_percent=None, budget=None, problem_nature=None):
    weights = {**DEFAULT_WEIGHTS, **(weights or {})}
    if any(w < 0 for w in weights.values()):
        raise ValueError("Weights cannot be negative.")
    results = []
    for sol in solutions:
        s = score_solution(problem, sol, readiness_percent, budget, problem_nature)
        used = {k: v for k, v in s["criteria"].items() if weights.get(k, 0) > 0}
        wsum = sum(weights[k] for k in used)
        total = round(sum(weights[k] * v[0] for k, v in used.items()) / wsum, 1) if wsum else None
        missing_req = []
        if not sol.get("data_requirements"):
            missing_req.append("Data requirements not documented")
        if not sol.get("integration_needs"):
            missing_req.append("Integration needs not documented")
        if problem.get("data_available") in ("None", "Limited") and sol.get("data_requirement_level") in ("Medium", "High"):
            missing_req.append("Data gap: the solution needs more data than is currently available")
        questions = ["Which of these claims can you support with references or a pilot on comparable data?",
                     "What data, volume and history are needed, and what accuracy is achieved on data like ours?"]
        if sol.get("integration_needs"):
            questions.append(f"Integration: {sol['integration_needs']} - what effort and cost does this involve for us?")
        if sol.get("limitations"):
            questions.append(f"How are these limitations addressed in practice: {sol['limitations']}")
        questions.append("How do users review, override and audit outputs? How are errors detected and reported?")
        questions.append("What are all recurring costs (licences, support, cloud, retraining) over three years?")
        results.append({"solution": sol, "total": total, "criteria": s["criteria"], "excluded": s["excluded"],
                        "weights_used": {k: weights[k] for k in used}, "missing_requirements": missing_req,
                        "vendor_questions": questions})
    results.sort(key=lambda r: (r["total"] is None, -(r["total"] or 0), r["solution"]["name"]))
    return {"results": results, "disclaimer": DISCLAIMER}
