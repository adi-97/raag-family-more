from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_session
from app.api.link import elder_for_token
from app.languages import Language
from app.services.hearing import MAX_AUDIO_BYTES, MAX_SECONDS, MAX_SPEAK_CHARS, get_transcriber, is_wav, seconds_of, spoken

router = APIRouter(tags=["hearing"])
LANGUAGES = {l.value for l in Language}


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_SPEAK_CHARS)
    language: str | None = None


def _language(value: str | None, fallback: str) -> str:
    language = value or fallback
    if language not in LANGUAGES:
        raise HTTPException(422, "unknown language")
    return language


@router.post("/v1/link/{token}/hear")
async def hear(token: str, request: Request, language: str | None = None, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    language = _language(language, elder.language)
    audio = await request.body()
    if len(audio) > MAX_AUDIO_BYTES or not is_wav(audio) or seconds_of(audio) > MAX_SECONDS:
        raise HTTPException(422, "send 16 kHz mono WAV, at most 25 seconds")
    try:
        text = await run_in_threadpool(get_transcriber().transcribe, audio, language)
    except Exception:
        raise HTTPException(503, "provider_unavailable")
    text = (text or "").strip()
    if not text:
        raise HTTPException(422, "not_heard")
    return {"text": text, "language": language}


@router.post("/v1/link/{token}/speak")
async def speak(token: str, body: SpeakIn, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    language = _language(body.language, elder.language)
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "say something to read aloud")
    try:
        audio = await run_in_threadpool(spoken, text, language)
    except Exception:
        raise HTTPException(503, "provider_unavailable")
    if not audio:
        raise HTTPException(503, "provider_unavailable")
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "private, max-age=86400"})
