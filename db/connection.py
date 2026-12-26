"""Shared SQLite connection layer for the AI platform."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def connect(path):
    """Open a connection with foreign keys on and dict-like rows."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction(conn):
    """Commit on success, roll back on any error (error is re-raised, never hidden)."""
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def one(conn, sql, params=()):
    r = conn.execute(sql, params).fetchone()
    return dict(r) if r else None


def scalar(conn, sql, params=(), default=0):
    r = conn.execute(sql, params).fetchone()
    return default if r is None or r[0] is None else r[0]


def insert(conn, table, values):
    """Insert a dict into a table (table/column names come from code, values are bound)."""
    cols = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    cur = conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", tuple(values.values()))
    return cur.lastrowid


def update(conn, table, row_id, values):
    sets = ", ".join(f"{c} = ?" for c in values)
    conn.execute(f"UPDATE {table} SET {sets} WHERE id = ?", (*values.values(), row_id))
