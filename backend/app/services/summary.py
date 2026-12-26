from datetime import datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ADULT_ROLES, Alert, AlertLevel, EventStatus, Member, MemberStatus, Notification, Reminder, ReminderEvent, ReminderKind, Role
from app.notifications import notify
from app.scheduler import register_periodic
from app.timeutil import ist_at, ist_date, to_ist

SUMMARY_AT = time(20, 0)
CHANNEL = "summary"
MAX_NOTES = 5


def _dose_line(session: Session, elder: Member, start: datetime, now: datetime) -> str | None:
    events = session.scalars(
        select(ReminderEvent)
        .join(Reminder)
        .where(
            Reminder.for_member_id == elder.id,
            Reminder.kind == ReminderKind.MEDICINE,
            ReminderEvent.scheduled_for >= start,
            ReminderEvent.scheduled_for <= now,
        )
    ).all()
    if not events:
        return None
    done = sum(1 for e in events if e.status == EventStatus.DONE)
    return f"{elder.form_of_address or elder.name} confirmed {done} of {len(events)} medicines"


def summary_text(session: Session, family_id: int, start: datetime, now: datetime) -> str | None:
    elders = session.scalars(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER, Member.status == MemberStatus.ACTIVE))
    lines = [line for line in (_dose_line(session, e, start, now) for e in elders) if line]
    notes = session.scalars(
        select(Alert.text)
        .where(Alert.family_id == family_id, Alert.level == AlertLevel.INFO, Alert.created_at >= start, Alert.handled_at.is_(None))
        .order_by(Alert.created_at)
        .limit(MAX_NOTES)
    ).all()
    lines.extend(notes)
    if not lines:
        return None
    return "Good to know today: " + " · ".join(lines)


def evening_summary(session: Session, now: datetime) -> None:
    local = to_ist(now)
    if local.time() < SUMMARY_AT:
        return
    start = ist_at(ist_date(now), time(0, 0))
    sent = select(Notification.member_id).where(Notification.channel == CHANNEL, Notification.created_at >= start, Notification.member_id.is_not(None))
    helpers = session.scalars(
        select(Member).where(Member.role.in_(ADULT_ROLES), Member.status != MemberStatus.DECEASED, Member.id.not_in(sent))
    ).all()
    texts: dict[int, str | None] = {}
    for member in helpers:
        if member.family_id not in texts:
            texts[member.family_id] = summary_text(session, member.family_id, start, now)
        if texts[member.family_id]:
            notify(session, member.family_id, member.id, texts[member.family_id], now, channel=CHANNEL)


def register() -> None:
    register_periodic(evening_summary)
