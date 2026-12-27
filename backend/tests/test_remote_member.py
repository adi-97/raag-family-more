from app.models import Call
from app.services import away
from app.timeutil import IST, local_iso, zone_of
from tests.conftest import ist


def someone_away(demo):
    fam, members = demo
    adult = next(m for m in members.values() if m["role"] in ("me", "adult"))
    elder = next(m for m in members.values() if m["role"] == "elder")
    return fam, adult, elder


def test_a_member_can_set_and_clear_a_time_zone(client, demo):
    fam, adult, _ = someone_away(demo)
    url = f"/v1/families/{fam}/members/{adult['id']}"
    assert adult["time_zone"] == "Asia/Kolkata"
    assert client.patch(url, json={"time_zone": "Asia/Dubai"}).json()["time_zone"] == "Asia/Dubai"
    assert client.patch(url, json={"time_zone": ""}).json()["time_zone"] == "Asia/Kolkata"


def test_an_unknown_time_zone_is_refused_plainly(client, demo):
    fam, adult, _ = someone_away(demo)
    bad = client.patch(f"/v1/families/{fam}/members/{adult['id']}", json={"time_zone": "Mars/Base"})
    assert bad.status_code == 422 and bad.json()["detail"] == "Pick a time zone from the list, such as Asia/Dubai."


def test_local_times_follow_the_zone():
    at = ist(2026, 12, 25, 19, 30)
    assert local_iso(at, "Asia/Dubai").startswith("2026-12-25T18:00")
    assert local_iso(at, None).startswith("2026-12-25T19:30")
    assert zone_of("Nowhere/At_All") == IST


def test_the_dashboard_suggests_a_time_inside_her_window_and_their_waking_hours(client, demo):
    fam, adult, elder = someone_away(demo)
    client.patch(f"/v1/families/{fam}/members/{adult['id']}", json={"time_zone": "America/New_York"})
    rows = client.get(f"/v1/families/{fam}/dashboard").json()["away"]
    row = next(r for r in rows if r["member_id"] == adult["id"] and r["elder_id"] == elder["id"])
    assert "08:00" <= row["at_ist"][11:16] < "20:00"
    assert 8 <= int(row["at_local"][11:13]) < 22


def test_no_away_section_when_everyone_is_in_india(client, demo):
    fam, _, _ = someone_away(demo)
    assert client.get(f"/v1/families/{fam}/dashboard").json()["away"] == []


def test_the_suggestion_steps_around_her_reminders_and_calls(session, family):
    amma = family["amma"]
    now = ist(2026, 12, 25, 9, 50)
    window = ("10:00", "20:00")
    first = away.good_time(session, amma, "Asia/Dubai", window, now)
    assert first == ist(2026, 12, 25, 10, 0)
    session.add(Call(family_id=family["family"].id, member_id=amma.id, purpose="reminder", scheduled_for=first, trace_id="t"))
    session.flush()
    moved = away.good_time(session, amma, "Asia/Dubai", window, now)
    assert moved >= first + away.BUSY_GAP


def test_no_suggestion_when_their_night_covers_her_whole_window(session, family):
    assert away.good_time(session, family["amma"], "Pacific/Kiritimati", ("18:00", "20:00"), ist(2026, 12, 25, 9)) is None


def weekly_rows(session):
    from sqlalchemy import select

    from app.models import Notification

    return session.scalars(select(Notification).where(Notification.channel == "weekly")).all()


def test_the_weekly_digest_goes_once_on_sunday_evening_their_time(session, family):
    from app.models import Conversation, Mood
    from app.services import summary

    priya, amma = family["priya"], family["amma"]
    priya.time_zone = "Asia/Dubai"
    amma.mood_consent = True
    session.add(Conversation(family_id=family["family"].id, elder_id=amma.id, with_member_id=priya.id, kind="call", at=ist(2026, 12, 24, 19)))
    session.add_all(Mood(family_id=family["family"].id, member_id=amma.id, score=s, at=ist(2026, 12, 23 + i, 10)) for i, s in enumerate((4, 3)))
    session.flush()
    summary.weekly_digest(session, ist(2026, 12, 27, 19, 0))
    assert weekly_rows(session) == []
    summary.weekly_digest(session, ist(2026, 12, 27, 19, 45))
    summary.weekly_digest(session, ist(2026, 12, 27, 23, 0))
    rows = weekly_rows(session)
    assert len(rows) == 1 and rows[0].member_id == priya.id
    assert "1 call with Amma (Priya)" in rows[0].text and "mood about 3.5/5" in rows[0].text


def test_no_weekly_digest_for_family_at_home(session, family):
    from app.services import summary

    summary.weekly_digest(session, ist(2026, 12, 27, 19, 45))
    assert weekly_rows(session) == []


def test_mood_stays_out_of_the_digest_without_her_consent(session, family):
    from app.models import Mood
    from app.services import summary

    family["priya"].time_zone = "Europe/London"
    session.add(Mood(family_id=family["family"].id, member_id=family["amma"].id, score=2, at=ist(2026, 12, 26, 10)))
    session.flush()
    summary.weekly_digest(session, ist(2026, 12, 28, 0, 0))
    text = weekly_rows(session)[0].text
    assert "mood" not in text and "No calls with Amma logged this week" in text


def test_the_old_name_for_india_counts_as_home(client, demo):
    fam, adult, _ = someone_away(demo)
    assert client.patch(f"/v1/families/{fam}/members/{adult['id']}", json={"time_zone": "Asia/Calcutta"}).json()["time_zone"] == "Asia/Kolkata"
    assert client.get(f"/v1/families/{fam}/dashboard").json()["away"] == []
