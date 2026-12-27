from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session
from app.api.users import require_auth
from app.models import UserAccount, UserSession
from app.services import push

router = APIRouter()


class Keys(BaseModel):
    p256dh: str = Field(min_length=20, max_length=200)
    auth: str = Field(min_length=8, max_length=64)


class SubscriptionIn(BaseModel):
    endpoint: str = Field(max_length=800)
    keys: Keys


class EndpointIn(BaseModel):
    endpoint: str = Field(max_length=800)


@router.get("/v1/push/key")
def push_key():
    return {"key": push.public_key() if push.enabled() else None}


@router.post("/v1/push/subscribe", status_code=201)
def subscribe(
    body: SubscriptionIn,
    auth: tuple[UserAccount, UserSession] = Depends(require_auth),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    if not push.enabled():
        raise HTTPException(409, "Phone alerts are not set up on this server.")
    if not push.allowed_endpoint(body.endpoint):
        raise HTTPException(422, "That browser's alert service is not supported.")
    push.subscribe(session, auth[0].id, body.endpoint, body.keys.p256dh, body.keys.auth, now)
    session.commit()
    return {"ok": True}


@router.post("/v1/push/unsubscribe", status_code=204)
def unsubscribe(body: EndpointIn, auth: tuple[UserAccount, UserSession] = Depends(require_auth), session: Session = Depends(get_session)):
    push.unsubscribe(session, auth[0].id, body.endpoint)
    session.commit()
