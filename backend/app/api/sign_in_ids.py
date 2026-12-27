from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_session, member_in_family
from app.models import Member, Role
from app.services import prefs, sign_in_ids

router = APIRouter(tags=["sign-in"])


class IdIn(BaseModel):
    login_id: str | None = Field(default=None, max_length=64)


class SignInIn(BaseModel):
    login_id: str = Field(min_length=1, max_length=64)


def _guard(fn):
    try:
        return fn()
    except sign_in_ids.SignInError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.get("/v1/families/{family_id}/sign-in-ids")
def family_ids(family_id: int, session: Session = Depends(get_session)):
    return sign_in_ids.listing(session, family_id)


@router.put("/v1/families/{family_id}/members/{member_id}/sign-in-id")
def save_id(family_id: int, member_id: int, body: IdIn, session: Session = Depends(get_session)):
    member = member_in_family(session, family_id, member_id)
    login_id = _guard(lambda: sign_in_ids.set_id(session, member, body.login_id))
    session.commit()
    return {"member_id": member.id, "login_id": login_id}


@router.post("/v1/sign-in/id")
def sign_in(body: SignInIn, request: Request, session: Session = Depends(get_session)):
    key = request.client.host if request.client else "unknown"
    out = _guard(lambda: sign_in_ids.sign_in(session, body.login_id, key))
    session.commit()
    return out


@router.get("/v1/kid/{token}")
def kid_view(token: str, session: Session = Depends(get_session)):
    kid = sign_in_ids.kid_for_token(session, token)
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
