import hmac
import os
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session
from app.services import demo, public_demo
from app.timeutil import IST, ist_iso
from app.worker import run_once

router = APIRouter(tags=["system"])
demo_router = APIRouter(tags=["demo"])


class ClockIn(BaseModel):
    at: datetime


@router.get("/health")
def health():
    return {"ok": True}


def _clock_out(request: Request) -> dict:
    clock = request.app.state.clock
    now = clock.now()
    return {"now": now, "now_ist": ist_iso(now), "offset_seconds": clock.offset.total_seconds(), "locked": public_demo.enabled()}


def _unlocked() -> None:
    if public_demo.enabled():
        raise HTTPException(403, "the clock is fixed in the public demo")


@demo_router.get("/v1/clock")
def get_clock(request: Request):
    return _clock_out(request)


@demo_router.post("/v1/clock")
def set_clock(body: ClockIn, request: Request):
    _unlocked()
    request.app.state.clock.set(body.at if body.at.tzinfo else body.at.replace(tzinfo=IST))
    return _clock_out(request)


@demo_router.post("/v1/clock/reset")
def reset_clock(request: Request):
    _unlocked()
    request.app.state.clock.reset()
    return _clock_out(request)


@router.api_route("/v1/cron/tick", methods=["GET", "POST"], include_in_schema=False)
def cron_tick(request: Request):
    secret = os.environ.get("CRON_SECRET", "")
    given = request.headers.get("authorization", "")
    if len(secret) < 16 or not hmac.compare_digest(given.encode(), f"Bearer {secret}".encode()):
        raise HTTPException(404, "Not Found")
    state = request.app.state
    return run_once(state.factory, state.clock, state.provider, "cron")


@demo_router.post("/v1/tick")
def tick(request: Request):
    state = request.app.state
    return run_once(state.factory, state.clock, state.provider, "api")


@demo_router.post("/v1/demo/seed", status_code=201)
def seed(request: Request, response: Response, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family = demo.seed(session, now)
    elder = family.members["amma"]
    if public_demo.enabled():
        raw = public_demo.adopt(session, family.family.id, now)
        session.commit()
        response.set_cookie(public_demo.COOKIE, raw, max_age=int(public_demo.LIFETIME.total_seconds()), httponly=True, samesite="lax", secure=request.url.scheme == "https")
    return {"id": family.family.id, "elder_link": f"/link/{elder.link_token}"}
