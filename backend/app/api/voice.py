import base64
import binascii
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, member_in_family
from app.api.link import elder_for_token
from app.models import Postcard, Role, VoiceClip
from app.services import closeness as service
from app.services.hearing import MAX_SECONDS as MAX_SECONDS_HEARD
from app.services.hearing import audio_kind, get_transcriber
from app.services.translation import translate

router = APIRouter(tags=["voice messages"])

MAX_BYTES = 1_500_000
MAX_SECONDS = 120
VOICE_ONLY = "🎤"
REPLY_ROLES = (Role.ME, Role.ADULT)


class AudioIn(BaseModel):
    audio: str = Field(min_length=16, max_length=MAX_BYTES * 2)
    seconds: int = Field(ge=1, le=MAX_SECONDS)


class ElderMessageIn(BaseModel):
    to_member_id: int
    text: str | None = Field(None, max_length=2000)
    audio: str | None = Field(None, max_length=MAX_BYTES * 2)
    seconds: int | None = Field(None, ge=1, le=MAX_SECONDS)


def decode_audio(audio: str) -> tuple[bytes, str]:
    try:
        data = base64.b64decode(audio.partition("base64,")[2] or audio, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(422, "the recording could not be read") from exc
    if len(data) > MAX_BYTES:
        raise HTTPException(422, "the recording is too long")
    kind = audio_kind(data)
    if kind is None:
        raise HTTPException(422, "use a WebM, Ogg, MP4, MP3 or WAV recording")
    return data, kind[0]


def _attach(session: Session, card: Postcard, audio: str, seconds: int) -> None:
    data, kind = decode_audio(audio)
    clip = session.get(VoiceClip, card.id) or VoiceClip(postcard_id=card.id)
    clip.data, clip.content_type, clip.seconds = data, kind, seconds
    card.audio_seconds = seconds
    session.add(clip)
    if card.original_text == VOICE_ONLY and seconds <= MAX_SECONDS_HEARD:
        _transcribe(card, data)


def _transcribe(card: Postcard, data: bytes) -> None:
    try:
        said = (get_transcriber().transcribe(data, card.original_language) or "").strip()
    except Exception:
        return
    if not said:
        return
    translation = translate(said, card.original_language, card.target_language)
    card.original_text = said[:2000]
    card.translated_text, card.translation_status = translation.text, translation.status


def _play(session: Session, card: Postcard) -> Response:
    clip = session.get(VoiceClip, card.id)
    if clip is None:
        raise HTTPException(404, "no recording")
    return Response(clip.data, media_type=clip.content_type, headers={"Cache-Control": "private, max-age=86400"})


def _family_card(session: Session, family_id: int, postcard_id: int) -> Postcard:
    family_or_404(session, family_id)
    card = session.get(Postcard, postcard_id)
    if card is None or card.family_id != family_id:
        raise HTTPException(404, "message not found")
    return card


@router.put("/v1/families/{family_id}/postcards/{postcard_id}/audio")
def put_audio(family_id: int, postcard_id: int, body: AudioIn, session: Session = Depends(get_session)):
    card = _family_card(session, family_id, postcard_id)
    _attach(session, card, body.audio, body.seconds)
    session.commit()
    return service.postcard_out(card, service.names_of(session, family_id))


@router.get("/v1/families/{family_id}/postcards/{postcard_id}/audio")
def get_audio(family_id: int, postcard_id: int, session: Session = Depends(get_session)):
    return _play(session, _family_card(session, family_id, postcard_id))


@router.post("/v1/link/{token}/postcards", status_code=201)
def elder_message(token: str, body: ElderMessageIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    recipient = member_in_family(session, elder.family_id, body.to_member_id)
    if recipient.role not in REPLY_ROLES:
        raise HTTPException(422, "messages from here go to the grown-ups in the family")
    text = (body.text or "").strip()
    if not text and not body.audio:
        raise HTTPException(422, "say or type a message")
    if body.audio and body.seconds is None:
        raise HTTPException(422, "a recording needs its length in seconds")
    try:
        card = service.send_postcard(session, elder, recipient, text or VOICE_ONLY, now)
    except service.ClosenessError as error:
        raise HTTPException(422, str(error)) from error
    if body.audio:
        _attach(session, card, body.audio, body.seconds)
    session.commit()
    return service.postcard_out(card, service.names_of(session, elder.family_id))


@router.get("/v1/link/{token}/postcards/{postcard_id}/audio")
def elder_audio(token: str, postcard_id: int, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    card = session.get(Postcard, postcard_id)
    if card is None or elder.id not in (card.to_member_id, card.from_member_id):
        raise HTTPException(404, "message not found")
    return _play(session, card)
