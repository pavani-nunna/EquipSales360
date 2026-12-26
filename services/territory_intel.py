"""AI-Powered Market & Territory Intelligence (module 16).

Connects territory records with solution demand and a consultative sales brief.
Honesty rules (same as the rest of the platform):
* the Opportunity Index is a transparent weighted formula, not a forecast;
* solution recommendations come only from the catalogue you maintain (Solution Marketplace);
* ROI / payback figures are ESTIMATES built from stated, editable assumptions and are labelled so;
* the strategy brief works offline with a deterministic template; a live LLM is optional and its
  output is clearly labelled.
"""
import json
import re
from datetime import date, datetime

from ai import assistant
from db.connection import one, rows, scalar, transaction
from services import audit, finance, marketplace, matching
from services.permissions import require

# ---- Opportunity index ---------------------------------------------------------------
DEMAND_REF_INR = 500_000_000      # INR 50 crore of addressable demand counts as "full" demand
ACCOUNTS_REF = 100                # 100 active accounts counts as "full" account density
WEIGHTS = {"demand": 0.50, "accounts": 0.20, "readiness": 0.30}
HIGH_PRIORITY = 70.0
MEDIUM_PRIORITY = 50.0

PERSONAS = ["Plant / Operations Head", "Maintenance Head", "CFO / Finance Head", "Procurement Head",
            "CEO / Managing Director", "IT / Digital Head"]


