"""Application configuration (paths, workspaces, constants).

No secrets live here. API keys are read from environment variables only
(see ai/provider.py and .env.example).
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BACKUP_DIR = DATA_DIR / "backups"

# The user's original database stays at the project root because the legacy
# modules (database.py, after_sales_db.py ...) open it from there.
MAIN_DB = ROOT / "equipsales360.db"
DEMO_DB = DATA_DIR / "abc_demo.db"

WORKSPACES = {
    "main": {"label": "My workspace", "path": MAIN_DB, "is_demo": False},
    "demo": {"label": "ABC Manufacturing - demonstration", "path": DEMO_DB, "is_demo": True},
}

APP_NAME = "EquipSales360 AI"
APP_TAGLINE = "Enterprise AI Adoption & Solutions Intelligence Platform"
APP_VERSION = "2.0.0"

LOG_FILE = DATA_DIR / "app.log"


def workspace_path(key):
    return Path(os.environ.get("EQUIPSALES_DB_OVERRIDE_" + key.upper(), WORKSPACES[key]["path"]))
