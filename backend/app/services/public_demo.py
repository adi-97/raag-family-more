import os
import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import FamilyMembership, UserAccount, UserSession
from app.scheduler import register_periodic
from app.services import users
from app.timeutil import utcnow

GUEST_DOMAIN = "guest.raag.invalid"
COOKIE = "raag_guest"
LIFETIME = timedelta(hours=24)
SESSION_LIFETIME = timedelta(days=30)


def enabled() -> bool:
    return os.environ.get("PUBLIC_DEMO", "0") == "1"


def adopt(session: Session, family_id: int, now: datetime) -> str:
    user = UserAccount(
        email=f"{secrets.token_hex(10)}@{GUEST_DOMAIN}",
        name="Guest",
        language="ta-IN",
        password_hash=users.hash_password(secrets.token_urlsafe(24)),
        created_at=utcnow(),
        last_login_at=now,
    )
    session.add(user)
    session.flush()
    users.claim(session, family_id, user, now)
    raw, row = users.issue_session(session, user, now, "Demo visitor")
    row.expires_at = now + SESSION_LIFETIME
    return raw


def expire(session: Session, now: datetime | None = None) -> int:
    cutoff = utcnow() - LIFETIME
    guests = session.scalars(select(UserAccount).where(UserAccount.email.like(f"%@{GUEST_DOMAIN}"), UserAccount.created_at < cutoff)).all()
    for guest in guests:
        owned = session.scalars(select(FamilyMembership.family_id).where(FamilyMembership.user_id == guest.id)).all()
        for family_id in owned:
            users.purge_family(session, family_id)
        session.execute(delete(UserSession).where(UserSession.user_id == guest.id))
        session.delete(guest)
    session.flush()
    return len(guests)


def _tick(session: Session, now: datetime) -> None:
    if enabled():
        expire(session, now)


def register() -> None:
    register_periodic(_tick)
