from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.calls.registry import ITEM_HANDLERS, CallResult, ItemHandler, register_item, register_purpose, run_tools
from app.calls.service import address_of, caregiver, follow_up
from app.models import (
    AlertLevel,
    Call,
    Channel,
    Clip,
    DoneRule,
    EventStatus,
    MedicalDocument,
    Medicine,
    Member,
    Reminder,
    ReminderEvent,
    ReminderKind,
)
from app.policy import blocked_reason, helper_name, window_for
from app.reminders.acks import Ack, classify
from app.reminders.engine import REMINDER_CALL, is_exempt
from app.timeutil import ist_date, to_ist

LATER_GAP = timedelta(minutes=30)
FINAL_STATES = (EventStatus.DONE, EventStatus.DECLINED, EventStatus.MISSED)
GAVE_UP_OUTCOMES = ("no_answer", "failed")


def resolve(event: ReminderEvent, status: str, now: datetime, text: str | None = None, reason: str | None = None) -> None:
    event.status = status
    event.resolved_at = now
    if text is not None:
        event.outcome_text = text
    if reason is not None:
        event.skip_reason = reason


class AckItem:
    def prompt(self, session: Session, reminder: Reminder, event: ReminderEvent) -> dict:
        return {"prompt": reminder.title, "expects_answer": True}

    def on_answer(self, session: Session, call: Call, event: ReminderEvent, result: CallResult, now: datetime) -> None:
        text = result.replies.get(event.id)
        ack = classify(text)
        if ack == Ack.DONE:
            resolve(event, EventStatus.DONE, now, text)
        elif ack == Ack.NO:
            resolve(event, EventStatus.DECLINED, now, text)
        elif ack == Ack.LATER and event.later_count == 0:
            event.later_count = 1
            event.status = EventStatus.LATER
            event.outcome_text = text
        else:
            resolve(event, EventStatus.MISSED, now, text, "unclear" if ack == Ack.UNCLEAR else "later_again")


NEW_FOR = timedelta(days=14)


def _new_from_doctor(session: Session, medicine: Medicine, event: ReminderEvent) -> str:
    doc = session.get(MedicalDocument, medicine.document_id) if medicine.document_id else None
    doctor = (doc.result or {}).get("doctor_name") if doc else None
    if not doctor or event.scheduled_for - doc.created_at > NEW_FOR:
        return ""
    return f"This is the new tablet {doctor} gave you. "


class MedicineItem(AckItem):
    def prompt(self, session: Session, reminder: Reminder, event: ReminderEvent) -> dict:
        medicine = session.get(Medicine, reminder.medicine_id) if reminder.medicine_id else None
        if medicine is None:
            return super().prompt(session, reminder, event)
        when = f" {medicine.instructions}" if medicine.instructions else ""
        return {"prompt": f"{_new_from_doctor(session, medicine, event)}Have you taken the {medicine.name}{when}?", "expects_answer": True}


class InfoItem:
    def prompt(self, session: Session, reminder: Reminder, event: ReminderEvent) -> dict:
        return {"prompt": reminder.title, "expects_answer": False}

    def on_answer(self, session: Session, call: Call, event: ReminderEvent, result: CallResult, now: datetime) -> None:
        resolve(event, EventStatus.DONE if event.reminder.done_rule == DoneRule.NONE else EventStatus.DELIVERED, now)


ACK_ITEM = AckItem()
INFO_ITEM = InfoItem()


def handler_for(reminder: Reminder) -> ItemHandler:
    handler = ITEM_HANDLERS.get(reminder.kind)
    if handler:
        return handler
    return ACK_ITEM if reminder.done_rule == DoneRule.ACK else INFO_ITEM


