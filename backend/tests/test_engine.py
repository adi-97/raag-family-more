from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app import scheduler
from app.calls.registry import CallResult
from app.calls.service import record_call_result
from app.reminders.engine import ReminderRuleError, validate_reminder
from app.models import (
    Alert,
    AlertLevel,
    Call,
    CallStatus,
    Channel,
    ConsentStatus,
    DoneRule,
    EventStatus,
    Job,
    MemberStatus,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
)
from tests.conftest import add_reminder, ist


def calls(session):
    return session.scalars(select(Call).order_by(Call.id)).all()


def events(session):
    return session.scalars(select(ReminderEvent).order_by(ReminderEvent.scheduled_for)).all()


def medicine_reminder(session, fam, **kw):
    return add_reminder(session, fam, medicine_id=fam["bp"].id, opening_clip_id=fam["clip"].id, **kw)


def test_tick_is_idempotent(session, family):
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 8))
    scheduler.tick(session, ist(2026, 12, 25, 8, 1))
    scheduler.tick(session, ist(2026, 12, 25, 8, 2))
    assert len(events(session)) == 2
    assert len(calls(session)) == 2
    assert session.scalar(select(Job).where(Job.kind == "place_call")) is None


def test_due_call_is_queued_with_the_grandchilds_message(session, family):
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 8))
    counts = scheduler.tick(session, ist(2026, 12, 25, 9))
    assert counts["calls"] == 1
    call = calls(session)[0]
    assert call.status == CallStatus.QUEUED
    assert call.script["family_message"]["text"] == "Arjun says: Ammamma, medicine time! Love you!"
    assert call.script["items"][0]["prompt"] == "Have you taken the BP tablet after breakfast?"
    assert "computer assistant" in call.script["greeting"] and "Priya" in call.script["greeting"]
    job = session.scalar(select(Job).where(Job.kind == "place_call"))
    assert job.payload == {"call_id": call.id} and job.trace_id == call.trace_id


def answer(session, call, reply, now, outcome="answered"):
    call.status = CallStatus.IN_PROGRESS
    session.commit()
    evs = session.scalars(select(ReminderEvent).where(ReminderEvent.call_id == call.id)).all()
    return record_call_result(session, call.id, CallResult(outcome, {e.id: reply for e in evs}), now)


def test_natural_ack_logs_the_dose(session, family):
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    answer(session, calls(session)[0], "Haan, thank you", ist(2026, 12, 25, 9, 2))
    first = events(session)[0]
    assert first.status == EventStatus.DONE and first.outcome_text == "Haan, thank you"


def test_no_answer_retries_twice_ten_minutes_apart_then_alerts(session, family):
    medicine_reminder(session, family)
    now = ist(2026, 12, 25, 9)
    scheduler.tick(session, now)
    for attempt in (1, 2, 3):
        call = session.scalar(
            select(Call).where(Call.status == CallStatus.QUEUED).order_by(Call.id.desc())
        )
        assert call.attempt == attempt
        answer(session, call, None, now, outcome="no_answer")
        now += timedelta(minutes=10)
        scheduler.tick(session, now)
    first = events(session)[0]
    assert first.status == EventStatus.MISSED
    alert = session.scalar(select(Alert).where(Alert.kind == "no_answer"))
    assert alert.level == AlertLevel.ACTION
    assert "(3 tries)" in alert.text and "9:00 AM" in alert.text


def test_two_missed_doses_in_a_row_raise_an_urgent_alert(session, family):
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    answer(session, calls(session)[0], "illa", ist(2026, 12, 25, 9, 1))
    assert session.scalar(select(Alert)) is None
    scheduler.tick(session, ist(2026, 12, 26, 9))
    second = session.scalar(select(Call).where(Call.status == CallStatus.QUEUED))
    answer(session, second, "no", ist(2026, 12, 26, 9, 1))
    alert = session.scalar(select(Alert).where(Alert.kind == "missed_doses"))
    assert alert.level == AlertLevel.URGENT


def test_a_taken_dose_breaks_the_run(session, family):
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    answer(session, calls(session)[0], "no", ist(2026, 12, 25, 9, 1))
    scheduler.tick(session, ist(2026, 12, 26, 9))
    answer(session, session.scalar(select(Call).where(Call.status == CallStatus.QUEUED)), "sari", ist(2026, 12, 26, 9, 1))
    scheduler.tick(session, ist(2026, 12, 27, 9))
    answer(session, session.scalar(select(Call).where(Call.status == CallStatus.QUEUED)), "no", ist(2026, 12, 27, 9, 1))
    assert session.scalar(select(Alert)) is None


