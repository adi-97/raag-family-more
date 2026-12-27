import calendar as cal
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Member, Occasion, Reminder, ReminderEvent, Role
from app.reminders import schedule as sched
from app.services.check_in import month_bounds
from app.services.greetings import FESTIVALS
from app.services.reminder_admin import category
from app.timeutil import ist_at, ist_date, ist_iso

ROUTINE_KINDS = {"medicine", "check_in", "brief"}
DAILY_ROUTINE_KINDS = {"pet", "plant"}
COMING_KINDS = {"festival", "birthday", "greeting", "appointment", "vaccine", "bill", "renewal", "fee", "school", "pet"}
COMING_DAYS = 60
COMING_MAX = 15
LEAD_WINDOW_DAYS = 16


def _routine(reminder: Reminder) -> bool:
    return reminder.kind in ROUTINE_KINDS or (reminder.kind in DAILY_ROUTINE_KINDS and reminder.schedule.get("type") == "daily")


def _entry(reminder: Reminder, at: datetime, event: ReminderEvent | None) -> dict:
    return {
        "reminder_id": reminder.id,
        "event_id": event.id if event else None,
        "title": reminder.title,
        "kind": reminder.kind,
        "category": category(reminder),
        "routine": _routine(reminder),
        "all_day": False,
        "at_ist": ist_iso(at),
        "for_member_id": reminder.for_member_id,
        "reminded_member_id": reminder.reminded_member_id,
        "amount_paise": reminder.amount_paise,
        "status": event.status if event else "scheduled",
        "due": reminder.schedule.get("due") if reminder.schedule.get("type") == "lead" else None,
    }


def _day_entry(kind: str, title: str, day: date, member_id: int | None = None) -> dict:
    return {
        "reminder_id": None,
        "event_id": None,
        "title": title,
        "kind": kind,
        "category": "occasions",
        "routine": False,
        "all_day": True,
        "at_ist": ist_iso(ist_at(day, time(0, 0))),
        "for_member_id": member_id,
        "reminded_member_id": None,
        "amount_paise": None,
        "status": "scheduled",
        "due": None,
    }


def _birthday_in(born: date, year: int) -> date:
    if born.month == 2 and born.day == 29 and not cal.isleap(year):
        return date(year, 2, 28)
    return date(year, born.month, born.day)


def _special_days(session: Session, family_id: int, first: date, last: date) -> list[dict]:
    out = [_day_entry("festival", f["name"], date.fromisoformat(f["date"])) for f in FESTIVALS if first <= date.fromisoformat(f["date"]) <= last]
    saved = {o.elder_id for o in session.scalars(select(Occasion).where(Occasion.family_id == family_id, Occasion.kind == "birthday"))}
    members = session.scalars(select(Member).where(Member.family_id == family_id, Member.birth_date.is_not(None), Member.role != Role.RELATIVE)).all()
    for member in members:
        if member.id in saved:
            continue
        for year in range(first.year, last.year + 1):
            day = _birthday_in(member.birth_date, year)
            if first <= day <= last:
                age = year - member.birth_date.year
                title = f"{member.name}'s birthday (turns {age})" if 0 < age < 120 else f"{member.name}'s birthday"
                out.append({**_day_entry("birthday", title, day, member.id), "name": member.name, "age": age if 0 < age < 120 else None})
    return out


def _entries(session: Session, family_id: int, start: datetime, end: datetime) -> list[dict]:
    reminders = session.scalars(select(Reminder).where(Reminder.family_id == family_id, Reminder.archived.is_(False))).all()
    by_id = {r.id: r for r in reminders}
    events = session.scalars(
        select(ReminderEvent).where(
            ReminderEvent.reminder_id.in_(by_id), ReminderEvent.scheduled_for >= start, ReminderEvent.scheduled_for < end
        )
    ).all()
    known = {(e.reminder_id, e.scheduled_for) for e in events}
    entries = [_entry(by_id[e.reminder_id], e.scheduled_for, e) for e in events]
    for reminder in reminders:
        if not reminder.active:
            continue
        for at in sched.occurrences(reminder.schedule, start, end):
            if (reminder.id, at) not in known:
                entries.append(_entry(reminder, at, None))
    return entries + _special_days(session, family_id, ist_date(start), ist_date(end - timedelta(seconds=1)))


def _on_due_day(entry: dict) -> dict:
    if not entry["due"]:
        return entry
    return {**entry, "all_day": True, "at_ist": ist_iso(ist_at(date.fromisoformat(entry["due"]), time(0, 0)))}


def month_view(session: Session, family_id: int, year: int, month: int) -> dict:
    start, end = month_bounds(year, month)
    first, last = ist_date(start), ist_date(end - timedelta(seconds=1))
    found = _entries(session, family_id, start - timedelta(days=LEAD_WINDOW_DAYS), end + timedelta(days=LEAD_WINDOW_DAYS))
    days: dict[str, list[dict]] = defaultdict(list)
    seen = set()
    for entry in sorted((_on_due_day(e) for e in found), key=lambda e: (not e["all_day"], e["at_ist"], e["title"], e["event_id"] is None)):
        day = entry["at_ist"][:10]
        key = (entry["reminder_id"], entry["due"] or entry["event_id"], entry["title"], day)
        if not first <= date.fromisoformat(day) <= last or key in seen:
            continue
        seen.add(key)
        days[day].append(entry)
    return {"month": f"{year:04d}-{month:02d}", "days": dict(days)}


def coming_up(session: Session, family_id: int, now: datetime, days: int = COMING_DAYS) -> list[dict]:
    start = ist_at(ist_date(now), time(0, 0))
    found = [_on_due_day(e) for e in _entries(session, family_id, start, start + timedelta(days=days)) if not e["routine"] and e["kind"] in COMING_KINDS]
    seen, out = set(), []
    for entry in sorted(found, key=lambda e: (e["at_ist"][:10], not e["all_day"], e["title"])):
        key = entry["reminder_id"] or (entry["title"], entry["at_ist"][:10])
        if key in seen:
            continue
        seen.add(key)
        out.append({**entry, "days_left": (date.fromisoformat(entry["at_ist"][:10]) - ist_date(now)).days})
    return out[:COMING_MAX]
