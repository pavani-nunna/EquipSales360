import os
from pathlib import Path

import streamlit as st

import ui_theme as ui
from ai import provider
from components.common import attempt, header
from config.settings import APP_VERSION, BACKUP_DIR, WORKSPACES, workspace_path
from db import migrations
from services import audit, workspace


def render(ctx):
    header(ctx, "Settings & System Status", "Workspaces, database versions, backups, AI provider configuration and role model.", "gear")
    c = ctx.conn
    ui.kpi_grid([ui.kpi("App version", APP_VERSION, "gear"), ui.kpi("Database version", f"{max(migrations.applied_versions(c))} of {migrations.LATEST_VERSION}", "layers"),
                 ui.kpi("Workspace", WORKSPACES[ctx.ws_key]["label"], "archive")], 3)
    ui.subhead("Roles")
    ui.note("The role selector in the sidebar is a DEMONSTRATION control, not authentication: anyone can pick any role. It enforces who may edit or decide inside the app and records the choice in the audit trail. Put real sign-in in front of the app before multi-user use. The AI assistant has no role that can decide.", "warn")
    ui.subhead("AI provider")
    s = provider.status()
    ui.table(["Setting", "Status"], [["Selected provider (AI_PROVIDER)", s["selected"]], ["OPENAI_API_KEY", "set" if s["openai_key_set"] else "not set"],
                                      ["ANTHROPIC_API_KEY", "set" if s["anthropic_key_set"] else "not set"], ["Live calls possible", "yes" if s["live_ready"] else "no - demo mode"]], strong_cols=())
    st.caption("Keys are read from environment variables only (see .env.example and README). They are never stored or displayed.")
    ui.subhead("Applied migrations")
    ui.table(["Version", "Name", "Applied"], [[r["version"], r["name"], r["applied_at"]] for r in c.execute("SELECT * FROM schema_migrations ORDER BY version")])
    ui.subhead("Backups")
    files = sorted(Path(BACKUP_DIR).glob("*.db"), reverse=True) if Path(BACKUP_DIR).exists() else []
    st.caption(f"{len(files)} backup file(s) in data/backups/. Automatic backups are made before any migration on a database that already has data.")
    if ctx.can("admin"):
        if st.button("Create backup of this workspace now", key="mk_backup"):
            ok, path = attempt(migrations.make_backup, workspace_path(ctx.ws_key), "manual")
            if ok:
                st.success(f"Backup written: {path.name}")
        if ctx.is_demo and st.button("Reset demonstration workspace (rebuild from scratch)", key="reset_demo"):
            ctx.conn.close()
            ok, _ = attempt(workspace.reset_demo, ctx.actor, success="Demonstration workspace rebuilt. Your own workspace was not touched.")
    else:
        st.caption("Backup and reset need the Administrator role.")
    ok, bad = audit.verify_chain(c)
    ui.subhead("Audit integrity")
    (st.success if ok else st.error)("Audit chain intact." if ok else f"Audit chain broken at entry {bad}.")
