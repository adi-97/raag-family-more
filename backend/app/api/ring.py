import json
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_now, get_session
from app.api.link import elder_for_token
from app.calls.service import call_language
from app.languages import Language
from app.model_log import work_slip
from app.models import Call, CallStatus, Member, TranslationStatus
from app.providers import APP
from app.services import app_call, intake
from app.services.hearing import MAX_SPEAK_CHARS, spoken
from app.services.translation import translate

router = APIRouter(prefix="/v1/link/{token}/call", tags=["raag call"])


class StepIn(BaseModel):
    i: int = Field(ge=0, le=60)


class ReplyIn(StepIn):
    text: str = Field(min_length=1, max_length=MAX_SPEAK_CHARS)


def _call(session: Session, token: str, call_id: int) -> tuple[Call, Member]:
    elder = elder_for_token(session, token)
    call = session.get(Call, call_id)
    if call is None or call.member_id != elder.id or call.provider != APP:
        raise HTTPException(404, "call not found")
    if call.status != CallStatus.IN_PROGRESS:
        raise HTTPException(409, "call is not live")
    return call, elder


def _step(call: Call, index: int) -> dict:
    try:
        return app_call.step_of(call, index)
    except LookupError:
        raise HTTPException(422, "no such line in this call")


@router.get("")
def current(token: str, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    call = app_call.ringing(session, elder)
    return {"call": app_call.view(call) if call else None}


@router.post("/{call_id}/answer")
def answer(token: str, call_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    call, _ = _call(session, token, call_id)
    app_call.answer(call, now)
    session.commit()
    return app_call.view(call)


@router.post("/{call_id}/speak")
async def speak(token: str, call_id: int, body: StepIn, session: Session = Depends(get_session)):
    call, elder = _call(session, token, call_id)
    language = call_language(call, elder)
    step = _step(call, body.i)
    said = app_call.state(call).get("said", {}).get(str(body.i))
    with work_slip() as slip:
        try:
            if said is None:
                result = await run_in_threadpool(translate, step["text"], Language.ENGLISH.value, language)
                said = result.text or step["text"]
                if result.status != TranslationStatus.PENDING:
                    app_call.remember_said(call, body.i, said)
                    session.commit()
            audio = await run_in_threadpool(spoken, said, language)
        except Exception:
            raise HTTPException(503, "provider_unavailable")
    if not audio:
        raise HTTPException(503, "provider_unavailable")
    headers = {"Cache-Control": "private, max-age=86400", "X-Said": quote(said), "X-Work-Slip": json.dumps(slip)}
    return Response(audio, media_type="audio/wav", headers=headers)


@router.post("/{call_id}/reply")
def reply(token: str, call_id: int, body: ReplyIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    call, elder = _call(session, token, call_id)
    if not app_call.state(call).get("answered_at"):
        raise HTTPException(409, "answer the call first")
    step = _step(call, body.i)
    if step["kind"] not in (app_call.REPLY, app_call.CHOICE, app_call.CHECK_IN):
        raise HTTPException(422, "this line needs no answer")
    result = app_call.reply(call, step, body.text)
    if step["kind"] == app_call.CHECK_IN:
        language = call_language(call, elder)
        result["saved"] = intake.orchestrate(session, elder, body.text, now, language=language, source="elder_call", call_id=call.id)
    session.commit()
    return result


@router.post("/{call_id}/end")
def end(token: str, call_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    call, _ = _call(session, token, call_id)
    return {"status": app_call.finish(session, call, now).status}
