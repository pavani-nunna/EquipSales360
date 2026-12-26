"""Shared UI helpers for the pages (presentation only; no business rules here)."""
from dataclasses import dataclass

import streamlit as st

import ui_theme as ui
from config.logging_setup import get_logger
from services import discovery
from services.permissions import Actor, PermissionDenied, can

log = get_logger("ui")


@dataclass
class Ctx:
    conn: object
    actor: Actor
    ws_key: str
    is_demo: bool

    def can(self, permission):
        return can(self.actor, permission)


# Errors that mean "the user's input / state is not acceptable": shown as a message, not a crash.
def _expected_errors():
    from services.projects import GateError
    return (ValueError, PermissionDenied, GateError)


def attempt(fn, *args, success=None, **kwargs):
    """Run a service call. Expected rule violations are shown to the user; anything else is logged and shown too.

    Returns (ok, result). Nothing is swallowed silently.
    """
    try:
        result = fn(*args, **kwargs)
    except _expected_errors() as e:
        st.error(str(e))
        return False, None
    except Exception as e:  # unexpected: log with traceback, tell the user, do not pretend success
        log.exception("unexpected error in %s", getattr(fn, "__name__", fn))
        st.error(f"Unexpected error: {e}. It has been written to the application log.")
        return False, None
    if success:
        st.success(success)
    return True, result


def edit_guard(ctx):
    """Show a notice and return False if the current role cannot edit."""
    if not ctx.can("edit"):
        ui.note(f"Your current role ({ctx.actor.role}) is read-only. Switch the role in the sidebar to make changes.", "warn")
        return False
    return True


def problem_picker(ctx, label="Business problem", key="problem_pick"):
    """Select a problem; remembered across pages. Returns problem dict or None."""
    probs = discovery.list_problems(ctx.conn)
    if not probs:
        ui.empty_state("No business problems yet", "Create one in Business Discovery first.")
        return None
    ids = [p["id"] for p in probs]
    cur = st.session_state.get("current_problem")
    idx = ids.index(cur) if cur in ids else 0
    choice = st.selectbox(label, ids, index=idx, key=key, format_func=lambda i: next(f"#{p['id']} {p['title']} - {p['org_name']}" for p in probs if p["id"] == i))
    st.session_state["current_problem"] = choice
    return next(p for p in probs if p["id"] == choice)


def header(ctx, title, subtitle, icon):
    ui.page_header(title, subtitle, icon)
    if ctx.is_demo:
        ui.demo_banner()


def df_table(headers, rows, **kw):
    ui.table(headers, rows, **kw)


def fmt_money(v):
    return "n/a" if v is None else f"INR {v:,.0f}"
