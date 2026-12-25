from collections import defaultdict
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Reminder, ReminderEvent
from app.reminders import schedule as sched
from app.services.check_in import month_bounds
from app.services.reminder_admin import category
from app.timeutil import ist_iso

ROUTINE_KINDS = {"medicine", "check_in", "brief"}


def _entry(reminder: Reminder, at: datetime, event: ReminderEvent | None) -> dict:
    return {
        "reminder_id": reminder.id,
        "event_id": event.id if event else None,
        "title": reminder.title,
        "kind": reminder.kind,
        "category": category(reminder),
        "routine": reminder.kind in ROUTINE_KINDS,
        "at_ist": ist_iso(at),
        "for_member_id": reminder.for_member_id,
        "reminded_member_id": reminder.reminded_member_id,
        "amount_paise": reminder.amount_paise,
        "status": event.status if event else "scheduled",
    }


def month_view(session: Session, family_id: int, year: int, month: int) -> dict:
    start, end = month_bounds(year, month)
    reminders = session.scalars(select(Reminder).where(Reminder.family_id == family_id, Reminder.archived.is_(False))).all()
    by_id = {r.id: r for r in reminders}
    events = session.scalars(
        select(ReminderEvent).where(
            ReminderEvent.reminder_id.in_(by_id), ReminderEvent.scheduled_for >= start, ReminderEvent.scheduled_for < end
        )
    ).all()
    known = {(e.reminder_id, e.scheduled_for): e for e in events}
    entries = [_entry(by_id[e.reminder_id], e.scheduled_for, e) for e in events]
    for reminder in reminders:
        if not reminder.active:
            continue
        for at in sched.occurrences(reminder.schedule, start, end):
            if (reminder.id, at) not in known:
                entries.append(_entry(reminder, at, None))
    days: dict[str, list[dict]] = defaultdict(list)
    for entry in sorted(entries, key=lambda e: (e["at_ist"], e["title"])):
        days[entry["at_ist"][:10]].append(entry)
    return {"month": f"{year:04d}-{month:02d}", "days": dict(days)}
