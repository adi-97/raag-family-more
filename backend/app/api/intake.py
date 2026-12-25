from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import adult_member, family_or_404, get_now, get_session, member_in_family
from app.api.link import elder_for_token
from app.languages import Language
from app.model_log import work_slip
from app.models import CaptureVerdict, Member, MemberStatus, Role
from app.services import intake as service
from app.services.hearing import MAX_AUDIO_BYTES, MAX_SECONDS, get_transcriber, is_wav, seconds_of

router = APIRouter(tags=["intake"])


class IntakeIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: Language | None = None
    source: str = Field(default="elder_voice", min_length=1, max_length=24)
    trace_id: str | None = Field(default=None, max_length=32)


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
