from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Call, CallStatus, EventStatus, Reminder, ReminderEvent
from app.reminders.engine import REMINDER_CALL, expand, plan_touched, validate_reminder
from app.timeutil import ist_date

OPEN_STATUSES = (EventStatus.PENDING, EventStatus.PLANNED)
SCHEDULE_FIELDS = {"schedule", "channel", "reminded_member_id", "active", "for_member_id"}


def _clear_future(session: Session, reminder: Reminder, now: datetime) -> set[tuple[int, date]]:
    events = session.scalars(
        select(ReminderEvent).where(
            ReminderEvent.reminder_id == reminder.id,
            ReminderEvent.status.in_(OPEN_STATUSES),
            ReminderEvent.deliver_at >= now,
        )
    ).all()
    touched = {(reminder.reminded_member_id, ist_date(e.deliver_at)) for e in events}
    call_ids = {e.call_id for e in events if e.call_id}
    for event in events:
        session.delete(event)
    session.flush()
    for call_id in call_ids:
        call = session.get(Call, call_id)
        if call is None or call.status != CallStatus.PLANNED or call.purpose != REMINDER_CALL:
            continue
        if not session.scalar(select(func.count()).select_from(ReminderEvent).where(ReminderEvent.call_id == call_id)):
            session.delete(call)
    session.flush()
    return touched


def reschedule(session: Session, reminder: Reminder, now: datetime) -> None:
    touched = _clear_future(session, reminder, now)
    if reminder.active:
        touched |= expand(session, now)
    plan_touched(session, touched, now)


def update(session: Session, reminder: Reminder, changes: dict, now: datetime) -> Reminder:
    moved = any(key in SCHEDULE_FIELDS and getattr(reminder, key) != value for key, value in changes.items())
    for key, value in changes.items():
        setattr(reminder, key, value)
    validate_reminder(session, reminder)
    if moved:
        reschedule(session, reminder, now)
    session.flush()
    return reminder


def archive(session: Session, reminder: Reminder, now: datetime) -> None:
    reminder.active = False
    reminder.archived = True
    reschedule(session, reminder, now)
