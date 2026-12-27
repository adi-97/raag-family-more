from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.calls.registry import CallResult, register_purpose
from app.calls.service import address_of, new_call
from app.models import ADULT_ROLES, Alert, AlertLevel, Call, Member, Postcard, Role, TranslationStatus
from app.services import needs
from app.services.lines import line
from app.policy import stopped_reason
from app.timeutil import ist_date, parse_hhmm, to_ist, zone_of

KIND = "video_call"
NOTICE = "video_notice"
OPEN_FOR = timedelta(hours=6)
HEADS_UP = timedelta(minutes=5)


class VideoError(ValueError):
    pass


def open_request(session: Session, elder: Member, now: datetime) -> Alert | None:
    return session.scalar(
        select(Alert)
        .where(Alert.family_id == elder.family_id, Alert.member_id == elder.id, Alert.kind == KIND, Alert.handled_at.is_(None), Alert.created_at >= now - OPEN_FOR)
        .order_by(Alert.created_at.desc())
    )


def ask(session: Session, elder: Member, wanted: Member | None, now: datetime) -> Alert:
    existing = open_request(session, elder, now)
    if existing is not None:
        return existing
    who = f" with {wanted.name}" if wanted else ""
    alert = create_alert(
        session, elder.family_id, elder.id, AlertLevel.ACTION, KIND,
        f"{address_of(elder)} would like a video call{who}. Reply to tell her when you will call on WhatsApp.",
        f"video:{elder.id}:{int(now.timestamp())}", now,
    )
    if wanted is not None:
        alert.assigned_to_id = wanted.id
    return alert


def _free_at(member: Member, at: str, now: datetime) -> datetime:
    try:
        hour = parse_hhmm(at)
    except (ValueError, AttributeError) as exc:
        raise VideoError("Pick the time you will be free.") from exc
    zone = zone_of(member.time_zone)
    day = now.astimezone(zone).date()
    theirs = datetime.combine(day, hour, tzinfo=zone)
    if theirs < now:
        theirs += timedelta(days=1)
    return theirs


def answer(session: Session, alert: Alert, member: Member, at: str | None, now: datetime) -> Postcard:
    if alert.kind != KIND:
        raise VideoError("This alert is not a video call request.")
    if member.role not in ADULT_ROLES:
        raise VideoError("Only a family adult can answer.")
    elder = session.get(Member, alert.member_id) if alert.member_id else None
    if elder is None or elder.role != Role.ELDER:
        raise VideoError("This request has no parent to answer.")
    free = _free_at(member, at, now) if at else None
    name = address_of(member)
    text = line("video_later", elder.language, name=name, time=to_ist(free).strftime("%I:%M %p").lstrip("0")) if free else line("video_now", elder.language, name=name)
    card = Postcard(
        family_id=elder.family_id, from_member_id=member.id, to_member_id=elder.id, kind="video",
        original_text=text, original_language=elder.language, target_language=elder.language,
        translated_text=text, translation_status=TranslationStatus.DONE, created_at=now,
    )
    session.add(card)
    alert.handled_at = alert.handled_at or now
    alert.handled_by_id = alert.handled_by_id or member.id
    needs.settle_for_reply(session, elder, member, now)
    if free is not None:
        new_call(session, elder, NOTICE, max(now, free - HEADS_UP), context={"from_member_id": member.id})
    session.flush()
    return card


class VideoNotice:
    name = NOTICE
    max_attempts = 1

    def blocked(self, session: Session, call: Call, now: datetime) -> str | None:
        return stopped_reason(session.get(Member, call.member_id), ist_date(now))

    def build_script(self, session: Session, call: Call) -> dict:
        elder = session.get(Member, call.member_id)
        caller = session.get(Member, (call.context or {}).get("from_member_id"))
        return {"language": elder.language, "message": line("video_soon", elder.language, name=address_of(caller) if caller else "")}

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        return None

    def may_retry(self, session: Session, call: Call, at: datetime) -> bool:
        return False

    def on_retry(self, session: Session, old: Call, new: Call) -> None:
        return None

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None:
        return None


def register() -> None:
    register_purpose(VideoNotice())
