"""Glue that lets the original industrial-equipment modules run inside app.py.

* The legacy modules (database.py, sales_targets.py, after_sales_db.py, field_activities_*.py) are hard-wired to the
  project's own ``equipsales360.db``, i.e. the MAIN workspace. So the suite works only in "My workspace"; in the
  demonstration workspace it explains why instead of showing or changing your real records under a demo banner.
* The ported pages never call ``st.set_page_config`` (app.py already does).
* Viewer role: every save button in the suite is disabled (thread-safe; other sessions are not affected).
* Equipment-suite writes use the original functions and are NOT written to the AI platform's audit trail
  (they never were); this is stated in the README.
"""
import threading
from contextlib import contextmanager

import streamlit as st

import ui_theme as ui

_state = threading.local()
_PATCHED = "_eq_readonly_patched"
_initialised = False

SUITE = "Industrial Equipment Suite"


def render_module_header(title, subtitle, module_number=None, icon=None):
    """Same signature as ui_theme.render_module_header; styled for the integrated app (no 'n / 11' badge)."""
    key = ui._MODULE_ICONS.get(title)
    if key is None:
        for name, ico in ui._MODULE_ICONS.items():
            if title.startswith(name.split(" ")[0]):
                key = ico
                break
    ui.page_header(title, subtitle, icon=key or "layers", eyebrow=SUITE)


def _install_readonly_wrappers():
    """Wrap st.button / st.form_submit_button once; they disable themselves only for threads inside readonly()."""
    if getattr(st, _PATCHED, False):
        return
    for name in ("button", "form_submit_button"):
        orig = getattr(st, name)

        def make(orig):
            def wrapper(*args, **kwargs):
                if getattr(_state, "readonly", False):
                    kwargs["disabled"] = True
                return orig(*args, **kwargs)
            wrapper.__wrapped__ = orig
            return wrapper
        setattr(st, name, make(orig))
    setattr(st, _PATCHED, True)


@contextmanager
def readonly(enabled):
    _install_readonly_wrappers()
    _state.readonly = bool(enabled)
    try:
        yield
    finally:
        _state.readonly = False


def _initialise_legacy_tables():
    """Idempotent: same CREATE TABLE IF NOT EXISTS / column checks the standalone app runs at start-up."""
    global _initialised
    from after_sales_db import initialize_after_sales_table
    from database import initialize_database
    from field_activities_db import initialize_field_activities_table
    initialize_database()
    initialize_after_sales_table()
    initialize_field_activities_table()
    _initialised = True


def run(ctx, body):
    if ctx.is_demo:
        ui.page_header("Industrial Equipment Suite", "Your equipment sales records live in your own workspace.", "gear", eyebrow=SUITE)
        ui.demo_banner()
        ui.empty_state("Not available in the demonstration workspace",
                       "These modules read and write your own EquipSales360 database. Switch the Workspace (sidebar) to 'My workspace' to use them.")
        return
    _initialise_legacy_tables()
    if not ctx.can("edit"):
        ui.note(f"Your current role ({ctx.actor.role}) is read-only: save buttons are disabled. Switch to Analyst, Approver or Administrator to enter data.", "warn")
    with readonly(not ctx.can("edit")):
        body()
