"""AI Performance & Reliability Monitor (module 14).

Honesty rules:
* Rates are only presented as meaningful when the sample is large enough
  (MIN_SAMPLE). Below that the monitor says "insufficient sample" and shows the
  raw counts instead of a percentage verdict.
* Each rate comes with a Wilson 95% confidence interval so uncertainty is visible.
* Every record carries a data label (Actual / Estimated / Demonstration (simulated)).
"""
import math
import random

from db.connection import insert, rows, scalar, transaction
from services import audit
from services.permissions import require

MIN_SAMPLE = 30           # minimum labelled cases before accuracy-type rates are called meaningful
MIN_EVENTS = 5            # minimum positive events (failures) before recall is called meaningful
PRECISION_FLOOR = 0.70
RECALL_FLOOR = 0.70
OVERRIDE_CEILING = 0.30


def wilson(successes, n, z=1.96):
    if n <= 0:
        return None
    p = successes / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)


def metrics(tp, fp, tn, fn, alerts_raised=0, human_overrides=0, min_sample=MIN_SAMPLE):
    for name, v in (("tp", tp), ("fp", fp), ("tn", tn), ("fn", fn), ("alerts_raised", alerts_raised), ("human_overrides", human_overrides)):
        if v < 0:
            raise ValueError(f"{name} cannot be negative.")
    if human_overrides > alerts_raised:
        raise ValueError("Human overrides cannot exceed alerts raised.")
    n = tp + fp + tn + fn
    out = {"sample_size": n, "counts": {"tp": tp, "fp": fp, "tn": tn, "fn": fn}, "statements": [], "alerts": []}
    sufficient = n >= min_sample
    out["sufficient_sample"] = sufficient
    positives = tp + fn
    if not sufficient:
        out["statements"].append(f"Insufficient sample: {n} labelled cases (at least {min_sample} needed). "
                                 "Rates are not shown as conclusions and no reliability claim can be made.")
        out.update(precision=None, recall=None, false_alarm_rate=None, accuracy=None)
    else:
        out["precision"] = round(tp / (tp + fp), 3) if tp + fp else None
        out["recall"] = round(tp / positives, 3) if positives else None
        out["false_alarm_rate"] = round(fp / (fp + tn), 3) if fp + tn else None
        out["accuracy"] = round((tp + tn) / n, 3)
        out["ci"] = {"precision": wilson(tp, tp + fp), "recall": wilson(tp, positives),
                     "false_alarm_rate": wilson(fp, fp + tn)}
        if positives < MIN_EVENTS:
            out["statements"].append(f"Only {positives} real failures/positive events in the sample (at least {MIN_EVENTS} needed): "
                                     "recall is based on very few events and must not be relied on.")
        else:
            if out["recall"] is not None and out["recall"] < RECALL_FLOOR:
                out["alerts"].append(f"Recall {out['recall']:.0%} is below {RECALL_FLOOR:.0%}: real failures are being missed.")
        if out["precision"] is not None and out["precision"] < PRECISION_FLOOR:
            out["alerts"].append(f"Precision {out['precision']:.0%} is below {PRECISION_FLOOR:.0%}: many alerts are false alarms.")
        out["statements"].append("Rates describe performance on this sample only; wide confidence intervals mean the true rate may differ.")
    out["human_correction_rate"] = round(human_overrides / alerts_raised, 3) if alerts_raised >= min_sample else None
    if alerts_raised and alerts_raised < min_sample:
        out["statements"].append(f"Human correction rate not shown: only {alerts_raised} alerts (at least {min_sample} needed).")
    if out["human_correction_rate"] is not None and out["human_correction_rate"] > OVERRIDE_CEILING:
        out["alerts"].append(f"People overrode {out['human_correction_rate']:.0%} of alerts (above {OVERRIDE_CEILING:.0%}): review trust and thresholds.")
    return out


def add_record(conn, actor, project_id, period_label, tp, fp, tn, fn, alerts_raised, human_overrides,
               downtime_hours=None, notes=None, data_label="Actual"):
    require(actor, "edit")
    if not (period_label or "").strip():
        raise ValueError("Period label is required.")
    metrics(tp, fp, tn, fn, alerts_raised, human_overrides)   # validates
    with transaction(conn):
        rid = insert(conn, "performance_records", {
            "project_id": project_id, "period_label": period_label.strip(), "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "alerts_raised": alerts_raised, "human_overrides": human_overrides, "downtime_hours": downtime_hours,
            "notes": notes, "data_label": data_label, "created_by": actor.name})
        audit.log(conn, actor, "performance.record", "performance", rid, {"period": period_label, "label": data_label})
    return rid


def records(conn, project_id):
    return rows(conn, "SELECT * FROM performance_records WHERE project_id = ? ORDER BY id", (project_id,))


def summarise(conn, project_id):
    recs = records(conn, project_id)
    if not recs:
        return None
    tot = {k: sum(r[k] for r in recs) for k in ("tp", "fp", "tn", "fn", "alerts_raised", "human_overrides")}
    m = metrics(**tot)
    m["labels"] = sorted({r["data_label"] for r in recs})
    m["periods"] = len(recs)
    m["downtime_hours_total"] = sum(r["downtime_hours"] or 0 for r in recs)
    return m


def add_issue(conn, actor, project_id, title, severity, description=None):
    require(actor, "edit")
    if not (title or "").strip():
        raise ValueError("Issue title is required.")
    with transaction(conn):
        iid = insert(conn, "issues", {"project_id": project_id, "title": title.strip(), "severity": severity,
                                      "description": description, "created_by": actor.name})
        audit.log(conn, actor, "issue.create", "issue", iid, {"title": title, "severity": severity})
    return iid


def issues(conn, project_id):
    return rows(conn, "SELECT * FROM issues WHERE project_id = ? ORDER BY id DESC", (project_id,))


def simulate_vibration(seed=7, machines=("BRG-A", "BRG-B", "BRG-C"), days=90):
    """Deterministic SYNTHETIC vibration data (demonstration only; not real measurements).

    Machine BRG-B develops a fault from day 55 and fails on day 80; BRG-C degrades but is
    serviced; BRG-A stays normal. Only one failure: far too little to validate any model.
    """
    rng = random.Random(seed)
    out = []
    for m in machines:
        for d in range(1, days + 1):
            base = 2.0 + rng.gauss(0, 0.15)
            label = "normal"
            if m == "BRG-B" and d >= 55:
                base += (d - 54) * 0.22
                label = "degrading" if d < 80 else "failure"
            if m == "BRG-C" and 60 <= d <= 75:
                base += (d - 59) * 0.12
                label = "degrading"
            if m == "BRG-B" and d > 80:
                continue
            out.append({"machine_id": m, "day_index": d, "rms_mm_s": round(max(base, 0.3), 3),
                        "peak_g": round(max(base * 0.9 + rng.gauss(0, 0.1), 0.1), 3),
                        "temp_c": round(45 + base * 3 + rng.gauss(0, 0.8), 1), "condition_label": label})
    return out


def load_vibration(conn, dataset, data):
    for r in data:
        insert(conn, "sample_vibration", {"dataset": dataset, **r, "is_simulated": 1})
    conn.commit()
