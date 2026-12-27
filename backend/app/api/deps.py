from collections.abc import Callable
from contextlib import contextmanager
from datetime import date, datetime

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from app.api import access
from app.models import Family, Member, Role


def get_session(request: Request):
    with request.app.state.factory() as session:
        yield session


def get_now(request: Request) -> datetime:
    return request.app.state.clock.now()


def family_or_404(session: Session, family_id: int) -> Family:
    family = session.get(Family, family_id)
    if family is None:
        raise HTTPException(404, "family not found")
    if denied := access.check(session, family_id):
        raise HTTPException(*denied)
    return family


def member_in_family(session: Session, family_id: int, member_id: int) -> Member:
    member = session.get(Member, member_id)
    if member is None or member.family_id != family_id:
        raise HTTPException(404, "member not found")
    return member


def owned_or_404(
    session: Session,
    model,
    row_id: int | None,
    family_id: int,
    detail: str,
    *,
    family_of: Callable | None = None,
    usable: Callable | None = None,
):
    row = session.get(model, row_id) if row_id is not None else None
    if row is None:
        raise HTTPException(404, detail)
    owner = family_of(row) if family_of else row.family_id
    if owner != family_id or (usable is not None and not usable(row)):
        raise HTTPException(404, detail)
    return row


@contextmanager
def refused(session: Session, *errors: type[Exception], status: int | None = None):
    try:
        yield
    except errors as error:
        session.rollback()
        raise HTTPException(status or error.status, str(error)) from error


def photo_url(m: Member) -> str | None:
    if m.photo_at is None:
        return None
    return f"/v1/families/{m.family_id}/members/{m.id}/photo?v={int(m.photo_at.timestamp())}"


def member_out(m: Member, today: date) -> dict:
    return {
        "id": m.id,
        "role": m.role,
        "name": m.name,
        "language": m.language,
        "time_zone": m.time_zone or "Asia/Kolkata",
        "phone": m.phone,
        "device_type": m.device_type,
        "age_band": m.age_band(today),
        "birth_date": m.birth_date,
        "status": m.status,
        "paused_until": m.paused_until,
        "consent_status": m.consent_status,
        "mood_consent": m.mood_consent,
        "call_window": [m.call_window_start, m.call_window_end],
        "form_of_address": m.form_of_address,
        "relation": m.relation,
        "address": m.address,
        "photo_url": photo_url(m),
        "link_token": m.link_token if m.role == Role.ELDER and not access.HIDE_LINKS.get() else None,
    }


def adult_member(session: Session, family_id: int, member_id: int) -> Member:
    member = member_in_family(session, family_id, member_id)
    if member.role == Role.CHILD:
        raise HTTPException(422, "children have no care records")
    return member
