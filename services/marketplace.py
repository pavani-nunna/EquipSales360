"""AI Solution & Vendor Marketplace (module 4).

The catalogue starts EMPTY apart from clearly labelled generic solution
categories. The platform never invents vendors, prices, certifications or
performance claims. Every entry carries a verification status.
"""
from datetime import date

from db.connection import insert, one, rows, transaction, update
from services import audit
from services.constants import VERIFICATION_STATUSES
from services.permissions import require

FIELDS = ["name", "category", "provider", "suits_natures", "description", "use_cases", "industries", "data_requirements",
          "data_requirement_level", "integration_needs", "deployment_model", "cost_low", "cost_high", "cost_note",
          "cost_basis", "implementation_effort", "expected_benefits", "limitations", "risks", "human_oversight_needs",
          "maturity", "source_url", "source_note", "verification_status", "last_reviewed", "is_sample"]


def _check(values):
    if not (values.get("name") or "").strip():
        raise ValueError("A solution name is required.")
    status = values.get("verification_status", "Unverified")
    if status not in VERIFICATION_STATUSES:
        raise ValueError(f"Verification status must be one of {VERIFICATION_STATUSES}.")
    lo, hi = values.get("cost_low"), values.get("cost_high")
    for v in (lo, hi):
        if v is not None and float(v) < 0:
            raise ValueError("Costs cannot be negative.")
    if lo is not None and hi is not None and float(lo) > float(hi):
        raise ValueError("Cost low cannot be greater than cost high.")
    if status in ("Verified", "Based on supplied source") and not ((values.get("source_url") or "").strip() or (values.get("source_note") or "").strip()):
        raise ValueError(f"'{status}' requires a source (URL or note) so the claim can be checked.")
    if (lo is not None or hi is not None) and values.get("cost_basis") in (None, ""):
        raise ValueError("State the basis of the cost figures (e.g. Estimated, Based on supplied source).")


def add_solution(conn, actor, **values):
    require(actor, "edit")
    unknown = set(values) - set(FIELDS)
    if unknown:
        raise ValueError(f"Unknown fields: {sorted(unknown)}")
    values.setdefault("verification_status", "Unverified")
    values.setdefault("cost_basis", "Unverified")
    _check(values)
    values = {k: (v.strip() if isinstance(v, str) and v.strip() else (None if isinstance(v, str) else v)) for k, v in values.items()}
    values.setdefault("last_reviewed", date.today().isoformat())
    values["created_by"] = actor.name
    with transaction(conn):
        sid = insert(conn, "solutions", values)
        audit.log(conn, actor, "solution.create", "solution", sid, {"name": values["name"], "verification": values["verification_status"]})
    return sid


def update_solution(conn, actor, solution_id, **values):
    require(actor, "edit")
    cur = one(conn, "SELECT * FROM solutions WHERE id = ?", (solution_id,))
    if not cur:
        raise ValueError("Solution does not exist.")
    merged = {**cur, **values}
    _check(merged)
    with transaction(conn):
        update(conn, "solutions", solution_id, values)
        audit.log(conn, actor, "solution.update", "solution", solution_id, {"fields": sorted(values)})


def list_solutions(conn, verification=None, category=None, search=None):
    sql, params = "SELECT * FROM solutions WHERE 1=1", []
    if verification:
        sql += " AND verification_status = ?"
        params.append(verification)
    if category:
        sql += " AND category = ?"
        params.append(category)
    if search:
        sql += " AND (name LIKE ? OR description LIKE ? OR use_cases LIKE ? OR provider LIKE ?)"
        params += [f"%{search}%"] * 4
    return rows(conn, sql + " ORDER BY name", params)


def get_solution(conn, solution_id):
    return one(conn, "SELECT * FROM solutions WHERE id = ?", (solution_id,))


def categories(conn):
    return [r["category"] for r in conn.execute("SELECT DISTINCT category FROM solutions WHERE category IS NOT NULL ORDER BY 1")]