def test_later_calls_back_once_in_thirty_minutes(session, family):
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    answer(session, calls(session)[0], "baad mein", ist(2026, 12, 25, 9, 1))
    follow = session.scalar(select(Call).where(Call.status == CallStatus.PLANNED, Call.retry_of_id.is_not(None)))
    assert follow.scheduled_for == ist(2026, 12, 25, 9, 31)
    scheduler.tick(session, ist(2026, 12, 25, 9, 31))
    answer(session, session.get(Call, follow.id), "later", ist(2026, 12, 25, 9, 32))
    first = events(session)[0]
    assert first.status == EventStatus.MISSED and first.skip_reason == "later_again"


def test_items_within_thirty_minutes_share_a_call(session, family):
    medicine_reminder(session, family)
    add_reminder(
        session,
        family,
        kind=ReminderKind.BILL,
        title="The electricity bill is due today.",
        schedule={"type": "daily", "times": ["09:15"]},
        done_rule=DoneRule.NONE,
    )
    scheduler.tick(session, ist(2026, 12, 25, 9))
    today = [c for c in calls(session) if c.scheduled_for < ist(2026, 12, 26)]
    assert len(today) == 1
    assert [i["kind"] for i in today[0].script["items"]] == ["medicine", "bill"]


def test_children_are_never_reminded(session, family):
    reminder = Reminder(
        family_id=family["family"].id,
        for_member_id=family["arjun"].id,
        reminded_member_id=family["arjun"].id,
        kind=ReminderKind.SCHOOL,
        title="PE uniform",
        channel=Channel.NOTIFICATION,
        schedule={"type": "daily", "times": ["20:00"]},
    )
    with pytest.raises(ReminderRuleError):
        validate_reminder(session, reminder)


def test_parent_is_reminded_about_a_child_by_notification(session, family):
    add_reminder(
        session,
        family,
        for_member_id=family["arjun"].id,
        reminded_member_id=family["priya"].id,
        kind=ReminderKind.FEE,
        title="Arjun's school fee",
        channel=Channel.NOTIFICATION,
        amount_paise=1_850_000,
        schedule={"type": "lead", "due": "2027-01-10", "offsets_days": [7, 1], "time": "19:00"},
        done_rule=DoneRule.TAP,
    )
    counts = scheduler.tick(session, ist(2027, 1, 3, 19))
    assert counts["notifications"] == 1
    assert events(session)[0].status == EventStatus.DELIVERED


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"status": MemberStatus.PAUSED, "paused_until": date(2026, 12, 31)}, "paused"),
        ({"status": MemberStatus.OPTED_OUT}, "opted_out"),
        ({"status": MemberStatus.DECEASED}, "deceased"),
        ({"consent_status": ConsentStatus.PENDING}, "no_consent"),
    ],
)
def test_no_calls_without_consent_or_when_stopped(session, family, change, reason):
    for key, value in change.items():
        setattr(family["amma"], key, value)
    session.commit()
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    assert calls(session) == []
    assert {e.skip_reason for e in events(session)} == {reason}


def test_pausing_after_planning_cancels_the_call(session, family):
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 8))
    family["amma"].status = MemberStatus.PAUSED
    session.commit()
    scheduler.tick(session, ist(2026, 12, 25, 9))
    assert calls(session)[0].status == CallStatus.CANCELLED
    assert events(session)[0].skip_reason == "paused"


def test_non_medicine_call_never_placed_in_quiet_hours(session, family):
    add_reminder(
        session,
        family,
        kind=ReminderKind.GREETING,
        title="Happy birthday",
        schedule={"type": "once", "at": "2026-12-25T21:00"},
        done_rule=DoneRule.NONE,
    )
    scheduler.tick(session, ist(2026, 12, 25, 20, 50))
    assert calls(session)[0].scheduled_for == ist(2026, 12, 26, 9)


def test_result_for_a_finished_call_is_ignored(session, family):
    medicine_reminder(session, family)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    call = calls(session)[0]
    answer(session, call, "sari", ist(2026, 12, 25, 9, 1))
    record_call_result(session, call.id, CallResult("no_answer"), ist(2026, 12, 25, 9, 2))
    assert events(session)[0].status == EventStatus.DONE
    assert len(calls(session)) == 2
