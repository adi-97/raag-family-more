from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.registry import ANSWER_HOOKS, SCRIPT_HOOKS, CallResult, purpose_for
from app.jobs import enqueue, new_trace_id
from app.models import Call, CallStatus, Member, Role

RETRY_GAP = timedelta(minutes=10)
STALE_AFTER = timedelta(hours=2)
OPEN_STATES = (CallStatus.QUEUED, CallStatus.IN_PROGRESS)


def caregiver(session: Session, family_id: int) -> Member | None:
    return session.scalar(
        select(Member).where(Member.family_id == family_id, Member.role == Role.ME).order_by(Member.id)
    )


def address_of(member: Member) -> str:
    return member.form_of_address or member.name


def new_call(
    session: Session,
    member: Member,
    purpose: str,
    at: datetime,
    context: dict | None = None,
    to_phone: str | None = None,
    trace_id: str | None = None,
) -> Call:
    call = Call(
        family_id=member.family_id,
        member_id=member.id,
        purpose=purpose,
        scheduled_for=at,
        context=context or {},
        to_phone=to_phone or member.phone,
        trace_id=trace_id or new_trace_id(),
    )
    session.add(call)
    session.flush()
    return call


def dispatch_due_calls(session: Session, now: datetime) -> dict:
    counts = {"calls": 0, "cancelled": 0}
    due = session.scalars(
        select(Call).where(Call.status == CallStatus.PLANNED, Call.scheduled_for <= now).order_by(Call.scheduled_for)
    ).all()
    for call in due:
        purpose = purpose_for(call)
        reason = purpose.blocked(session, call, now)
        if reason is None and now - call.scheduled_for > STALE_AFTER:
            reason = "stale"
        if reason:
            call.status = CallStatus.CANCELLED
            purpose.on_gave_up(session, call, reason, now)
            counts["cancelled"] += 1
            continue
        script = purpose.build_script(session, call)
        for hook in SCRIPT_HOOKS:
            hook(session, call, script)
        call.script = script
        call.status = CallStatus.QUEUED
        enqueue(
            session,
            "place_call",
            {"call_id": call.id},
            now,
            call.trace_id,
            dedupe_key=f"call:{call.id}",
            family_id=call.family_id,
        )
        counts["calls"] += 1
    session.flush()
    return counts


def follow_up(session: Session, call: Call, at: datetime, attempt: int) -> Call:
    new = Call(
        family_id=call.family_id,
        member_id=call.member_id,
        purpose=call.purpose,
        scheduled_for=at,
        attempt=attempt,
        retry_of_id=call.id,
        context=dict(call.context or {}),
        to_phone=call.to_phone,
        trace_id=call.trace_id,
    )
    session.add(new)
    session.flush()
    return new


def record_call_result(session: Session, call_id: int, result: CallResult, now: datetime) -> Call:
    call = session.get(Call, call_id)
    if call is None:
        raise LookupError("unknown call")
    if call.status not in OPEN_STATES:
        return call
    purpose = purpose_for(call)
    call.ended_at = now
    if result.transcript:
        call.transcript = result.transcript
    if result.outcome == "answered":
        call.status = CallStatus.COMPLETED
        for hook in ANSWER_HOOKS:
            hook(session, call, result, now)
        purpose.on_answered(session, call, result, now)
    else:
        call.status = CallStatus.NO_ANSWER if result.outcome == "no_answer" else CallStatus.FAILED
        retry_at = now + RETRY_GAP
        if call.attempt < purpose.max_attempts and purpose.may_retry(session, call, retry_at):
            purpose.on_retry(session, call, follow_up(session, call, retry_at, call.attempt + 1))
        else:
            purpose.on_gave_up(session, call, result.outcome, now)
    session.commit()
    return call


def call_language(call: Call, member: Member) -> str:
    return (call.script or {}).get("language") or member.language
