from datetime import datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.api.deps import get_now, get_session
from app.api.link import elder_for_token
from app.api.voice import decode_audio
from app.files import stored_file
from app.calls.reminder_calls import FINAL_STATES, resolve
from app.calls.service import address_of
from app.models import ADULT_ROLES, AlertLevel, EventStatus, Medicine, Member, MemberPhoto, MemberStatus, Reminder, ReminderEvent, ReminderKind, Role, Story, StoryClip
from app.services import closeness
from app.services.kids_corner import VOICE_ONLY
from app.services.hearing import MAX_SECONDS as MAX_SECONDS_HEARD
from app.services.hearing import get_transcriber
from app.services.safety import emergency_info
from app.timeutil import ist_at, ist_date, ist_iso, to_ist

router = APIRouter(prefix="/v1/link/{token}", tags=["elder page"])

TAKE_AHEAD = timedelta(hours=2)
HELP_TEXT = "{address} pressed the Help button. Call {address} now. Emergency info: {info}"
TAPPED = "tapped I took it on her page"


def _todays_doses(session: Session, elder: Member, now: datetime) -> list[ReminderEvent]:
    start = ist_at(ist_date(now), time(0, 0))
    return list(
        session.scalars(
            select(ReminderEvent)
            .join(Reminder)
            .where(
                Reminder.for_member_id == elder.id,
                Reminder.kind == ReminderKind.MEDICINE,
                ReminderEvent.scheduled_for >= start,
                ReminderEvent.scheduled_for < start + timedelta(days=1),
            )
            .order_by(ReminderEvent.scheduled_for)
        )
    )


def _dose_out(session: Session, event: ReminderEvent, now: datetime) -> dict:
    taken = event.status == EventStatus.DONE
    medicine = session.get(Medicine, event.reminder.medicine_id) if event.reminder.medicine_id else None
    return {
        "event_id": event.id,
        "name": event.reminder.title,
        "instructions": medicine.instructions if medicine else None,
        "at": to_ist(event.scheduled_for).strftime("%H:%M"),
        "taken": taken,
        "missed": event.status in FINAL_STATES and not taken,
        "can_take": event.status not in FINAL_STATES and event.scheduled_for <= now + TAKE_AHEAD,
    }


@router.get("/doses")
def todays_doses(token: str, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    return [_dose_out(session, e, now) for e in _todays_doses(session, elder, now)]


@router.post("/doses/{event_id}/taken")
def took_dose(token: str, event_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    event = next((e for e in _todays_doses(session, elder, now) if e.id == event_id), None)
    if event is None:
        raise HTTPException(404, "dose not found")
    if event.status != EventStatus.DONE:
        if event.status in FINAL_STATES or event.scheduled_for > now + TAKE_AHEAD:
            raise HTTPException(409, "this dose cannot be marked now")
        resolve(event, EventStatus.DONE, now, TAPPED)
        session.commit()
    return _dose_out(session, event, now)


def _helper(session: Session, elder: Member) -> Member | None:
    people = session.scalars(
        select(Member).where(Member.family_id == elder.family_id, Member.role.in_(ADULT_ROLES), Member.status == MemberStatus.ACTIVE, Member.phone.is_not(None))
    ).all()
    return next((m for m in people if m.role == Role.ME), people[0] if people else None)


@router.post("/help")
def press_help(token: str, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    address = address_of(elder)
    text = HELP_TEXT.format(address=address, info=emergency_info(session, elder))
    create_alert(session, elder.family_id, elder.id, AlertLevel.URGENT, "help", text, f"help:{elder.id}:{to_ist(now):%Y%m%d%H%M}")
    session.commit()
    helper = _helper(session, elder)
    return {"helper": {"id": helper.id, "name": helper.name, "tel": f"tel:{helper.phone}"} if helper else None, "emergency": "tel:112"}


@router.get("/photo/{member_id}")
def family_photo(token: str, member_id: int, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    member = session.get(Member, member_id)
    photo = session.get(MemberPhoto, member_id) if member and member.family_id == elder.family_id else None
    if photo is None:
        raise HTTPException(404, "no photo")
    return stored_file(photo.data, photo.content_type, 604800)


STORY_SECONDS = 180


class StoryIn(BaseModel):
    audio: str = Field(min_length=16, max_length=4_000_000)
    seconds: int = Field(ge=1, le=STORY_SECONDS)
    for_child_id: int | None = None
    title: str | None = Field(None, max_length=120)


def _story_out(session: Session, story: Story) -> dict:
    clip = session.get(StoryClip, story.id)
    child = session.get(Member, story.for_child_id) if story.for_child_id else None
    return {
        "id": story.id,
        "for_child_id": story.for_child_id,
        "for_child": child.name if child else None,
        "text": story.text,
        "seconds": clip.seconds if clip else None,
        "created_at_ist": ist_iso(story.created_at),
    }


def _heard(data: bytes, language: str) -> str:
    try:
        return (get_transcriber().transcribe(data, language) or "").strip()
    except Exception:
        return ""


@router.get("/grandchildren")
def grandchildren(token: str, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    kids = session.scalars(select(Member).where(Member.family_id == elder.family_id, Member.role == Role.CHILD).order_by(Member.id))
    return [{"id": k.id, "name": k.name} for k in kids]


@router.post("/stories", status_code=201)
def record_story(token: str, body: StoryIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    if body.for_child_id is not None:
        child = session.get(Member, body.for_child_id)
        if child is None or child.family_id != elder.family_id or child.role != Role.CHILD:
            raise HTTPException(422, "pick one of your grandchildren")
    data, content_type = decode_audio(body.audio)
    title = (body.title or "").strip()
    said = _heard(data, elder.language) if body.seconds <= MAX_SECONDS_HEARD else ""
    text = said[:2000] or title or VOICE_ONLY
    try:
        story = closeness.save_story(session, elder, text, "story", now, child_id=body.for_child_id)
    except closeness.ClosenessError as error:
        session.rollback()
        raise HTTPException(422, str(error)) from error
    session.add(StoryClip(story_id=story.id, data=data, content_type=content_type, seconds=body.seconds, created_at=now))
    out = _story_out(session, story)
    session.commit()
    return out


@router.get("/stories")
def my_stories(token: str, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    rows = session.scalars(
        select(Story).join(StoryClip, StoryClip.story_id == Story.id).where(Story.elder_id == elder.id).order_by(Story.created_at.desc(), Story.id.desc())
    )
    return [_story_out(session, s) for s in rows]


@router.get("/stories/{story_id}/audio")
def my_story_audio(token: str, story_id: int, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    story = session.get(Story, story_id)
    clip = session.get(StoryClip, story_id) if story and story.elder_id == elder.id else None
    if clip is None:
        raise HTTPException(404, "no recording")
    return stored_file(clip.data, clip.content_type)
