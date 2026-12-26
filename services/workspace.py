"""Workspace management: open/migrate/seed the main and demo databases."""
from pathlib import Path

from config.settings import WORKSPACES, workspace_path
from db.connection import connect
from db.migrations import migrate


def ensure_workspace(key):
    """Migrate (with automatic backup) and, for the demo workspace, seed. Returns the db path."""
    path = Path(workspace_path(key))
    migrate(path)
    if WORKSPACES[key]["is_demo"]:
        from services.demo_seed import seed_demo
        conn = connect(path)
        try:
            seed_demo(conn)
        finally:
            conn.close()
    return path


def reset_demo(admin_actor):
    """Delete and rebuild ONLY the demo database (never the main one)."""
    from services.permissions import require
    require(admin_actor, "admin")
    path = Path(workspace_path("demo"))
    if path == Path(workspace_path("main")):
        raise RuntimeError("Refusing to reset: demo path equals main path.")
    for suffix in ("", "-wal", "-shm", "-journal"):
        p = Path(str(path) + suffix)
        if p.exists():
            p.unlink()
    return ensure_workspace("demo")
