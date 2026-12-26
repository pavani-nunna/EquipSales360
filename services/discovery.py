"""Organisations and business problem discovery (module 2)."""
from db.connection import insert, one, rows, scalar, transaction, update
from services import audit
from services.permissions import require

URGENCY_MIN, URGENCY_MAX = 1, 5


class ValidationError(ValueError):
    pass


def _clean(text):
    return (text or "").strip() or None


def create_organisation(conn, actor, name, industry=None, size_band=None, location=None, contact=None,
                        notes=None, legacy_customer_id=None, is_demo=False):
    require(actor, "edit")
    name = (name or "").strip()
    if not name:
        raise ValidationError("Organisation name is required.")
    with transaction(conn):
        oid = insert(conn, "organisations", {
            "name": name, "industry": _clean(industry), "size_band": _clean(size_band),
            "location": _clean(location), "contact": _clean(contact), "notes": _clean(notes),
            "legacy_customer_id": legacy_customer_id, "is_demo": int(bool(is_demo)), "created_by": actor.name,
        })
        audit.log(conn, actor, "organisation.create", "organisation", oid, {"name": name})
    return oid


def list_organisations(conn):
    return rows(conn, "SELECT * FROM organisations ORDER BY name")


def get_organisation(conn, org_id):
    return one(conn, "SELECT * FROM organisations WHERE id = ?", (org_id,))


def import_legacy_customers(conn, actor, legacy_customers):
    """Create organisations from legacy customer rows (dicts with id, company_name, category, location, contact_person).

    Already-imported customers are skipped (unique index), so this is safe to repeat.
    Returns (created, skipped). The legacy customers table is only ever read.
    """
    require(actor, "edit")
    created = skipped = 0
    for c in legacy_customers:
        if scalar(conn, "SELECT COUNT(*) FROM organisations WHERE legacy_customer_id = ?", (c["id"],)):
            skipped += 1
            continue
        create_organisation(conn, actor, c.get("company_name") or f"Customer {c['id']}",
                            industry=c.get("category"), location=c.get("location"),
                            contact=c.get("contact_person"), legacy_customer_id=c["id"],
                            notes="Imported from legacy customer record.")
        created += 1
    return created, skipped


def create_problem(conn, actor, org_id, title, **fields):
    require(actor, "edit")
    title = (title or "").strip()
    if not title:
        raise ValidationError("A problem title is required.")
    if not get_organisation(conn, org_id):
        raise ValidationError("Organisation does not exist.")
    urgency = fields.get("urgency")
    if urgency is not None and not (URGENCY_MIN <= int(urgency) <= URGENCY_MAX):
        raise ValidationError("Urgency must be between 1 and 5.")
    cost = fields.get("est_annual_cost")
    if cost is not None and float(cost) < 0:
        raise ValidationError("Estimated annual cost cannot be negative.")
    budget = fields.get("budget")
    if budget is not None and float(budget) < 0:
        raise ValidationError("Budget cannot be negative.")
    allowed = {"description", "process_area", "department", "current_process", "pain_points", "frequency",
               "impact_description", "est_annual_cost", "cost_basis", "data_available", "data_description",
               "urgency", "stakeholders_text", "constraints_text", "success_criteria", "ai_preference", "budget"}
    unknown = set(fields) - allowed
    if unknown:
        raise ValidationError(f"Unknown problem fields: {sorted(unknown)}")
    values = {k: (_clean(v) if isinstance(v, str) else v) for k, v in fields.items()}
    if cost is not None and not values.get("cost_basis"):
        values["cost_basis"] = "Estimated"
    values.setdefault("cost_basis", "Unknown")
    values["cost_basis"] = values["cost_basis"] or "Unknown"
    values["data_available"] = values.get("data_available") or "Unknown"
    values["ai_preference"] = values.get("ai_preference") or "Unsure"
    with transaction(conn):
        pid = insert(conn, "problems", {"org_id": org_id, "title": title, "created_by": actor.name, **values})
        audit.log(conn, actor, "problem.create", "problem", pid, {"title": title}, problem_id=pid)
    return pid


def update_problem(conn, actor, problem_id, **fields):
    require(actor, "edit")
    if not fields:
        return
    with transaction(conn):
        update(conn, "problems", problem_id, fields)
        audit.log(conn, actor, "problem.update", "problem", problem_id, {"fields": sorted(fields)}, problem_id=problem_id)


def get_problem(conn, problem_id):
    return one(conn, "SELECT p.*, o.name AS org_name, o.industry AS org_industry FROM problems p "
                     "JOIN organisations o ON o.id = p.org_id WHERE p.id = ?", (problem_id,))


def list_problems(conn, org_id=None):
    sql = ("SELECT p.*, o.name AS org_name, o.industry AS org_industry FROM problems p "
           "JOIN organisations o ON o.id = p.org_id")
    params = ()
    if org_id:
        sql += " WHERE p.org_id = ?"
        params = (org_id,)
    return rows(conn, sql + " ORDER BY p.id DESC", params)


def discovery_gaps(problem):
    """Plain-language list of information still missing from a problem record."""
    gaps = []
    checks = [
        ("description", "Problem description"), ("process_area", "Process area"), ("current_process", "How the process works today"),
        ("pain_points", "Specific pain points"), ("frequency", "How often it happens"), ("impact_description", "Business impact"),
        ("success_criteria", "Success criteria"), ("stakeholders_text", "Affected stakeholders"),
    ]
    for key, label in checks:
        if not (problem.get(key) or "").strip():
            gaps.append(label)
    if problem.get("est_annual_cost") is None:
        gaps.append("Estimated annual cost of the problem")
    if problem.get("data_available") in (None, "Unknown"):
        gaps.append("Whether relevant data exists")
    if problem.get("urgency") is None:
        gaps.append("Urgency")
    return gaps
