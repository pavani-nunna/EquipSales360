"""Append-only, hash-chained audit trail.

Every row stores the hash of the previous row, so editing history is detectable
with :func:`verify_chain`. SQLite triggers (migration 2) also block UPDATE and
DELETE on audit_log.
"""
import hashlib
import json
from datetime import datetime

GENESIS = "0" * 64


def _hash(prev, ts, actor, role, action, etype, eid, pid, details):
    payload = json.dumps([prev, ts, actor, role, action, etype, eid, pid, details], sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def log(conn, actor, action, entity_type=None, entity_id=None, details=None, problem_id=None, ts=None):
    """Append one audit entry. Does not commit (caller's transaction decides)."""
    ts = ts or datetime.now().isoformat(timespec="seconds")
    details_json = json.dumps(details or {}, sort_keys=True, default=str)
    row = conn.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
    prev = row[0] if row else GENESIS
    h = _hash(prev, ts, actor.name, actor.role, action, entity_type, entity_id, problem_id, details_json)
    cur = conn.execute(
        "INSERT INTO audit_log (ts, actor, actor_role, action, entity_type, entity_id, problem_id, details_json, prev_hash, hash)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (ts, actor.name, actor.role, action, entity_type, entity_id, problem_id, details_json, prev, h),
    )
    return cur.lastrowid


def verify_chain(conn):
    """Return (ok, first_bad_id). Recomputes every hash in order."""
    prev = GENESIS
    for r in conn.execute("SELECT * FROM audit_log ORDER BY id"):
        expected = _hash(prev, r["ts"], r["actor"], r["actor_role"], r["action"], r["entity_type"],
                         r["entity_id"], r["problem_id"], r["details_json"])
        if r["prev_hash"] != prev or r["hash"] != expected:
            return False, r["id"]
        prev = r["hash"]
    return True, None


def entries(conn, limit=200, problem_id=None):
    sql = "SELECT * FROM audit_log"
    params = []
    if problem_id is not None:
        sql += " WHERE problem_id = ?"
        params.append(problem_id)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params)]
