from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.timeutil import ist_iso
from app.models import Channel, DoneRule, EventStatus, Medicine, Member, Reminder, ReminderEvent, ReminderKind, Role
from app.reminders import manage, schedule as sched
from app.reminders.engine import validate_reminder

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
    "pet": "pets",
    "plant": "pets",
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


def any_medicine_reminder(session: Session, medicine_id: int) -> Reminder | None:
    return session.scalar(
        select(Reminder).where(Reminder.medicine_id == medicine_id).order_by(Reminder.archived.asc(), Reminder.id.desc())
    )


def new_medicine_reminder(family_id: int, member: Member, medicine: Medicine, times: list[str], opening_clip_id: int | None) -> Reminder:
    is_elder = member.role == Role.ELDER
    return Reminder(
        family_id=family_id,
        for_member_id=member.id,
        reminded_member_id=member.id,
        kind=ReminderKind.MEDICINE,
        title=medicine.name,
        channel=Channel.CALL if is_elder else Channel.NOTIFICATION,
        schedule={"type": "daily", "times": times},
        done_rule=DoneRule.ACK if is_elder else DoneRule.TAP,
        medicine_id=medicine.id,
        opening_clip_id=opening_clip_id if is_elder else None,
    )


def restart_medicine(session: Session, family_id: int, medicine: Medicine, now: datetime, opening_clip_id: int | None = None) -> Reminder:
    reminder = any_medicine_reminder(session, medicine.id)
    medicine.active = True
    if reminder is None:
        reminder = new_medicine_reminder(family_id, session.get(Member, medicine.member_id), medicine, ["09:00"], opening_clip_id)
        validate_reminder(session, reminder)
        session.add(reminder)
        session.flush()
        manage.reschedule(session, reminder, now)
        return reminder
    was_active = reminder.active and not reminder.archived
    reminder.archived = False
    reminder.active = True
    reminder.title = medicine.name
    validate_reminder(session, reminder)
    if not was_active:
        manage.reschedule(session, reminder, now)
    session.flush()
    return reminder


def purge_medicine(session: Session, medicine: Medicine, now: datetime) -> None:
    for reminder in session.scalars(select(Reminder).where(Reminder.medicine_id == medicine.id)).all():
        manage.archive(session, reminder, now)
        session.delete(reminder)
    session.flush()
    session.delete(medicine)
    session.flush()


def medicine_out(session: Session, medicine: Medicine) -> dict:
    reminder = medicine_reminder(session, medicine.id)
    stored = reminder or any_medicine_reminder(session, medicine.id)
    times = stored.schedule.get("times", []) if stored else []
    doses = max(len(times), 1)
    days = None if medicine.tablets_left is None else medicine.tablets_left // doses
    return {
        "id": medicine.id,
        "member_id": medicine.member_id,
        "name": medicine.name,
        "instructions": medicine.instructions,
        "active": medicine.active,
        "times": times,
        "reminder_id": reminder.id if reminder else None,
        "tablets_left": medicine.tablets_left,
        "days_left": days,
        "running_low": days is not None and days <= LOW_STOCK_DAYS,
    }
