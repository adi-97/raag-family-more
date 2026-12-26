from datetime import datetime, timedelta
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import member_out
from app.models import Alert, Call, Clip, Member, Notification, Reminder, ReminderEvent
from app.reminders import schedule as sched
from app.timeutil import ist_iso, to_ist

Section = Callable[[Session, int, datetime], Any]
SECTIONS: dict[str, Section] = {}


def register_section(name: str, section: Section) -> Section:
    SECTIONS[name] = section
    return section


def upcoming(session: Session, family_id: int, now: datetime, days: int = 7) -> list[dict]:
    start, end = now - timedelta(hours=12), now + timedelta(days=days)
    reminders = session.scalars(select(Reminder).where(Reminder.family_id == family_id, Reminder.active.is_(True))).all()
    existing = {
        (e.reminder_id, e.scheduled_for): e
        for e in session.scalars(
            select(ReminderEvent).join(Reminder).where(Reminder.family_id == family_id, ReminderEvent.scheduled_for >= start)
        )
    }
    rows = []
    for r in reminders:
        for at in sched.occurrences(r.schedule, start, end):
            event = existing.get((r.id, at))
            rows.append(
                {
                    "reminder_id": r.id,
                    "event_id": event.id if event else None,
                    "at": at,
                    "at_ist": ist_iso(at),
                    "deliver_at_ist": ist_iso(event.deliver_at) if event else None,
                    "title": r.title,
                    "kind": r.kind,
                    "channel": r.channel,
                    "for_member_id": r.for_member_id,
                    "reminded_member_id": r.reminded_member_id,
                    "amount_paise": r.amount_paise,
                    "status": event.status if event else "scheduled",
                    "outcome_text": event.outcome_text if event else None,
                    "skip_reason": event.skip_reason if event else None,
                }
            )
    return sorted(rows, key=lambda row: row["at"])


def resource_for(kind: str) -> dict | None:
    from app.services.resources import resource_for as lookup

    return lookup(kind)


def _alerts(session: Session, family_id: int, names: dict[int, str]) -> list[dict]:
    rows = session.scalars(select(Alert).where(Alert.family_id == family_id).order_by(Alert.created_at.desc()).limit(30))
    return [
        {
            "id": a.id,
            "level": a.level,
            "kind": a.kind,
            "text": a.text,
            "member_id": a.member_id,
            "created_at_ist": ist_iso(a.created_at),
            "handled_by": names.get(a.handled_by_id),
            "assigned_to": names.get(a.assigned_to_id),
            "resource": resource_for(a.kind),
        }
        for a in rows
    ]


def _calls(session: Session, family_id: int, names: dict[int, str]) -> list[dict]:
    rows = session.scalars(select(Call).where(Call.family_id == family_id).order_by(Call.scheduled_for.desc()).limit(20))
    return [
        {
            "id": c.id,
            "purpose": c.purpose,
            "member": names.get(c.member_id),
            "member_id": c.member_id,
            "at_ist": ist_iso(c.scheduled_for),
            "status": c.status,
            "attempt": c.attempt,
            "script": c.script,
        }
        for c in rows
    ]


def build(session: Session, family_id: int, now: datetime) -> dict:
    today = to_ist(now).date()
    members = session.scalars(select(Member).where(Member.family_id == family_id).order_by(Member.id)).all()
    names = {m.id: m.name for m in members}
    notes = session.scalars(
        select(Notification).where(Notification.family_id == family_id).order_by(Notification.created_at.desc()).limit(30)
    )
    clips = session.scalars(select(Clip).where(Clip.family_id == family_id))
    data = {
        "now": now,
        "now_ist": ist_iso(now),
        "members": [member_out(m, today) for m in members],
        "clips": [{"id": c.id, "by": names.get(c.recorded_by_id), "purpose": c.purpose, "text": c.text} for c in clips],
        "upcoming": upcoming(session, family_id, now),
        "alerts": _alerts(session, family_id, names),
        "notifications": [
            {"id": n.id, "member_id": n.member_id, "text": n.text, "event_id": n.event_id, "created_at_ist": ist_iso(n.created_at)}
            for n in notes
        ],
        "calls": _calls(session, family_id, {m.id: m.form_of_address or m.name for m in members}),
    }
    for name, section in SECTIONS.items():
        data[name] = section(session, family_id, now)
    return data
