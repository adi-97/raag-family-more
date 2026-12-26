from datetime import datetime

from app.alerts import create_alert
from app.models import AlertLevel, EventStatus, Member, Notification, ReminderEvent, Role
from app.services.summary import CHANNEL, evening_summary
from app.timeutil import IST

from tests.conftest import add_reminder


def at(hh, mm=0):
    return datetime(2026, 12, 26, hh, mm, tzinfo=IST)


def summaries(session):
    return session.query(Notification).filter(Notification.channel == CHANNEL).all()


def test_one_evening_summary_per_adult_with_doses_and_good_news(session, family):
    rahul = Member(family_id=family["family"].id, role=Role.ADULT, name="Rahul", language="hi-IN")
    session.add(rahul)
    reminder = add_reminder(session, family)
    session.add_all(
        [
            ReminderEvent(reminder_id=reminder.id, scheduled_for=at(9), deliver_at=at(9), status=EventStatus.DONE, trace_id="t-1"),
            ReminderEvent(reminder_id=reminder.id, scheduled_for=at(14), deliver_at=at(14), status=EventStatus.MISSED, trace_id="t-2"),
        ]
    )
    create_alert(session, family["family"].id, family["amma"].id, AlertLevel.INFO, "story", "Amma told a new story.", "s-1")
    session.flush()
    evening_summary(session, at(19, 59))
    assert summaries(session) == []
    evening_summary(session, at(20, 5))
    evening_summary(session, at(21))
    sent = summaries(session)
    assert sorted(n.member_id for n in sent) == sorted([family["priya"].id, rahul.id])
    assert "Amma confirmed 1 of 2 medicines" in sent[0].text and "Amma told a new story." in sent[0].text
    assert all(n.member_id != family["arjun"].id and n.member_id != family["amma"].id for n in sent)


def test_quiet_day_sends_nothing(session, family):
    evening_summary(session, at(20, 30))
    assert summaries(session) == []