def sample_categories():
    """Generic, non-vendor solution categories used to seed the demo / starter catalogue.

    Costs are deliberately NOT included: the platform will not invent prices.
    """
    n1, n2, n3 = ("Prediction / pattern recognition from data",
                  "Document, text or image understanding",
                  "Content generation or conversational assistance")
    return [
        dict(name="Vibration-based predictive maintenance (generic category)", category="Predictive maintenance", provider="Generic category - vendor to be sourced",
             suits_natures=n1, description="Sensors measure vibration (and often temperature) on rotating equipment; models flag abnormal patterns before failure.",
             use_cases="Bearing, motor, pump and gearbox condition monitoring", industries="Manufacturing, Energy & utilities, Mining & construction",
             data_requirements="Continuous vibration data, maintenance and failure history, machine identifiers.", data_requirement_level="High",
             integration_needs="Sensor installation, data gateway, maintenance system (CMMS) link.", deployment_model="Edge sensors + cloud or on-premise analytics",
             implementation_effort="Medium", maturity="Established", human_oversight_needs="Maintenance engineers review alerts and decide on interventions.",
             limitations="Needs enough failure examples to validate; alerts require engineering judgement.", risks="False alarms erode trust; missed failures; sensor placement quality.",
             expected_benefits="Fewer unplanned stoppages; better maintenance planning (to be quantified per site).",
             source_note="Generic description written for this application as sample information.", verification_status="Sample information", is_sample=1),
        dict(name="Threshold / schedule-based condition monitoring (generic category)", category="Condition monitoring", provider="Generic category - vendor to be sourced",
             suits_natures=n1, description="Fixed alarm limits on vibration, temperature or runtime hours plus scheduled inspections; no machine learning.",
             use_cases="Simple alarm limits on critical assets", industries="All", data_requirements="Basic sensor readings or manual inspection logs.",
             data_requirement_level="Low", integration_needs="Basic sensors and alarm routing.", deployment_model="On-premise",
             implementation_effort="Low", maturity="Established", human_oversight_needs="Technicians respond to alarms.",
             limitations="Cannot learn machine-specific patterns; may miss slow degradation or raise nuisance alarms.", risks="Poorly tuned thresholds.",
             expected_benefits="Low-cost first layer of protection (to be quantified per site).",
             source_note="Generic description written for this application as sample information.", verification_status="Sample information", is_sample=1),
        dict(name="Document and invoice data extraction (generic category)", category="Document AI", provider="Generic category - vendor to be sourced",
             suits_natures=n2, description="Extracts fields from scanned or digital documents and routes exceptions to a person.",
             use_cases="Invoice capture, delivery notes, forms", industries="All", data_requirements="Sample documents representing each layout.",
             data_requirement_level="Medium", integration_needs="ERP or document system integration.", deployment_model="Cloud or on-premise",
             implementation_effort="Medium", maturity="Established", human_oversight_needs="Reviewer checks low-confidence extractions.",
             limitations="Accuracy varies with document quality and layout variety.", risks="Silent extraction errors reaching financial systems.",
             source_note="Generic description written for this application as sample information.", verification_status="Sample information", is_sample=1),
        dict(name="Generative AI knowledge assistant (generic category)", category="Generative AI assistant", provider="Generic category - vendor to be sourced",
             suits_natures=n3, description="Answers staff questions from approved internal documents, with citations to the source text.",
             use_cases="Policy and procedure Q&A, drafting support", industries="All", data_requirements="Curated, current internal documents.",
             data_requirement_level="Medium", integration_needs="Document repository access; access controls.", deployment_model="Cloud or private deployment",
             implementation_effort="Medium", maturity="Emerging", human_oversight_needs="Staff verify answers before acting on them.",
             limitations="Can produce plausible but wrong answers; depends on document quality.", risks="Hallucination; exposure of confidential documents.",
             source_note="Generic description written for this application as sample information.", verification_status="Sample information", is_sample=1),
    ]


def load_sample_categories(conn, actor):
    """Insert the generic sample categories that are not already present. Returns number added."""
    require(actor, "edit")
    existing = {r["name"] for r in conn.execute("SELECT name FROM solutions")}
    added = 0
    for s in sample_categories():
        if s["name"] not in existing:
            add_solution(conn, actor, **s)
            added += 1
    return added
