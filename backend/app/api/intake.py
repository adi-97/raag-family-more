from datetime import datetime

import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import adult_member, family_or_404, get_now, get_session, member_in_family
from app.api.link import elder_for_token
from app.languages import Language
from app.model_log import work_slip
from app.models import CaptureVerdict, Member, MemberStatus, Role
from app.services import assist as assistant
from app.services import intake as service
from app.services import kids_corner
from app.services.hearing import MAX_AUDIO_BYTES, MAX_SECONDS, MAX_SPEAK_CHARS, get_transcriber, is_wav, seconds_of, spoken

router = APIRouter(tags=["intake"])


class IntakeIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: Language | None = None
    source: str = Field(default="elder_voice", min_length=1, max_length=24)
    trace_id: str | None = Field(default=None, max_length=32)


class AssistIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    screen: str | None = Field(default=None, max_length=40)
    language: Language | None = None


class MemberIntakeIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: Language | None = None
    elder_id: int | None = None


def _subject_elder(session: Session, family_id: int, elder_id: int | None) -> Member:
    if elder_id is not None:
        elder = member_in_family(session, family_id, elder_id)
    else:
        elder = session.scalar(
            select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER, Member.status != MemberStatus.DECEASED).order_by(Member.id)
        )
    if elder is None or elder.role != Role.ELDER:
        raise HTTPException(404, "elder not found")
    return elder


@router.post("/v1/link/{token}/intake", status_code=201)
def elder_intake(
    token: str,
    body: IntakeIn,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    elder = elder_for_token(session, token)
    try:
        result = service.orchestrate(
            session,
            elder,
            body.text,
            now,
            language=body.language,
            source=body.source,
            trace_id=body.trace_id,
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    session.commit()
    return result


@router.get("/v1/families/{family_id}/intake")
def list_intake(
    family_id: int,
    verdict: CaptureVerdict | None = None,
    elder_id: int | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    session: Session = Depends(get_session),
):
    family_or_404(session, family_id)
    return service.family_ledger(session, family_id, limit=limit, verdict=verdict, elder_id=elder_id)


@router.post("/v1/families/{family_id}/members/{member_id}/intake", status_code=201)
def member_intake(
    family_id: int,
    member_id: int,
    body: MemberIntakeIn,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    family_or_404(session, family_id)
    actor = adult_member(session, family_id, member_id)
    elder = _subject_elder(session, family_id, body.elder_id)
    try:
        result = service.orchestrate(session, elder, body.text, now, language=body.language or actor.language, actor=actor)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    session.commit()
    return result


@router.post("/v1/families/{family_id}/members/{member_id}/hear")
async def member_hear(
    family_id: int,
    member_id: int,
    request: Request,
    language: Language | None = None,
    session: Session = Depends(get_session),
):
    family_or_404(session, family_id)
    actor = adult_member(session, family_id, member_id)
    audio = await request.body()
    if len(audio) > MAX_AUDIO_BYTES or not is_wav(audio) or seconds_of(audio) > MAX_SECONDS:
        raise HTTPException(422, "send 16 kHz mono WAV, at most 25 seconds")
    code = (language or Language(actor.language)).value
    with work_slip() as slip:
        try:
            text = await run_in_threadpool(get_transcriber().transcribe, audio, code)
        except Exception:
            raise HTTPException(503, "provider_unavailable")
    text = (text or "").strip()
    if not text:
        raise HTTPException(422, "not_heard")
    return {"text": text, "language": code, "work_slip": slip}


class MemberSpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_SPEAK_CHARS)
    language: Language | None = None


@router.post("/v1/families/{family_id}/members/{member_id}/speak")
async def member_speak(family_id: int, member_id: int, body: MemberSpeakIn, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    member = member_in_family(session, family_id, member_id)
    if member.role == Role.CHILD:
        try:
            kids_corner.kid_of(session, family_id, member_id)
        except kids_corner.KidError as error:
            raise HTTPException(error.status, str(error)) from error
    return await speak_reply(body.text, (body.language or Language(member.language)).value)


async def speak_reply(raw: str, code: str) -> Response:
    text = raw.strip()
    if not text:
        raise HTTPException(422, "say something to read aloud")
    with work_slip() as slip:
        try:
            audio = await run_in_threadpool(spoken, text, code)
        except Exception:
            raise HTTPException(503, "provider_unavailable")
    if not audio:
        raise HTTPException(503, "provider_unavailable")
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "private, max-age=86400", "X-Work-Slip": json.dumps(slip)})


@router.post("/v1/families/{family_id}/members/{member_id}/assist")
def member_assist(
    family_id: int,
    member_id: int,
    body: AssistIn,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    family_or_404(session, family_id)
    member = adult_member(session, family_id, member_id)
    try:
        elder = _subject_elder(session, family_id, None)
    except HTTPException:
        elder = None
    language = (body.language or Language(member.language)).value
    with work_slip() as slip:
        result = assistant.assist(session, member, elder, body.text, body.screen, now, language)
    session.commit()
    return {**result, "work_slip": slip}
