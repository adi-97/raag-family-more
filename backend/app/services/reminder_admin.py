from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.timeutil import ist_iso
from app.models import EventStatus, Medicine, Reminder, ReminderEvent, Role
from app.reminders import schedule as sched

CATEGORY_BY_KIND = {
    "medicine": "health",
    "check_in": "health",
    "vaccine": "health",
    "appointment": "health",
    "bill": "bills",
    "renewal": "bills",
    "household": "bills",
    "school": "kids",
    "fee": "kids",
    "greeting": "family",
    "video_call": "family",
    "brief": "family",
    "habit": "other",
    "other": "other",
}
HORIZON = timedelta(days=400)
LOW_STOCK_DAYS = 3


def category(reminder: Reminder) -> str:
    if reminder.for_member.role == Role.CHILD:
        return "kids"
    return CATEGORY_BY_KIND.get(reminder.kind, "other")


def next_at(session: Session, reminder: Reminder, now: datetime) -> datetime | None:
    event_at = session.scalar(
        select(ReminderEvent.scheduled_for)
        .where(
            ReminderEvent.reminder_id == reminder.id,
            ReminderEvent.status.in_((EventStatus.PENDING, EventStatus.PLANNED)),
            ReminderEvent.scheduled_for >= now,
        )
        .order_by(ReminderEvent.scheduled_for)
        .limit(1)
    )
    if event_at or not reminder.active:
        return event_at
    found = sched.occurrences(reminder.schedule, now, now + HORIZON)
    return found[0] if found else None


def reminder_out(session: Session, reminder: Reminder, now: datetime) -> dict:
    return {
        "id": reminder.id,
        "kind": reminder.kind,
        "category": category(reminder),
        "title": reminder.title,
        "for_member_id": reminder.for_member_id,
        "reminded_member_id": reminder.reminded_member_id,
        "channel": reminder.channel,
        "schedule": reminder.schedule,
        "amount_paise": reminder.amount_paise,
        "done_rule": reminder.done_rule,
        "medicine_id": reminder.medicine_id,
        "active": reminder.active,
        "next_at_ist": ist_iso(next_at(session, reminder, now)),
    }


def medicine_reminder(session: Session, medicine_id: int) -> Reminder | None:
    return session.scalar(select(Reminder).where(Reminder.medicine_id == medicine_id, Reminder.archived.is_(False)))


def medicine_out(session: Session, medicine: Medicine) -> dict:
    reminder = medicine_reminder(session, medicine.id)
    doses = max(len(reminder.schedule.get("times", [])) if reminder else 1, 1)
    days = None if medicine.tablets_left is None else medicine.tablets_left // doses
    return {
        "id": medicine.id,
        "member_id": medicine.member_id,
        "name": medicine.name,
        "instructions": medicine.instructions,
        "active": medicine.active,
        "times": reminder.schedule.get("times", []) if reminder else [],
        "reminder_id": reminder.id if reminder else None,
        "tablets_left": medicine.tablets_left,
        "days_left": days,
        "running_low": days is not None and days <= LOW_STOCK_DAYS,
    }
