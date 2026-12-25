from datetime import date

import pytest
from sqlalchemy import select

from app import scheduler
from app.models import Channel, DoneRule, Member, Notification, ParentConsent, Reminder, ReminderEvent, ReminderKind, Role
from app.providers import SimulatorProvider
from app.services import closeness, kids
from app.worker import run_jobs
from tests.conftest import ist


@pytest.fixture
def home(session, family):
    fam = family["family"]
    rahul = Member(family_id=fam.id, role=Role.ADULT, name="Rahul", language="hi-IN", phone="+919800000003")
    kavya = Member(family_id=fam.id, role=Role.CHILD, name="Kavya", language="en-IN", birth_date=date(2025, 6, 1))
    session.add_all([rahul, kavya])
    session.flush()
    session.add_all([ParentConsent(child_id=family["arjun"].id, parent_id=family["priya"].id), ParentConsent(child_id=kavya.id, parent_id=rahul.id)])
    session.commit()
    return {**family, "rahul": rahul, "kavya": kavya}


def child_reminder(session, home, child, parent, title, kind, schedule, amount=None):
    reminder = Reminder(
        family_id=home["family"].id,
        for_member_id=home[child].id,
        reminded_member_id=home[parent].id,
        kind=kind,
        title=title,
        channel=Channel.NOTIFICATION,
        schedule=schedule,
        done_rule=DoneRule.TAP,
        amount_paise=amount,
    )
    session.add(reminder)
    session.commit()
    return reminder


def once(year, month, day, hh, mm=0):
    return {"type": "once", "at": ist(year, month, day, hh, mm).isoformat()}


def render(session, home, kind, now):
    return kids.render_brief_kind(session, home["family"].id, kind, now)


def test_evening_prep_lists_each_child_with_amounts_and_handlers(session, home):
    child_reminder(session, home, "arjun", "priya", "Arjun: PE uniform", ReminderKind.SCHOOL, once(2026, 12, 26, 8))
    child_reminder(session, home, "arjun", "priya", "Arjun's zoo trip money", ReminderKind.FEE, once(2026, 12, 26, 9), amount=20_000)
    child_reminder(session, home, "kavya", "rahul", "Kavya's vaccines at 10 am", ReminderKind.VACCINE, once(2026, 12, 26, 8))
    text = render(session, home, "evening_prep", ist(2026, 12, 25, 20))
    assert text.splitlines()[0] == "Tomorrow, Sat 26 Dec:"
    assert "Arjun: PE uniform (Priya); Arjun's zoo trip money ₹200 (Priya)" in text
    assert "Kavya: Kavya's vaccines at 10 am (Rahul)" in text


def test_evening_prep_ignores_other_days_and_done_items(session, home):
    child_reminder(session, home, "arjun", "priya", "Today only", ReminderKind.SCHOOL, once(2026, 12, 25, 22))
    child_reminder(session, home, "arjun", "priya", "Next week", ReminderKind.SCHOOL, once(2026, 12, 30, 9))
    assert render(session, home, "evening_prep", ist(2026, 12, 25, 20)) == "Nothing due tomorrow."


def test_evening_prep_includes_tonights_story_and_elder_items(session, home):
    now = ist(2026, 12, 25, 20)
    closeness.save_story(session, home["amma"], "A tale", "bedtime", ist(2026, 12, 25, 10), home["kavya"].id)
    session.add(
        Reminder(
            family_id=home["family"].id,
            for_member_id=home["amma"].id,
            reminded_member_id=home["priya"].id,
            kind=ReminderKind.VIDEO_CALL,
            title="Video call with Amma at 7",
            channel=Channel.NOTIFICATION,
            schedule=once(2026, 12, 26, 19),
        )
    )
    session.commit()
    text = render(session, home, "evening_prep", now)
    assert "Tonight: Ammamma recorded a story for Kavya tonight. Play it at bedtime." in text
    assert "Amma: Video call with Amma at 7 (Priya)" in text


