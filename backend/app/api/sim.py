from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session
from app.calls.registry import CallResult, ToolCall
from app.calls.service import address_of, record_call_result
from app.models import Call, CallStatus, Member

router = APIRouter(prefix="/v1/sim", tags=["simulator"])


class ToolIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    args: dict = {}
    event_id: int | None = None


class AnswerIn(BaseModel):
    replies: dict[int, str] = {}
    tools: list[ToolIn] = []
    transcript: str | None = None


def _sim_call(session: Session, request: Request, call_id: int) -> Call:
    call = session.get(Call, call_id)
    if call is None or call.provider != request.app.state.provider.name:
        raise HTTPException(404, "call not found")
    return call


@router.get("/calls")
def live_calls(family_id: int, request: Request, session: Session = Depends(get_session)):
    rows = session.scalars(
        select(Call)
        .where(Call.family_id == family_id, Call.status == CallStatus.IN_PROGRESS, Call.provider == request.app.state.provider.name)
        .order_by(Call.scheduled_for)
    ).all()
    return [
        {
            "id": c.id,
            "purpose": c.purpose,
            "member_id": c.member_id,
            "member": address_of(session.get(Member, c.member_id)),
            "to_phone": c.to_phone,
            "attempt": c.attempt,
            "script": c.script,
        }
        for c in rows
    ]


@router.post("/calls/{call_id}/answer")
def answer(call_id: int, body: AnswerIn, request: Request, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    _sim_call(session, request, call_id)
    result = CallResult(
        outcome="answered",
        replies=body.replies,
        tools=[ToolCall(t.name, t.args, t.event_id) for t in body.tools],
        transcript=body.transcript,
    )
    return {"status": record_call_result(session, call_id, result, now).status}


@router.post("/calls/{call_id}/no_answer")
def no_answer(call_id: int, request: Request, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    _sim_call(session, request, call_id)
    return {"status": record_call_result(session, call_id, CallResult(outcome="no_answer"), now).status}