def check_missed_doses(session: Session, event: ReminderEvent):
    reminder = event.reminder
    if reminder.kind != ReminderKind.MEDICINE:
        return None
    last_two = session.scalars(
        select(ReminderEvent)
        .where(ReminderEvent.reminder_id == reminder.id, ReminderEvent.status.in_(FINAL_STATES))
        .order_by(ReminderEvent.scheduled_for.desc())
        .limit(2)
    ).all()
    if len(last_two) < 2 or any(e.status == EventStatus.DONE for e in last_two):
        return None
    member = reminder.for_member
    medicine = session.get(Medicine, reminder.medicine_id) if reminder.medicine_id else None
    what = medicine.name if medicine else reminder.title
    return create_alert(
        session,
        reminder.family_id,
        member.id,
        AlertLevel.URGENT,
        "missed_doses",
        f"{member.name} has missed the {what} twice in a row. Call {address_of(member)}?",
        f"missed_doses:{last_two[0].id}",
        event.resolved_at,
    )


class ReminderCallPurpose:
    name = REMINDER_CALL
    max_attempts = 3

    def _events(self, session: Session, call: Call) -> list[ReminderEvent]:
        return list(
            session.scalars(
                select(ReminderEvent).where(ReminderEvent.call_id == call.id).order_by(ReminderEvent.scheduled_for)
            )
        )

    def blocked(self, session: Session, call: Call, now: datetime) -> str | None:
        return blocked_reason(session.get(Member, call.member_id), Channel.CALL, ist_date(now))

    def build_script(self, session: Session, call: Call) -> dict:
        member = session.get(Member, call.member_id)
        owner = caregiver(session, call.family_id)
        owner_name = owner.name if owner else None
        address = address_of(member)
        family_message = None
        items = []
        for event in self._events(session, call):
            reminder = event.reminder
            if family_message is None and reminder.opening_clip_id:
                clip = session.get(Clip, reminder.opening_clip_id)
                speaker = session.get(Member, clip.recorded_by_id)
                family_message = {"clip_id": clip.id, "speaker": speaker.name, "text": f"{speaker.name} says: {clip.text}"}
            items.append({"event_id": event.id, "kind": reminder.kind, **handler_for(reminder).prompt(session, reminder, event)})
        return {
            "language": member.language,
            "greeting": f"Namaste {address}. This is {helper_name(owner_name)}, a computer assistant.",
            "family_message": family_message,
            "items": items,
            "closing": f"Thank you, {address}. Shall I ask {owner_name or 'the family'} to call you?",
        }

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        events = self._events(session, call)
        run_tools(session, call, None, result, now)
        for event in events:
            handler_for(event.reminder).on_answer(session, call, event, result, now)
        later = [e for e in events if e.status == EventStatus.LATER]
        if later:
            callback = follow_up(session, call, now + LATER_GAP, 1)
            self.on_retry(session, call, callback)
        self._after(session, events)

    def may_retry(self, session: Session, call: Call, at: datetime) -> bool:
        events = self._events(session, call)
        member = session.get(Member, call.member_id)
        return bool(events) and (any(is_exempt(e.reminder) for e in events) or window_for(member).contains(at))

    def on_retry(self, session: Session, old: Call, new: Call) -> None:
        for event in self._events(session, old):
            if event.status in (EventStatus.PLANNED, EventStatus.LATER):
                event.call_id = new.id
                event.deliver_at = new.scheduled_for
                event.status = EventStatus.PLANNED

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None:
        events = [e for e in self._events(session, call) if e.status in (EventStatus.PLANNED, EventStatus.LATER)]
        missed = outcome in GAVE_UP_OUTCOMES
        for event in events:
            resolve(event, EventStatus.MISSED if missed else EventStatus.SKIPPED, now, reason=outcome)
        if missed and events:
            member = session.get(Member, call.member_id)
            first = min(e.scheduled_for for e in events)
            local = to_ist(first).strftime("%I:%M %p").lstrip("0")
            create_alert(
                session,
                call.family_id,
                member.id,
                AlertLevel.ACTION,
                "no_answer",
                f"{member.name} didn't answer the {local} reminder ({call.attempt} tries). Call {address_of(member)}?",
                f"no_answer:{call.id}",
                now,
            )
        self._after(session, events)

    def _after(self, session: Session, events: list[ReminderEvent]) -> None:
        session.flush()
        for event in events:
            if event.status in (EventStatus.MISSED, EventStatus.DECLINED):
                check_missed_doses(session, event)


def register() -> None:
    register_purpose(ReminderCallPurpose())
    register_item(ReminderKind.MEDICINE, MedicineItem())
