from datetime import date, datetime

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from app.models import Family, Member, Role
from app.timeutil import ist_iso


def get_session(request: Request):
    with request.app.state.factory() as session:
        yield session


def get_now(request: Request) -> datetime:
    return request.app.state.clock.now()


def family_or_404(session: Session, family_id: int) -> Family:
    family = session.get(Family, family_id)
    if family is None:
        raise HTTPException(404, "family not found")
    return family


def member_in_family(session: Session, family_id: int, member_id: int) -> Member:
    member = session.get(Member, member_id)
    if member is None or member.family_id != family_id:
        raise HTTPException(404, "member not found")
    return member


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
        "link_token": m.link_token if m.role == Role.ELDER else None,
    }


def adult_member(session: Session, family_id: int, member_id: int) -> Member:
    member = member_in_family(session, family_id, member_id)
    if member.role == Role.CHILD:
        raise HTTPException(422, "children have no care records")
    return member
