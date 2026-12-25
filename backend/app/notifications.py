from datetime import datetime
from typing import Callable

from sqlalchemy.orm import Session

from app.models import Notification, Reminder, ReminderEvent
from app.timeutil import to_ist

Renderer = Callable[[Session, ReminderEvent, datetime], str]
RENDERERS: dict[str, Renderer] = {}


def register_renderer(kind: str, renderer: Renderer) -> Renderer:
    RENDERERS[kind] = renderer
    return renderer


def rupees(paise: int) -> str:
    return f"₹{paise / 100:,.0f}"


def default_text(session: Session, event: ReminderEvent, now: datetime) -> str:
    reminder: Reminder = event.reminder
    amount = f" ({rupees(reminder.amount_paise)})" if reminder.amount_paise is not None else ""
    when = to_ist(event.scheduled_for).strftime("%d %b, %I:%M %p")
    return f"{reminder.title}{amount} · {when}"


def notify(session: Session, family_id: int, member_id: int, text: str, now: datetime, channel: str = "notification", event_id: int | None = None) -> Notification:
    note = Notification(family_id=family_id, member_id=member_id, event_id=event_id, channel=channel, text=text, created_at=now)
    session.add(note)
    session.flush()
    return note


def deliver_event(session: Session, event: ReminderEvent, member_id: int, channel: str, now: datetime) -> Notification:
    renderer = RENDERERS.get(event.reminder.kind, default_text)
    return notify(session, event.reminder.family_id, member_id, renderer(session, event, now), now, channel, event.id)
