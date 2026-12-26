from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.calls.service import new_call
from app.jobs import enqueue, new_trace_id
from app.models import (
    Call,
    CallStatus,
    Channel,
    DoneRule,
    EventStatus,
    Member,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
)
from app.policy import LIFTABLE, blocked_reason, window_for
from app.reminders import schedule as sched
from app.reminders.call_policy import Item, deliver_time, plan_day
from app.timeutil import ist_at, ist_date, parse_hhmm

HORIZON = timedelta(hours=36)
LOOKBACK = timedelta(minutes=15)
REMINDER_CALL = "reminders"
EXEMPT_KINDS = {ReminderKind.MEDICINE}


class ReminderRuleError(ValueError):
    pass


def validate_reminder(session: Session, reminder: Reminder) -> None:
    for_member = session.get(Member, reminder.for_member_id)
    reminded = session.get(Member, reminder.reminded_member_id)
    if for_member is None or reminded is None:
        raise ReminderRuleError("unknown member")
    if for_member.family_id != reminder.family_id or reminded.family_id != reminder.family_id:
        raise ReminderRuleError("members must belong to the reminder's family")
    if reminded.role == Role.CHILD:
        raise ReminderRuleError("children are never contacted; remind a parent instead")
    if Role.RELATIVE in (reminded.role, for_member.role):
        raise ReminderRuleError("relatives are contacts for the family, not reminded by Raag")
    if reminder.channel not in set(Channel):
        raise ReminderRuleError("unknown channel")
    if reminder.channel == Channel.CALL and reminded.phone is None:
        raise ReminderRuleError("a call reminder needs a phone number")
    if reminder.amount_paise is not None and reminder.amount_paise < 0:
        raise ReminderRuleError("amount must be zero or more paise")
    sched.validate(reminder.schedule)


def is_exempt(reminder: Reminder) -> bool:
    return reminder.kind in EXEMPT_KINDS


def _new_event(reminder: Reminder, at: datetime, now: datetime) -> ReminderEvent:
    member = reminder.reminded_member
    deliver_at = at
    if reminder.channel == Channel.CALL:
        deliver_at = deliver_time(at, is_exempt(reminder), window_for(member))
    event = ReminderEvent(reminder_id=reminder.id, scheduled_for=at, deliver_at=deliver_at, trace_id=new_trace_id())
    reason = blocked_reason(member, reminder.channel, ist_date(deliver_at))
    if reason:
        event.status = EventStatus.SKIPPED
        event.skip_reason = reason
        event.resolved_at = now
    return event


def expand(session: Session, now: datetime, horizon: timedelta = HORIZON) -> set[tuple[int, date]]:
    touched: set[tuple[int, date]] = set()
    start, end = now - LOOKBACK, now + horizon
    reminders = session.scalars(select(Reminder).where(Reminder.active.is_(True))).all()
    known = {
        (rid, at)
        for rid, at in session.execute(
            select(ReminderEvent.reminder_id, ReminderEvent.scheduled_for).where(
                ReminderEvent.scheduled_for >= start, ReminderEvent.scheduled_for < end
            )
        )
    }
    for reminder in reminders:
        for at in sched.occurrences(reminder.schedule, start, end):
            if (reminder.id, at) in known:
                continue
            event = _new_event(reminder, at, now)
            try:
                with session.begin_nested():
                    session.add(event)
            except IntegrityError:
                continue
            if reminder.channel == Channel.CALL and event.status == EventStatus.PENDING:
                touched.add((reminder.reminded_member_id, ist_date(event.deliver_at)))
    session.flush()
    return touched


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    start = ist_at(day, parse_hhmm("00:00"))
    return start, start + timedelta(days=1)


def plan_calls(session: Session, member: Member, day: date, now: datetime) -> list[Call]:
    start, end = _day_bounds(day)
    first_attempts = session.scalars(
        select(Call).where(
            Call.member_id == member.id,
            Call.purpose == REMINDER_CALL,
            Call.retry_of_id.is_(None),
            Call.scheduled_for >= start,
            Call.scheduled_for < end,
        )
    ).all()
    replannable = [c for c in first_attempts if c.status == CallStatus.PLANNED and c.scheduled_for > now]
    replannable_ids = {c.id for c in replannable}
    fixed = sum(1 for c in first_attempts if c.status != CallStatus.CANCELLED and c.id not in replannable_ids)
    events = session.scalars(
        select(ReminderEvent)
        .join(Reminder)
        .where(
            Reminder.reminded_member_id == member.id,
            Reminder.channel == Channel.CALL,
            ReminderEvent.deliver_at >= start,
            ReminderEvent.deliver_at < end,
            ReminderEvent.status.in_([EventStatus.PENDING, EventStatus.PLANNED]),
        )
    ).all()
    events = [e for e in events if e.status == EventStatus.PENDING or e.call_id in replannable_ids]
    if not events:
        return []
    for event in events:
        event.call_id = None
    for call in replannable:
        session.delete(call)
    session.flush()
    by_id = {e.id: e for e in events}
    items = [Item(e.id, e.scheduled_for, is_exempt(e.reminder)) for e in events]
    calls = []
    for plan in plan_day(items, window_for(member), member.max_calls_per_day, fixed):
        call = new_call(session, member, REMINDER_CALL, max(plan.at, now))
        for item in plan.items:
            event = by_id[item.key]
            event.call_id = call.id
            event.deliver_at = call.scheduled_for
            event.status = EventStatus.PLANNED
        calls.append(call)
    session.flush()
    return calls


def reopen_lifted(session: Session, member: Member, now: datetime) -> None:
    skipped = session.scalars(
        select(ReminderEvent)
        .join(Reminder)
        .where(
            Reminder.reminded_member_id == member.id,
            ReminderEvent.status == EventStatus.SKIPPED,
            ReminderEvent.skip_reason.in_(LIFTABLE),
            ReminderEvent.deliver_at > now,
        )
    ).all()
    days = set()
    for event in skipped:
        day = ist_date(event.deliver_at)
        if blocked_reason(member, event.reminder.channel, day) is None:
            event.status, event.skip_reason, event.resolved_at = EventStatus.PENDING, None, None
            if event.reminder.channel == Channel.CALL:
                days.add(day)
    session.flush()
    plan_touched(session, {(member.id, day) for day in days}, now)


def plan_touched(session: Session, touched: set[tuple[int, date]], now: datetime) -> None:
    for member_id, day in sorted(touched):
        plan_calls(session, session.get(Member, member_id), day, now)


def dispatch_due_notifications(session: Session, now: datetime) -> int:
    due = session.scalars(
        select(ReminderEvent)
        .join(Reminder)
        .where(
            Reminder.channel != Channel.CALL,
            ReminderEvent.status == EventStatus.PENDING,
            ReminderEvent.deliver_at <= now,
        )
    ).all()
    sent = 0
    for event in due:
        reminder = event.reminder
        reason = blocked_reason(reminder.reminded_member, reminder.channel, ist_date(now))
        if reason:
            event.status = EventStatus.SKIPPED
            event.skip_reason = reason
            event.resolved_at = now
            continue
        enqueue(
            session,
            "notify",
            {"event_id": event.id, "member_id": reminder.reminded_member_id, "channel": reminder.channel},
            now,
            event.trace_id,
            dedupe_key=f"event:{event.id}",
            family_id=reminder.family_id,
        )
        if reminder.done_rule == DoneRule.NONE:
            event.status = EventStatus.DONE
            event.resolved_at = now
        else:
            event.status = EventStatus.DELIVERED
        sent += 1
    session.flush()
    return sent
