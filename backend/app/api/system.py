from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session
from app.timeutil import ist_iso
from app.services import demo
from app.timeutil import IST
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
    return {"now": now, "now_ist": ist_iso(now), "offset_seconds": clock.offset.total_seconds()}


@demo_router.get("/v1/clock")
def get_clock(request: Request):
    return _clock_out(request)


@demo_router.post("/v1/clock")
def set_clock(body: ClockIn, request: Request):
    request.app.state.clock.set(body.at if body.at.tzinfo else body.at.replace(tzinfo=IST))
    return _clock_out(request)


@demo_router.post("/v1/clock/reset")
def reset_clock(request: Request):
    request.app.state.clock.reset()
    return _clock_out(request)


@demo_router.post("/v1/tick")
def tick(request: Request):
    state = request.app.state
    return run_once(state.factory, state.clock, state.provider, "api")


@demo_router.post("/v1/demo/seed", status_code=201)
def seed(session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family = demo.seed(session, now)
    elder = family.members["amma"]
    return {"id": family.family.id, "elder_link": f"/link/{elder.link_token}"}
