from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import family_or_404, get_now, get_session, refused
from app.languages import Language
from app.model_log import work_slip
from app.services import kids_corner as service
from app.services.hearing import MAX_AUDIO_BYTES, MAX_SECONDS, get_transcriber, is_wav, seconds_of

router = APIRouter(tags=["kids"])
BASE = "/v1/families/{family_id}/kids/{child_id}"


class PostcardIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    riddle: bool = False


class UpdateIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    at: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    reveal: bool = False


def _kid(family_id: int, child_id: int, session: Session = Depends(get_session)) -> service.Kid:
    family_or_404(session, family_id)
    try:
        return service.kid_of(session, family_id, child_id)
    except service.KidError as error:
        raise HTTPException(error.status, str(error)) from error


def _run(session: Session, action):
    with refused(session, service.KidError):
        result = action()
    session.commit()
    return result


@router.get(BASE)
def kid_screen(kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    return service.screen(session, kid, now)


@router.get(BASE + "/cards")
def kid_cards(kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    with work_slip() as slip:
        rows = service.cards(session, kid, now)
    session.commit()
    return {"cards": rows, "work_slip": slip}


@router.post(BASE + "/postcards", status_code=201)
def kid_postcard(body: PostcardIn, kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    card = _run(session, lambda: service.send_to_elder(session, kid, body.text, body.riddle, now))
    return {"id": card.id, "translated_text": card.translated_text}


@router.post(BASE + "/updates", status_code=201)
def kid_update(body: UpdateIn, kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    row = _run(session, lambda: service.log_update(session, kid, body.text, now))
    return {"id": row.id, "text": row.text}


@router.post(BASE + "/call-request")
def kid_call_request(kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    return _run(session, lambda: service.request_call(session, kid, now))


@router.post(BASE + "/tasks", status_code=201)
def kid_add_task(body: TaskIn, kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    reminder = _run(session, lambda: service.add_task(session, kid, body.title, body.at, now))
    return {"reminder_id": reminder.id}


@router.post(BASE + "/tasks/{reminder_id}/done")
def kid_task_done(reminder_id: int, kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    return _run(session, lambda: service.complete_task(session, kid, reminder_id, now))


@router.post(BASE + "/riddle/answer")
def kid_riddle(body: TextIn, kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    return _run(session, lambda: service.answer_riddle(session, kid, body.text, body.reveal, now))


@router.post(BASE + "/word/check")
def kid_word(body: TextIn, kid: service.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    return _run(session, lambda: service.check_word(session, kid, body.text, now))


@router.post(BASE + "/hear")
async def kid_hear(request: Request, language: Language | None = None, kid: service.Kid = Depends(_kid)):
    audio = await request.body()
    if len(audio) > MAX_AUDIO_BYTES or not is_wav(audio) or seconds_of(audio) > MAX_SECONDS:
        raise HTTPException(422, "send 16 kHz mono WAV, at most 25 seconds")
    code = (language or Language(kid.child.language)).value
    ear = get_transcriber()
    listen = getattr(ear, "transcribe_native", ear.transcribe) if code != kid.child.language else ear.transcribe
    with work_slip() as slip:
        try:
            text = await run_in_threadpool(listen, audio, code)
        except Exception:
            raise HTTPException(503, "provider_unavailable")
    text = (text or "").strip()
    if not text:
        raise HTTPException(422, "not_heard")
    return {"text": text, "language": code, "work_slip": slip}
