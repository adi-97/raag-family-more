import json
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_now, get_session
from app.calls.registry import CallResult, ToolCall
from app.calls.service import address_of, record_call_result
from app.languages import Language
from app.model_log import work_slip
from app.models import Call, CallStatus, Member, Role
from app.services import intake
from app.services.hearing import MAX_AUDIO_BYTES, MAX_SECONDS, MAX_SPEAK_CHARS, get_transcriber, is_wav, seconds_of, spoken
from app.services.translation import translate

router = APIRouter(prefix="/v1/sim", tags=["simulator"])


class ToolIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    args: dict = {}
    event_id: int | None = None


class AnswerIn(BaseModel):
    replies: dict[int, str] = {}
    tools: list[ToolIn] = []
    transcript: str | None = None


class LineIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_SPEAK_CHARS)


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


def _open_call(session: Session, request: Request, call_id: int) -> tuple[Call, Member, str]:
    call = _sim_call(session, request, call_id)
    if call.status != CallStatus.IN_PROGRESS:
        raise HTTPException(409, "call is not live")
    member = session.get(Member, call.member_id)
    return call, member, (call.script or {}).get("language") or member.language


@router.post("/calls/{call_id}/speak")
async def speak_line(call_id: int, body: LineIn, request: Request, session: Session = Depends(get_session)):
    _, _, language = _open_call(session, request, call_id)
    text = body.text.strip()
    with work_slip() as slip:
        try:
            said = (await run_in_threadpool(translate, text, Language.ENGLISH.value, language)).text or text
            audio = await run_in_threadpool(spoken, said, language)
        except Exception:
            raise HTTPException(503, "provider_unavailable")
    if not audio:
        raise HTTPException(503, "provider_unavailable")
    headers = {"Cache-Control": "private, max-age=86400", "X-Said": quote(said), "X-Work-Slip": json.dumps(slip)}
    return Response(audio, media_type="audio/wav", headers=headers)


@router.post("/calls/{call_id}/hear")
async def hear_reply(call_id: int, request: Request, session: Session = Depends(get_session)):
    _, _, language = _open_call(session, request, call_id)
    audio = await request.body()
    if len(audio) > MAX_AUDIO_BYTES or not is_wav(audio) or seconds_of(audio) > MAX_SECONDS:
        raise HTTPException(422, "send 16 kHz mono WAV, at most 25 seconds")
    with work_slip() as slip:
        try:
            text = await run_in_threadpool(get_transcriber().transcribe, audio, language)
        except Exception:
            raise HTTPException(503, "provider_unavailable")
    text = (text or "").strip()
    if not text:
        raise HTTPException(422, "not_heard")
    return {"text": text, "language": language, "work_slip": slip}


@router.post("/calls/{call_id}/checkin")
def spoken_checkin(call_id: int, body: LineIn, request: Request, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    call, member, language = _open_call(session, request, call_id)
    if member.role != Role.ELDER:
        raise HTTPException(422, "check-ins are for elders")
    result = intake.orchestrate(session, member, body.text, now, language=language, source="elder_call", call_id=call.id)
    session.commit()
    return result
