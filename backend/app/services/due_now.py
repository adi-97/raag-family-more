from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.reminder_calls import FINAL_STATES, resolve
from app.models import ChatTurn, EventStatus, Medicine, Member, Reminder, ReminderEvent, ReminderKind
from app.services import agent, closeness, prefs
from app.services.lines import line
from app.timeutil import ist_at, ist_date, to_ist

WINDOW = timedelta(minutes=45)
SKIP = (ReminderKind.CHECK_IN, ReminderKind.GREETING, ReminderKind.PET, ReminderKind.PLANT)
OPEN = (EventStatus.PENDING, EventStatus.PLANNED, EventStatus.DELIVERED, EventStatus.LATER)
SAID = "said so to Sneham on her page"


def _hers(session: Session, elder: Member, start: datetime, end: datetime) -> list[ReminderEvent]:
    return list(
        session.scalars(
            select(ReminderEvent)
            .join(Reminder)
            .where(
                Reminder.reminded_member_id == elder.id,
                Reminder.active.is_(True),
                Reminder.kind.not_in(SKIP),
                ReminderEvent.scheduled_for >= start,
                ReminderEvent.scheduled_for < end,
            )
            .order_by(ReminderEvent.scheduled_for)
        )
    )


def today(session: Session, elder: Member, now: datetime) -> list[ReminderEvent]:
    start = ist_at(ist_date(now), time(0, 0))
    return _hers(session, elder, start, start + timedelta(days=1))


def due(session: Session, elder: Member, now: datetime) -> list[ReminderEvent]:
    return [e for e in _hers(session, elder, now - WINDOW, now + timedelta(seconds=1)) if e.status in OPEN]


def _what(session: Session, event: ReminderEvent) -> str:
    medicine = session.get(Medicine, event.reminder.medicine_id) if event.reminder.medicine_id else None
    extra = f" ({medicine.instructions})" if medicine and medicine.instructions else ""
    return f"{event.reminder.title}{extra}"


def _clock(event: ReminderEvent) -> str:
    return to_ist(event.scheduled_for).strftime("%I:%M %p").lstrip("0")


def event_out(session: Session, event: ReminderEvent) -> dict:
    return {"event_id": event.id, "kind": event.reminder.kind, "title": event.reminder.title, "at": _clock(event)}


def day_text(session: Session, elder: Member, now: datetime) -> str:
    rows = today(session, elder, now)
    if not rows:
        return "She has no reminders today. "
    parts = [f"{_clock(e)} {_what(session, e)} ({'done' if e.status == EventStatus.DONE else 'missed' if e.status in FINAL_STATES else 'not yet'})" for e in rows]
    return "Her reminders today, from the app: " + "; ".join(parts) + ". If she asks what is next or what she has to do, tell her from this list. "


def due_text(session: Session, events: list[ReminderEvent]) -> str:
    if not events:
        return ""
    names = "; ".join(f"{e.id} = {_what(session, e)} at {_clock(e)}" for e in events)
    return f"Reminders due for her right now: {names}. If she says she has done or taken one of them, use mark_done with its id. "


def remind(session: Session, elder: Member, event_id: int, now: datetime, language: str) -> str | None:
    event = next((e for e in due(session, elder, now) if e.id == event_id), None)
    if event is None:
        return None
    what = _what(session, event)
    kind = "medicine" if event.reminder.kind == ReminderKind.MEDICINE else "reminder"
    doing = f"reminding her that it is {_clock(event)}, time for her {kind}: {what}. Remind her gently in one or two short sentences and ask whether she has done it"
    contacts = closeness.contacts_of(session, elder)
    turns = closeness.recent_turns(session, elder, now)
    said = agent.warm_reply(session, elder, contacts, f"({_clock(event)}: {what})", now, language, turns, doing)
    text = said or line("reminder_due", language, name=elder.form_of_address or elder.name, what=what)
    session.add(ChatTurn(family_id=elder.family_id, elder_id=elder.id, speaker=closeness.RAAG, text=text[: closeness.HISTORY_CHARS], at=now))
    session.flush()
    return text


def mark_done(session: Session, elder: Member, event_id, now: datetime) -> ReminderEvent | None:
    event = next((e for e in due(session, elder, now) if e.id == event_id), None)
    if event is None:
        return None
    resolve(event, EventStatus.DONE, now, SAID)
    session.flush()
    return event
