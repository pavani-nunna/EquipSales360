"""EquipSales360 AI - Enterprise AI Adoption & Solutions Intelligence Platform.

Start with:   python -m streamlit run app.py
The previous 12-module industrial app is kept as legacy_app.py and its data is
still viewable under 'Legacy Data'.
"""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

import ui_theme as ui
from components.common import Ctx
from config.logging_setup import get_logger
from config.settings import APP_NAME, APP_TAGLINE, WORKSPACES
from db.connection import connect
from services import permissions as perm
from services.workspace import ensure_workspace

log = get_logger("app")

# (label, icon, module in pages/)
NAV = [
    ("Dashboard", "dashboard", "dashboard"),
    ("Business Discovery", "search", "discovery"),
    ("Territory Intelligence", "map", "territory_intel"),
    ("Opportunity Assessment", "target", "assessment"),
    ("AI Readiness", "gauge", "readiness"),
    ("Solution Marketplace", "store", "marketplace"),
    ("Solution Matching", "sparkles", "matching"),
    ("Solution Evaluation", "scale", "evaluation"),
    ("Business Case & ROI", "calculator", "business_case"),
    ("Project Management", "briefcase", "projects"),
    ("Adoption Planner", "route", "planner"),
    ("Adoption & Success", "heart", "adoption"),
    ("Stakeholder Engagement", "users", "stakeholders"),
    ("Performance Monitor", "activity", "monitor"),
    ("Human Decision Centre", "shield", "governance"),
    ("AI Assistant", "bot", "assistant"),
    ("Reports", "chart", "reports"),
    ("Legacy Data", "archive", "legacy"),
    ("Settings", "gear", "settings"),
]

st.set_page_config(page_title=APP_NAME, page_icon="🛠", layout="wide", initial_sidebar_state="expanded")
ui.apply_dashboard_theme(nav_icons=[n[1] for n in NAV])

st.sidebar.markdown(
    f'<div class="eq-brand"><div class="eq-brand-mark">{ui.icon_svg("sparkles", 24, 2.2)}</div><div>'
    f'<div class="eq-brand-name">Equip<b>Sales</b>360 AI</div><div class="eq-brand-tag">{APP_TAGLINE}</div></div></div>',
    unsafe_allow_html=True,
)

ws_key = st.sidebar.selectbox("Workspace", list(WORKSPACES), format_func=lambda k: WORKSPACES[k]["label"], key="workspace")
role_names = {"Viewer": "Viewer (read-only)", "Analyst": "Analyst", "Approver": "Approver", "Administrator": "Administrator"}
role = st.sidebar.selectbox("Acting as (demonstration role)", perm.ROLES, index=1, format_func=lambda r: role_names[r], key="role",
                            help="This is a role selector for demonstration, not real sign-in. See Settings.")
page = st.sidebar.radio("Navigate", [n[0] for n in NAV], key="nav_page")
st.sidebar.markdown('<div class="eq-side-foot">Advisory platform: people make and own every decision.<br>Sample data is always labelled.</div>',
                    unsafe_allow_html=True)

try:
    db_path = ensure_workspace(ws_key)
except Exception as e:  # never hide a migration failure
    log.exception("workspace preparation failed")
    st.error(f"The workspace could not be prepared: {e}. Your data has not been changed beyond the automatic backup in data/backups/.")
    st.stop()

conn = connect(db_path)
actor = perm.Actor(f"{role} (demonstration role)", role)
ctx = Ctx(conn=conn, actor=actor, ws_key=ws_key, is_demo=WORKSPACES[ws_key]["is_demo"])

module = next(n[2] for n in NAV if n[0] == page)
try:
    importlib.import_module(f"pages.{module}").render(ctx)
except Exception as e:
    log.exception("page %s failed", module)
    st.error(f"This page hit an unexpected error: {e}")
    st.exception(e)
finally:
    conn.close()
