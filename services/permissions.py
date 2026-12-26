"""Role permissions.

IMPORTANT: this is a *demonstration role selector*, not real authentication.
Anyone using the app can pick any role. It documents and enforces who is
allowed to do what inside the application logic and records the chosen name in
the audit trail. Real deployments must put proper sign-in in front of it.

The AI assistant is never a decision-maker: the "AI" principal can never be
granted the ``decide`` or ``admin`` permission.
"""
from dataclasses import dataclass

ROLES = ("Viewer", "Analyst", "Approver", "Administrator")
AI_ROLE = "AI Assistant"

PERMISSIONS = {
    "view": {"Viewer", "Analyst", "Approver", "Administrator", AI_ROLE},
    "edit": {"Analyst", "Approver", "Administrator"},
    "decide": {"Approver", "Administrator"},
    "admin": {"Administrator"},
}


class PermissionDenied(Exception):
    pass


@dataclass(frozen=True)
class Actor:
    name: str
    role: str

    @property
    def is_ai(self):
        return self.role == AI_ROLE


def can(actor, permission):
    if actor is None or permission not in PERMISSIONS:
        return False
    if actor.is_ai and permission in ("decide", "admin", "edit"):
        return False
    return actor.role in PERMISSIONS[permission]


def require(actor, permission):
    if not can(actor, permission):
        who = "no user" if actor is None else f"{actor.name} ({actor.role})"
        raise PermissionDenied(f"{who} does not have '{permission}' permission.")


SYSTEM_ACTOR = Actor("System (migration/seed)", "Administrator")
