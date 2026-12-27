import re
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import AccountRole
from app.services import users

READS = {"GET", "HEAD", "OPTIONS"}
LEAVE_PATH = re.compile(r"^/v1/families/\d+/users/\d+$")
MEMBER_PATH = re.compile(r"^/v1/families/\d+/members/\d+$")
OPEN_PATHS = ("/v1/link/", "/v1/auth/families/")


@dataclass(frozen=True)
class Caller:
    token: str
    method: str
    path: str
    now: datetime
    cleared: int | None = None


CALLER: ContextVar[Caller | None] = ContextVar("caller", default=None)
HIDE_LINKS: ContextVar[bool] = ContextVar("hide_links", default=False)


def verdict(session: Session, family_id: int, raw: str, method: str, path: str, now: datetime) -> tuple[int, str] | None:
    if not users.is_claimed(session, family_id):
        return None
    resolved = users.resolve_session(session, raw, now) if raw else None
    if resolved is None:
        return 401, "authentication required"
    membership = users.membership_for(session, family_id, resolved[0].id)
    if membership is None:
        return 403, "not a member of this family"
    if membership.role == AccountRole.VIEWER and method not in READS and not (method == "DELETE" and LEAVE_PATH.match(path)):
        return 403, "viewers can only look"
    if method == "DELETE" and MEMBER_PATH.match(path) and membership.role not in users.ADMIN_ROLES:
        return 403, "only a family owner or admin can remove someone"
    return None


def check(session: Session, family_id: int) -> tuple[int, str] | None:
    HIDE_LINKS.set(False)
    caller = CALLER.get()
    if caller is None or caller.path.startswith(OPEN_PATHS):
        return None
    if caller.cleared == family_id:
        HIDE_LINKS.set(is_viewer(session, family_id))
        return None
    denied = verdict(session, family_id, caller.token, caller.method, caller.path, caller.now)
    if denied is None:
        HIDE_LINKS.set(is_viewer(session, family_id))
    return denied


def is_viewer(session: Session, family_id: int) -> bool:
    caller = CALLER.get()
    if caller is None or not users.is_claimed(session, family_id):
        return False
    resolved = users.resolve_session(session, caller.token, caller.now) if caller.token else None
    membership = users.membership_for(session, family_id, resolved[0].id) if resolved else None
    return membership is None or membership.role == AccountRole.VIEWER
