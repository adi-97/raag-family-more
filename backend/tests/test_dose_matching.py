from app.models import EventStatus, ReminderEvent
from app.reminders import engine
from app.services.intake import _resolve_medicine_taken

from .conftest import add_reminder, ist


def twice_daily(session, family):
    reminder = add_reminder(session, family, medicine_id=family["bp"].id, schedule={"type": "daily", "times": ["09:00", "21:00"]})
    engine.expand(session, ist(2026, 12, 26, 7, 0))
    session.commit()
    events = {e.scheduled_for.astimezone(ist(2026, 1, 1).tzinfo).hour: e for e in session.query(ReminderEvent).filter_by(reminder_id=reminder.id) if e.scheduled_for.date().day == 26}
    return reminder, events


def test_saying_taken_again_after_the_morning_dose_does_not_tick_off_tonights(session, family):
    _, events = twice_daily(session, family)
    events[9].status = EventStatus.DONE
    session.commit()
    event, _ = _resolve_medicine_taken(session, family["amma"], "BP tablet", "I took my BP tablet", ist(2026, 12, 26, 10, 0), "t")
    session.refresh(events[21])
    assert events[21].status != EventStatus.DONE
    assert event is None or event.id != events[21].id


def test_taken_near_the_evening_dose_ticks_the_evening_dose(session, family):
    _, events = twice_daily(session, family)
    events[9].status = EventStatus.DONE
    session.commit()
    event, _ = _resolve_medicine_taken(session, family["amma"], "BP tablet", "took it", ist(2026, 12, 26, 20, 45), "t")
    assert event.id == events[21].id and event.status == EventStatus.DONE


def test_taken_in_the_morning_ticks_the_morning_dose(session, family):
    _, events = twice_daily(session, family)
    event, _ = _resolve_medicine_taken(session, family["amma"], "BP tablet", "took it", ist(2026, 12, 26, 9, 20), "t")
    assert event.id == events[9].id


def test_a_morning_word_does_not_take_the_evening_only_dose_or_a_tablet(session, family):
    family["bp"].tablets_left = 10
    add_reminder(session, family, medicine_id=family["bp"].id, schedule={"type": "daily", "times": ["21:00"]})
    engine.expand(session, ist(2026, 12, 26, 7, 0))
    session.commit()
    event, reason = _resolve_medicine_taken(session, family["amma"], "BP tablet", "took it", ist(2026, 12, 26, 10, 0), "t")
    assert event is None and reason == "no_dose_due_yet"
    assert family["bp"].tablets_left == 10


def test_a_second_word_after_the_morning_dose_is_recorded_once(session, family):
    family["bp"].tablets_left = 10
    _, events = twice_daily(session, family)
    first, _ = _resolve_medicine_taken(session, family["amma"], "BP tablet", "took it", ist(2026, 12, 26, 9, 10), "t")
    again, reason = _resolve_medicine_taken(session, family["amma"], "BP tablet", "took it", ist(2026, 12, 26, 10, 0), "t")
    assert first.id == events[9].id and again is None and reason == "already_recorded"
    assert family["bp"].tablets_left == 9
