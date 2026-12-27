import re
import secrets
import threading
import time as clock
from collections import defaultdict, deque

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Member, MemberStatus, Role

PATHS = {Role.ELDER: "link", Role.CHILD: "kid"}
KINDS = {Role.ELDER: "elder", Role.CHILD: "kid"}
SHAPE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")
MAX_FAILS = 8
FAIL_WINDOW = 600

_fails: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


class SignInError(ValueError):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def clean(raw: str | None) -> str:
    return str(raw or "").strip().lower()


def listing(session: Session, family_id: int) -> list[dict]:
    people = session.scalars(select(Member).where(Member.family_id == family_id, Member.role.in_(list(PATHS))).order_by(Member.id))
    return [{"member_id": m.id, "name": m.form_of_address or m.name, "role": m.role, "login_id": m.login_id} for m in people if m.status != MemberStatus.DECEASED]


def set_id(session: Session, member: Member, raw: str | None) -> str | None:
    if member.role not in PATHS:
        raise SignInError("A sign-in ID is only for a grandparent or a child.")
    login_id = clean(raw) or None
    if login_id and not SHAPE.match(login_id):
        raise SignInError("Use 3 to 32 letters or numbers.")
    if login_id and session.scalar(select(Member.id).where(Member.login_id == login_id, Member.id != member.id)) is not None:
        raise SignInError("That ID is taken. Try another.", 409)
    member.login_id = login_id
    if login_id and not member.link_token:
        member.link_token = secrets.token_urlsafe(16)
    session.flush()
    return login_id


def _too_many(key: str) -> bool:
    with _lock:
        tries = _fails[key]
        while tries and clock.monotonic() - tries[0] > FAIL_WINDOW:
            tries.popleft()
        return len(tries) >= MAX_FAILS


def _failed(key: str) -> None:
    with _lock:
        _fails[key].append(clock.monotonic())


def sign_in(session: Session, raw: str, key: str) -> dict:
    if _too_many(key):
        raise SignInError("Too many tries. Wait a few minutes and try again.", 429)
    login_id = clean(raw)
    member = session.scalar(select(Member).where(Member.login_id == login_id)) if login_id else None
    if member is None or member.role not in PATHS or member.status == MemberStatus.DECEASED:
        _failed(key)
        raise SignInError("That ID didn't work. Ask your family to check it.", 404)
    if not member.link_token:
        member.link_token = secrets.token_urlsafe(16)
        session.flush()
    return {"kind": KINDS[member.role], "path": f"/{PATHS[member.role]}/{member.link_token}", "name": member.form_of_address or member.name}


def kid_for_token(session: Session, token: str) -> Member | None:
    kid = session.scalar(select(Member).where(Member.link_token == token, Member.role == Role.CHILD))
    return kid if kid is not None and kid.status != MemberStatus.DECEASED else None