def _non_negative(name, value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number.") from None
    if v != v or v in (float("inf"), float("-inf")) or v < 0:
        raise ValueError(f"{name} must be a finite number that is zero or more.")
    return v


def calculate_opportunity_score(demand_inr, active_accounts, ai_readiness_score):
    """Territory Opportunity Index, 0-100.

    = 100 x (0.50 x demand/INR 50 Cr + 0.20 x accounts/100 + 0.30 x readiness/100), each ratio capped at 1.
    ``ai_readiness_score`` is on a 0-100 scale. Invalid input raises ValueError (never silently corrected).
    """
    demand = _non_negative("Addressable demand", demand_inr)
    accounts = _non_negative("Active accounts", active_accounts)
    readiness = _non_negative("AI readiness score", ai_readiness_score)
    if readiness > 100:
        raise ValueError("AI readiness score must be between 0 and 100.")
    score = 100 * (WEIGHTS["demand"] * min(demand / DEMAND_REF_INR, 1)
                   + WEIGHTS["accounts"] * min(accounts / ACCOUNTS_REF, 1)
                   + WEIGHTS["readiness"] * readiness / 100)
    return round(score, 1)


def priority_band(score):
    if score is None:
        return "Not scored"
    return "High" if score >= HIGH_PRIORITY else ("Medium" if score >= MEDIUM_PRIORITY else "Low")


# ---- CRUD ----------------------------------------------------------------------------
def get_all_territories(conn):
    out = rows(conn, "SELECT * FROM territory_intelligence ORDER BY opportunity_score DESC, territory_name")
    for t in out:
        t["priority"] = priority_band(t["opportunity_score"])
    return out


def get_territory(conn, territory_id):
    return one(conn, "SELECT * FROM territory_intelligence WHERE id = ?", (territory_id,))


def upsert_territory(conn, actor, data):
    """Create or update a territory by name; the opportunity score is always computed, never typed in."""
    require(actor, "edit")
    name = (data.get("territory_name") or "").strip()
    if not name:
        raise ValueError("Territory name is required.")
    accounts = _non_negative("Active accounts", data.get("active_accounts", 0))
    if accounts != int(accounts):
        raise ValueError("Active accounts must be a whole number.")
    demand = _non_negative("Addressable demand", data.get("addressable_demand_inr", 0))
    readiness = _non_negative("AI readiness score", data.get("ai_readiness_score", 0))
    score = calculate_opportunity_score(demand, accounts, readiness)
    clean = lambda k: (data.get(k) or "").strip() or None
    values = (name, clean("region"), clean("primary_industry"), int(accounts), demand, readiness, clean("top_pain_points"),
              clean("recommended_ai_solutions"), score, clean("strategy_summary"), datetime.now().isoformat(timespec="seconds"))
    with transaction(conn):
        existed = bool(scalar(conn, "SELECT COUNT(*) FROM territory_intelligence WHERE territory_name = ?", (name,)))
        conn.execute(
            "INSERT INTO territory_intelligence (territory_name, region, primary_industry, active_accounts, addressable_demand_inr, "
            "ai_readiness_score, top_pain_points, recommended_ai_solutions, opportunity_score, strategy_summary, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(territory_name) DO UPDATE SET region=excluded.region, "
            "primary_industry=excluded.primary_industry, active_accounts=excluded.active_accounts, "
            "addressable_demand_inr=excluded.addressable_demand_inr, ai_readiness_score=excluded.ai_readiness_score, "
            "top_pain_points=excluded.top_pain_points, recommended_ai_solutions=excluded.recommended_ai_solutions, "
            "opportunity_score=excluded.opportunity_score, "
            "strategy_summary=COALESCE(excluded.strategy_summary, territory_intelligence.strategy_summary), updated_at=excluded.updated_at",
            values)
        tid = scalar(conn, "SELECT id FROM territory_intelligence WHERE territory_name = ?", (name,))
        audit.log(conn, actor, "territory.update" if existed else "territory.create", "territory_intelligence", tid,
                  {"name": name, "opportunity_score": score})
    return tid


def save_strategy_summary(conn, actor, territory_id, summary):
    require(actor, "edit")
    if not get_territory(conn, territory_id):
        raise ValueError("Territory does not exist.")
    with transaction(conn):
        conn.execute("UPDATE territory_intelligence SET strategy_summary = ?, updated_at = ? WHERE id = ?",
                     ((summary or "").strip() or None, datetime.now().isoformat(timespec="seconds"), territory_id))
        audit.log(conn, actor, "territory.strategy_saved", "territory_intelligence", territory_id, {})


def summary_stats(territories):
    """KPI numbers for the overview tab."""
    scores = [t["opportunity_score"] for t in territories if t["opportunity_score"] is not None]
    return {"total_demand": sum(t["addressable_demand_inr"] or 0 for t in territories), "count": len(territories),
            "avg_score": round(sum(scores) / len(scores), 1) if scores else None,
            "high_priority": sum(1 for s in scores if s >= HIGH_PRIORITY)}


def split_points(text):
    return [p.strip() for p in re.split(r"[;\n]|,(?![^()]*\))", text or "") if p.strip()]


# ---- Legacy sales data (read-only) -----------------------------------------------------
def legacy_context(conn):
    """Read-only summary of the original territories/customers/leads/targets, if this database has them."""
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "territories" not in names:
        return []
    has = lambda t: t in names
    out = rows(conn, "SELECT id, territory_name, state, district FROM territories ORDER BY id")
    for t in out:
        t["customers"] = scalar(conn, "SELECT COUNT(*) FROM customers WHERE territory_id = ?", (t["id"],)) if has("customers") else 0
        if has("leads"):
            t["leads"] = scalar(conn, "SELECT COUNT(*) FROM leads WHERE territory_id = ?", (t["id"],))
            t["pipeline_inr"] = scalar(conn, "SELECT COALESCE(SUM(estimated_value),0) FROM leads WHERE territory_id = ? AND stage NOT IN ('Won','Lost')", (t["id"],))
        else:
            t["leads"], t["pipeline_inr"] = 0, 0
        t["target_inr"] = scalar(conn, "SELECT COALESCE(SUM(target_amount),0) FROM territory_monthly_sales_targets WHERE territory_id = ? AND target_year = ?",
                                 (t["id"], date.today().year)) if has("territory_monthly_sales_targets") else 0
    return out


# ---- Solution demand matching --------------------------------------------------------------
# Pain-point themes -> words that identify the theme in free text, and the words that identify a solution addressing it.
THEMES = {
    "downtime & equipment failure": (("downtime", "breakdown", "failure", "bearing", "unplanned", "stoppage", "maintenance", "wear", "vibration", "reliability"),
                                     ("predictive maintenance", "condition monitoring", "vibration", "bearing")),
    "paperwork & compliance": (("paperwork", "documentation", "compliance", "invoice", "records", "manual data", "audit", "reporting", "regulatory", "batch record"),
                               ("document ai", "invoice", "data extraction", "scanned")),
    "knowledge & skills": (("skill", "training", "knowledge", "sop", "procedure", "attrition", "onboarding", "queries", "know-how"),
                           ("knowledge assistant", "generative", "procedure", "q&a")),
}
DEFAULT_ASSUMPTIONS = {"avoidable_loss_per_customer": 6_000_000.0, "benefit_capture_pct": 25.0, "default_one_time_cost": 800_000.0,
                       "default_annual_cost": 300_000.0, "realisation_pct": 70.0, "year1_ramp_pct": 50.0}


def _themes_for(text):
    t = (text or "").lower()
    return {name for name, (kw, _) in THEMES.items() if any(k in t for k in kw)}


def _solution_text(s):
    return " ".join(str(s.get(k) or "") for k in ("name", "category", "description", "use_cases", "suits_natures")).lower()


def _estimate_impact(solution, assumptions):
    """Per-customer indicative ROI / payback using finance.compute_case and the stated assumptions."""
    a = {**DEFAULT_ASSUMPTIONS, **(assumptions or {})}
    if solution.get("cost_low") is not None or solution.get("cost_high") is not None:
        vals = [v for v in (solution.get("cost_low"), solution.get("cost_high")) if v is not None]
        one_time, cost_note = sum(vals) / len(vals), f"one-time cost = midpoint of recorded range ({solution.get('cost_basis')})"
    else:
        one_time, cost_note = a["default_one_time_cost"], "one-time cost is an ILLUSTRATIVE assumption (no cost recorded for this solution)"
    inputs = {"implementation_cost": one_time, "license_annual": a["default_annual_cost"],
              "other_benefit": a["avoidable_loss_per_customer"] * a["benefit_capture_pct"] / 100,
              "realisation_pct": a["realisation_pct"], "year1_ramp_pct": a["year1_ramp_pct"]}
    res = finance.compute_case(inputs)
    e, c = res["Expected"], res["Conservative"]
    return {"label": "Estimate (illustrative assumptions)", "cost_note": cost_note, "expected_roi_pct": e["roi_pct"], "expected_payback_months": e["payback_months"],
            "conservative_roi_pct": c["roi_pct"], "conservative_payback_months": c["payback_months"], "net_benefit_3yr_expected": e["net_benefit_3yr"]}


def analyze_solution_demand(conn, territory_id, assumptions=None):
    """Rank catalogue solutions (and legacy-library equipment, if any) against a territory's pain points and industry.

    Returns a list of dicts sorted best-first: name, kind, fit_score (0-100), why (list of reasons), verification status and an
    ``impact`` estimate. Solutions that address none of the territory's pain points are not returned.
    """
    t = get_territory(conn, territory_id)
    if not t:
        raise ValueError("Territory does not exist.")
    pain_text = t["top_pain_points"] or ""
    themes = _themes_for(pain_text)
    points = split_points(pain_text)
    sols = marketplace.list_solutions(conn)
    matched = {}
    if sols:
        m = matching.match({"org_industry": t["primary_industry"], "data_available": "Unknown"}, sols, readiness_percent=t["ai_readiness_score"])
        matched = {r["solution"]["id"]: r for r in m["results"]}
    out = []
    for s in sols:
        txt = _solution_text(s)
        hit = [name for name in themes if any(k in txt for k in THEMES[name][1])]
        direct = [p for p in points if any(w in txt for w in re.findall(r"[a-z]{5,}", p.lower()))]
        if not hit and not direct:
            continue
        relevance = min(100, 60 * len(hit) + 20 * len(direct)) if hit else min(60, 20 * len(direct))
        mr = matched.get(s["id"])
        context = mr["total"] if mr and mr["total"] is not None else 50.0
        why = [f"Addresses pain-point theme: {h}." for h in hit] + [f"Text overlap with stated pain point '{p}'." for p in direct[:2]]
        if mr:
            why += [f"{matching.LABELS[k]}: {v[1]}" for k, v in mr["criteria"].items() if k in ("industry_fit", "readiness_fit", "maturity")]
        out.append({"id": s["id"], "name": s["name"], "kind": "AI solution", "fit_score": round(0.6 * relevance + 0.4 * context, 1),
                    "relevance": relevance, "context_score": context, "why": why, "verification_status": s["verification_status"],
                    "impact": _estimate_impact(s, assumptions)})
    out += _legacy_equipment(conn, t, points)
    out.sort(key=lambda r: (-r["fit_score"], r["name"]))
    return out


def _legacy_equipment(conn, t, points):
    """Read-only look at the legacy equipment library for models whose application text matches the pain points/industry."""
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "equipment" not in names:
        return []
    words = set(re.findall(r"[a-z]{5,}", " ".join(points + [t["primary_industry"] or ""]).lower()))
    res = []
    for e in rows(conn, "SELECT manufacturer, model_name, equipment_type, primary_application, notes FROM equipment"):
        txt = " ".join(str(e.get(k) or "") for k in ("equipment_type", "primary_application", "notes")).lower()
        common = sorted(w for w in words if w in txt)
        if common:
            res.append({"id": None, "name": f"{e['manufacturer'] or ''} {e['model_name'] or ''}".strip(), "kind": "Equipment (legacy library)",
                        "fit_score": min(60.0, 20.0 * len(common)), "relevance": None, "context_score": None,
                        "why": ["Application text matches: " + ", ".join(common) + ". Keyword match only: confirm suitability with an engineer."],
                        "verification_status": "Unverified", "impact": None})
    return res


# ---- Sales strategy ---------------------------------------------------------------------------
PERSONA_ANGLE = {
    "Plant / Operations Head": ("keeping lines running and output predictable", "How much unplanned stoppage did you have last quarter, and what did each hour cost you?"),
    "Maintenance Head": ("catching faults early so work can be planned, not rushed", "Which assets cause most emergency call-outs, and how do you find out about problems today?"),
    "CFO / Finance Head": ("a clear, conservative business case with a defined payback", "What payback period and evidence would you need before approving a pilot?"),
    "Procurement Head": ("transparent scope, verified supplier information and total cost over three years", "What supplier verification and reference checks must a proposal pass?"),
    "CEO / Managing Director": ("competitiveness and risk reduction without disrupting operations", "Where do operational losses most limit growth in this plant today?"),
    "IT / Digital Head": ("integration effort, data security and who maintains the solution", "Which systems hold the relevant data, and what security rules apply to using it?"),
}


def _next_action(t, top):
    r = t["ai_readiness_score"] or 0
    sol = top["name"] if top else "a scoped pilot"
    if r < 45:
        return (f"Offer a data and AI-readiness review before any pilot (territory readiness is {r:g}/100): agree what data exists and who owns it. "
                f"Keep {sol} as a later option.")
    if r < 65:
        return f"Propose a small, human-reviewed pilot of {sol} at one lead account, with success measures agreed in writing before work starts."
    return f"Request a discovery meeting with the target persona to scope a pilot business case for {sol}, and prepare conservative/expected scenarios."


def _template_strategy(t, persona, ranked):
    industry = t["primary_industry"] or "industrial"
    points = split_points(t["top_pain_points"])
    pain = points[0] if points else "operational losses"
    top = ranked[0] if ranked else None
    angle, persona_q = PERSONA_ANGLE.get(persona, (f"outcomes that matter to a {persona}", f"What would make this worthwhile for you as {persona}?"))
    sol_line = f"Options worth discussing include {', '.join(r['name'] for r in ranked[:2])}." if ranked else "No catalogue solution is matched yet; start with discovery."
    value_prop = (f"For {persona} in the {t['territory_name']} ({industry}), the opportunity is {angle}. Local operations report {pain.lower()}. "
                  f"{sol_line} Any recommendation would be based on your data, reviewed by your own engineers, and proven in a limited pilot before wider commitment.")
    questions = [persona_q,
                 f"You may face {pain.lower()}: how often does it happen, how is it detected, and what does one occurrence cost?",
                 "What data do you already record about this, and who owns it? What would you need to see before trusting an automated alert?"]
    email = {"subject": f"{industry}: reducing {pain.lower()} - a short conversation?",
             "body": (f"Hello [Name],\n\nWe work with {industry.lower()} operations in the {t['territory_name']} area. A recurring theme we hear is {pain.lower()}.\n\n"
                      f"As {persona}, you may care most about {angle}. We would like to understand how this works at [Company] today and share what has been practical for similar sites, "
                      "with no commitment and no assumption that AI is the right answer - sometimes simpler fixes work better.\n\n"
                      "Would you be open to a 30-minute conversation next week?\n\nBest regards,\n[Your name]")}
    return {"value_proposition": value_prop, "discovery_questions": questions, "outreach": email, "next_action": _next_action(t, top)}


def _parse_live(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON object found")
    d = json.loads(m.group(0))
    q = [str(x) for x in d["discovery_questions"]][:3]
    o = d["outreach"]
    if len(q) != 3 or not str(d["value_proposition"]).strip() or not str(d["next_action"]).strip():
        raise ValueError("incomplete")
    return {"value_proposition": str(d["value_proposition"]), "discovery_questions": q,
            "outreach": {"subject": str(o["subject"]), "body": str(o["body"])}, "next_action": str(d["next_action"])}


def generate_sales_strategy(conn, territory_id, buyer_persona="Plant / Operations Head", env=None, provider=None, actor_name="System", assumptions=None):
    """Consultative sales brief: value proposition, 3 discovery questions, outreach message, next action.

    Uses a live provider when configured (output must be valid and is labelled), otherwise - or when the call fails or returns
    something unusable - a deterministic rule-based template. Never raises because of provider problems.
    """
    persona = (buyer_persona or "").strip()
    if not persona:
        raise ValueError("Choose a buyer persona.")
    t = get_territory(conn, territory_id)
    if not t:
        raise ValueError("Territory does not exist.")
    ranked = analyze_solution_demand(conn, territory_id, assumptions)
    result = _template_strategy(t, persona, ranked)
    prompt = (f"Task: write a consultative B2B sales brief for the buyer persona '{persona}'.\n"
              f"Territory: {t['territory_name']} ({t['region']}); industry: {t['primary_industry']}; active accounts: {t['active_accounts']}; "
              f"AI readiness score (0-100): {t['ai_readiness_score']}; pain points: {t['top_pain_points']}.\n"
              f"Catalogue solutions that match (use ONLY these, invent no vendors, prices, statistics or claims): "
              f"{', '.join(r['name'] for r in ranked[:3]) or 'none'}.\n"
              'Reply with ONLY a JSON object: {"value_proposition": str, "discovery_questions": [3 strings], '
              '"outreach": {"subject": str, "body": str}, "next_action": str}. Keep the tone consultative and honest; say AI may not be the right answer where that is true.')
    gen = assistant.generate(conn, actor_name, "Territory sales strategy", prompt, env=env, provider=provider)
    mode, notice = gen["mode"], gen["notice"]
    if gen["text"] is not None:
        try:
            result = _parse_live(gen["text"])
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            mode, notice = "fallback", f"{gen['provider']} returned an answer that could not be used; the offline template was used instead."
    result.update({"mode": mode, "provider": gen["provider"], "notice": notice, "persona": persona, "territory": t["territory_name"],
                   "top_solutions": [r["name"] for r in ranked[:3]], "review_note": assistant.REVIEW_NOTE})
    return result


def strategy_as_text(s):
    qs = "\n".join(f"{i}. {q}" for i, q in enumerate(s["discovery_questions"], 1))
    return (f"SALES BRIEF - {s['territory']} - {s['persona']}\n\n1. EXECUTIVE VALUE PROPOSITION\n{s['value_proposition']}\n\n"
            f"2. TOP 3 DISCOVERY QUESTIONS\n{qs}\n\n3. OUTREACH MESSAGE\nSubject: {s['outreach']['subject']}\n\n{s['outreach']['body']}\n\n"
            f"4. RECOMMENDED NEXT SALES ACTION\n{s['next_action']}\n\n[{s['notice']}] {s['review_note']}\n")
