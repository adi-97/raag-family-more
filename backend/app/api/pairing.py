from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session, member_in_family
from app.models import Member, Role
from app.services import pairing, prefs
from app.timeutil import ist_iso

router = APIRouter(tags=["pairing"])


class RedeemIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    kind: str | None = Field(default=None, pattern="^(elder|kid)$")


def _guard(fn):
    try:
        return fn()
    except pairing.PairingError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.post("/v1/families/{family_id}/members/{member_id}/pairing-code")
def new_code(family_id: int, member_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    member = member_in_family(session, family_id, member_id)
    out = _guard(lambda: pairing.create(session, member, now))
    session.commit()
    return {**out, "expires_at": ist_iso(out["expires_at"])}


@router.post("/v1/pair")
def redeem(body: RedeemIn, request: Request, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    key = request.client.host if request.client else "unknown"
    out = _guard(lambda: pairing.redeem(session, body.code, now, key, body.kind))
    session.commit()
    return out


@router.get("/v1/kid/{token}")
def kid_view(token: str, session: Session = Depends(get_session)):
    kid = pairing.kid_for_token(session, token)
    if kid is None:
        raise HTTPException(404, "link not found")
    settings = prefs.merged(session, kid.family_id)
    elder = session.scalar(select(Member).where(Member.family_id == kid.family_id, Member.role == Role.ELDER))
    return {
        "family_id": kid.family_id,
        "language": kid.language,
        "child": {"id": kid.id, "name": kid.name, "role": kid.role, "language": kid.language, "form_of_address": kid.form_of_address},
        "elder": {"id": elder.id, "name": elder.name, "role": elder.role, "form_of_address": elder.form_of_address} if elder else None,
        "settings": {"themes": settings["themes"], "assistant_name": settings["assistant_name"]},
    }