def test_elder_medicine_is_not_in_the_brief(session, home):
    session.add(
        Reminder(
            family_id=home["family"].id,
            for_member_id=home["amma"].id,
            reminded_member_id=home["amma"].id,
            kind=ReminderKind.MEDICINE,
            title="BP tablet",
            channel=Channel.CALL,
            schedule={"type": "daily", "times": ["09:00"]},
        )
    )
    session.commit()
    assert render(session, home, "evening_prep", ist(2026, 12, 25, 20)) == "Nothing due tomorrow."


def test_morning_brief_is_today_only(session, home):
    child_reminder(session, home, "kavya", "rahul", "Kavya: daycare closed", ReminderKind.SCHOOL, once(2026, 12, 25, 9))
    child_reminder(session, home, "arjun", "priya", "Arjun: tomorrow thing", ReminderKind.SCHOOL, once(2026, 12, 26, 9))
    text = render(session, home, "morning", ist(2026, 12, 25, 7))
    assert text == "Today, Fri 25 Dec:\nKavya: daycare closed (Rahul)"
    assert render(session, home, "morning", ist(2026, 12, 27, 7)) == "Nothing due today."


def test_weekly_look_ahead_has_days(session, home):
    child_reminder(session, home, "arjun", "priya", "Arjun: maths test", ReminderKind.SCHOOL, once(2026, 12, 30, 9))
    child_reminder(session, home, "arjun", "priya", "Arjun: too late", ReminderKind.SCHOOL, once(2027, 1, 5, 9))
    text = render(session, home, "weekly", ist(2026, 12, 27, 19))
    assert text.splitlines()[0] == "The week ahead, Mon 28 Dec to Sun 03 Jan:"
    assert "Arjun: Wed maths test (Priya)" in text and "too late" not in text
    assert render(session, home, "weekly", ist(2026, 12, 13, 19)) == "A quiet week ahead. Nothing due."


def test_brief_reminder_delivers_through_the_notification_pipeline(session, home):
    child_reminder(session, home, "arjun", "priya", "Arjun: PE uniform", ReminderKind.SCHOOL, once(2026, 12, 26, 8))
    session.add(
        Reminder(
            family_id=home["family"].id,
            for_member_id=home["priya"].id,
            reminded_member_id=home["priya"].id,
            kind=ReminderKind.BRIEF,
            title="evening_prep",
            channel=Channel.NOTIFICATION,
            schedule={"type": "daily", "times": ["20:00"]},
            done_rule=DoneRule.NONE,
        )
    )
    session.commit()
    now = ist(2026, 12, 25, 20)
    scheduler.tick(session, now)
    run_jobs(session, now, SimulatorProvider(), "t")
    brief = session.scalars(select(Notification).where(Notification.text.like("Tomorrow%"))).one()
    assert "Arjun: PE uniform (Priya)" in brief.text and brief.member_id == home["priya"].id
    assert session.scalar(select(ReminderEvent).where(ReminderEvent.status == "done")) is not None


def test_demo_seeds_briefs_and_closeness_content(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(f"sqlite:///{tmp_path / 'd.db'}", run_worker=False)) as client:
        client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = client.post("/v1/demo/seed").json()["id"]
        dash = client.get(f"/v1/families/{fam}/dashboard").json()
        briefs = {u["title"]: u for u in dash["upcoming"] if u["kind"] == "brief"}
        assert {"evening_prep", "morning", "weekly"} <= set(briefs)
        assert briefs["evening_prep"]["reminded_member_id"] != briefs["weekly"]["reminded_member_id"]
        assert dash["closeness"][0]["postcards"][0]["from"] == "Arjun"
        client.post("/v1/clock", json={"at": "2026-12-25T20:00:00+05:30"})
        client.post("/v1/tick")
        client.post("/v1/tick")
        notes = client.get(f"/v1/families/{fam}/dashboard").json()["notifications"]
        assert any(n["text"].startswith("Tomorrow, Sat 26 Dec:") and "Arjun" in n["text"] for n in notes)
