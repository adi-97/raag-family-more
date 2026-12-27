import hashlib
import secrets
import threading
import time as clock
from collections import defaultdict, deque
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Member, MemberStatus, PairingCode, Role

CODE_TTL = timedelta(minutes=15)
DIGITS = 6
MAX_FAILS = 8
FAIL_WINDOW = 600
PATHS = {Role.ELDER: "link", Role.CHILD: "kid"}
KINDS = {Role.ELDER: "elder", Role.CHILD: "kid"}

_fails: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


class PairingError(ValueError):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def _clean(code: str) -> str:
    return "".join(ch for ch in str(code or "") if ch.isdigit())


def create(session: Session, member: Member, now: datetime) -> dict:
    if member.role not in PATHS:
        raise PairingError("A phone code is only for a grandparent or a child.")
    if member.status == MemberStatus.DECEASED:
        raise PairingError("This person can't be set up.")
    session.execute(delete(PairingCode).where(PairingCode.member_id == member.id, PairingCode.used_at.is_(None)))
    session.execute(delete(PairingCode).where(PairingCode.expires_at < now))
    while True:
        code = f"{secrets.randbelow(10 ** DIGITS):0{DIGITS}d}"
        if session.scalar(select(PairingCode.id).where(PairingCode.code_hash == _hash(code))) is None:
            break
    row = PairingCode(family_id=member.family_id, member_id=member.id, code_hash=_hash(code), expires_at=now + CODE_TTL, created_at=now)
    session.add(row)
    session.flush()
    return {"code": code, "expires_at": row.expires_at, "minutes": int(CODE_TTL.total_seconds() // 60), "kind": KINDS[member.role]}


def _too_many(key: str) -> bool:
    with _lock:
        tries = _fails[key]
        while tries and clock.monotonic() - tries[0] > FAIL_WINDOW:
            tries.popleft()
        return len(tries) >= MAX_FAILS


def _failed(key: str) -> None:
    with _lock:
        _fails[key].append(clock.monotonic())


def redeem(session: Session, code: str, now: datetime, key: str, want: str | None = None) -> dict:
    if _too_many(key):
        raise PairingError("Too many tries. Wait a few minutes and try again.", 429)
    digits = _clean(code)
    row = session.scalar(select(PairingCode).where(PairingCode.code_hash == _hash(digits))) if len(digits) == DIGITS else None
    member = session.get(Member, row.member_id) if row else None
    if row is None or row.used_at is not None or row.expires_at < now or member is None or member.role not in PATHS or (want and KINDS[member.role] != want):
        _failed(key)
        raise PairingError("That number didn't work. Ask your family for a new one.", 404)
    row.used_at = now
    if not member.link_token:
        member.link_token = secrets.token_urlsafe(16)
    session.flush()
    return {"kind": KINDS[member.role], "path": f"/{PATHS[member.role]}/{member.link_token}", "name": member.form_of_address or member.name}


def kid_for_token(session: Session, token: str) -> Member | None:
    kid = session.scalar(select(Member).where(Member.link_token == token, Member.role == Role.CHILD))
    return kid if kid is not None and kid.status != MemberStatus.DECEASED else None
