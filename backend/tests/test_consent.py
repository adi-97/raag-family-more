import pytest
from sqlalchemy import select

from app import scheduler
from app.calls.registry import ToolCall
from app.calls.service import new_call
from app.models import Alert, AlertLevel, Call, CallStatus, ConsentStatus, Member, ReminderEvent
from app.models.care import ElderPrefs
from tests.conftest import add_reminder, ist
from tests.test_safety import run_call


def pending(session, fam):
    fam["amma"].consent_status = ConsentStatus.PENDING
    session.commit()


def consent_call(session, fam, now):
    call = new_call(session, fam["amma"], "consent", now)
    scheduler.tick(session, now)
    session.refresh(call)
    return call


def yes_no(consent, mood=None):
    tools = [ToolCall("consent", {"answer": consent})]
    return tools + ([ToolCall("mood_consent", {"answer": mood})] if mood else [])


def practice_calls(session):
    return list(session.scalars(select(Call).where(Call.purpose == "practice")))


def test_consent_script_states_the_promises_and_asks_two_separate_questions(session, family):
    pending(session, family)
    call = consent_call(session, family, ist(2026, 12, 25, 10))
    script = call.script
    text = " ".join(script["lines"])
    for phrase in ("computer helper, set up by Priya", "never ask you for money, an OTP, a PIN", "recorded", "stop these calls"):
        assert phrase in text
    consent, mood = script["items"]
    assert (consent["key"], consent["tool"], consent["answers"]) == ("consent", "consent", ["yes", "no"])
    assert (mood["key"], mood["tool"], mood["ask_if"]) == ("mood_consent", "mood_consent", {"key": "consent", "answer": "yes"})


def test_yes_gives_consent_and_plans_the_practice_call(session, family):
    pending(session, family)
    now = ist(2026, 12, 25, 10)
    call = consent_call(session, family, now)
    run_call(session, call, now, tools=yes_no("yes", "yes"))
    amma = family["amma"]
    assert amma.consent_status == ConsentStatus.GIVEN and amma.mood_consent is True
    practice = practice_calls(session)[0]
    assert practice.scheduled_for == ist(2026, 12, 25, 10, 1)


def test_a_yes_late_in_the_evening_plans_the_practice_call_for_her_next_window(session, family):
    pending(session, family)
    now = ist(2026, 12, 25, 21)
    run_call(session, consent_call(session, family, now), now, tools=yes_no("yes"))
    window = family["amma"].call_window_start
    hh, mm = map(int, window.split(":"))
    start = max((hh, mm), (9, 0))
    assert practice_calls(session)[0].scheduled_for == ist(2026, 12, 26, *start)


def test_mood_consent_is_a_separate_yes(session, family):
    pending(session, family)
    now = ist(2026, 12, 25, 10)
    run_call(session, consent_call(session, family, now), now, tools=yes_no("yes", "no"))
    assert family["amma"].consent_status == ConsentStatus.GIVEN and family["amma"].mood_consent is False


def test_mood_yes_without_consent_yes_changes_nothing(session, family):
    pending(session, family)
    now = ist(2026, 12, 25, 10)
    run_call(session, consent_call(session, family, now), now, tools=yes_no("no", "yes"))
    assert family["amma"].mood_consent is False


def test_no_declines_alerts_the_family_and_stops_reminder_calls(session, family):
    pending(session, family)
    add_reminder(session, family, medicine_id=family["bp"].id)
    now = ist(2026, 12, 25, 8, 30)
    run_call(session, consent_call(session, family, now), now, tools=yes_no("no"))
    assert family["amma"].consent_status == ConsentStatus.DECLINED
    alert = session.scalar(select(Alert).where(Alert.kind == "consent_declined"))
    assert alert.level == AlertLevel.INFO
    assert practice_calls(session) == []
    scheduler.tick(session, ist(2026, 12, 25, 9))
    assert session.scalars(select(Call).where(Call.purpose == "reminders", Call.status == CallStatus.QUEUED)).all() == []
    assert {e.skip_reason for e in session.scalars(select(ReminderEvent))} == {"no_consent"}


def test_an_unclear_answer_changes_nothing(session, family):
    pending(session, family)
    now = ist(2026, 12, 25, 10)
    run_call(session, consent_call(session, family, now), now, tools=yes_no("maybe"))
    assert family["amma"].consent_status == ConsentStatus.PENDING and practice_calls(session) == []


def test_practice_teaches_the_basics_and_stores_nothing_real(session, family):
    now = ist(2026, 12, 25, 10)
    practice = new_call(session, family["amma"], "practice", now)
    scheduler.tick(session, now)
    session.refresh(practice)
    keys = [i["key"] for i in practice.script["items"]]
    assert keys == ["repeat", "slower", "later", "speed", "best_time", "safety_basics"]
    basics = practice.script["items"][-1]["prompt"]
    for phrase in ("OTP", "Digital arrest is always fake", "Pension offices do not call", "tell Priya"):
        assert phrase in basics
    run_call(session, practice, now, transcript="digital arrest, otp, extra tablet")
    assert session.scalars(select(Alert)).all() == []


@pytest.mark.parametrize(
    "start,end,ok",
    [("10:00", "18:30", True), ("09:00", "20:00", True), ("08:00", "18:00", False), ("10:00", "21:00", False), ("18:00", "10:00", False), ("ten", "18:00", False), ("9:00", "18:00", False)],
)
def test_best_time_is_validated(session, family, start, end, ok):
    now = ist(2026, 12, 25, 10)
    practice = new_call(session, family["amma"], "practice", now)
    run_call(session, practice, now, tools=[ToolCall("set_call_window", {"start": start, "end": end})])
    expected = (start, end) if ok else ("09:00", "20:00")
    assert (family["amma"].call_window_start, family["amma"].call_window_end) == expected


def test_speech_rate_is_tuned_and_used_in_later_scripts(session, family):
    now = ist(2026, 12, 25, 10)
    practice = new_call(session, family["amma"], "practice", now)
    run_call(session, practice, now, tools=[ToolCall("set_speech_rate", {"rate": "slower"})])
    assert session.get(ElderPrefs, family["amma"].id).speech_rate == "slower"
    add_reminder(session, family, medicine_id=family["bp"].id)
    scheduler.tick(session, ist(2026, 12, 26, 9))
    assert session.scalar(select(Call).where(Call.purpose == "reminders")).script["speech_rate"] == "slower"


def test_default_speech_rate_for_elders_is_slow(session, family):
    add_reminder(session, family, medicine_id=family["bp"].id)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    assert session.scalar(select(Call).where(Call.purpose == "reminders")).script["speech_rate"] == "slow"


def test_monthly_safety_basics_ride_on_the_first_reminder_call_of_the_month(session, family):
    add_reminder(session, family, medicine_id=family["bp"].id)

    def day_script(day):
        scheduler.tick(session, day)
        call = session.scalars(select(Call).where(Call.purpose == "reminders", Call.status == CallStatus.QUEUED)).first()
        script = call.script
        run_call(session, call, day)
        return script

    first = day_script(ist(2026, 12, 25, 9))
    assert "Never share an OTP" in first["safety_refresh"] and "tell Priya" in first["safety_refresh"]
    assert "safety_refresh" not in day_script(ist(2026, 12, 26, 9))
    assert "safety_refresh" in day_script(ist(2027, 1, 1, 9))


def test_consent_call_endpoint(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/families", json={"name": "Priya", "language": "en-IN"}).json()["id"]
    elder = client.post(f"/v1/families/{fam}/members", json={"role": "elder", "name": "Kamala", "language": "ml-IN", "phone": "+910000000009"}).json()["id"]
    adult = client.post(f"/v1/families/{fam}/members", json={"role": "adult", "name": "Rahul", "language": "hi-IN"}).json()["id"]
    url = f"/v1/families/{fam}/members/{elder}/consent_call"
    first = client.post(url)
    assert first.status_code == 201 and client.post(url).json()["call_id"] == first.json()["call_id"]
    assert client.post(f"/v1/families/{fam}/members/{adult}/consent_call").status_code == 422
    assert client.patch(f"/v1/families/{fam}/members/{elder}", json={"consent_status": "given"}).status_code == 403
    with client.app.state.factory() as s:
        s.get(Member, elder).consent_status = ConsentStatus.GIVEN
        s.commit()
    assert client.post(url).status_code == 409
    assert client.patch(f"/v1/families/{fam}/members/{elder}", json={"consent_status": "declined"}).status_code == 200


def test_consent_call_over_the_simulator_end_to_end(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/families", json={"name": "Priya", "language": "en-IN"}).json()["id"]
    elder = client.post(f"/v1/families/{fam}/members", json={"role": "elder", "name": "Kamala", "language": "ml-IN", "phone": "+910000000009"}).json()["id"]
    client.post(f"/v1/families/{fam}/members/{elder}/consent_call")
    client.post("/v1/tick")
    live = client.get(f"/v1/sim/calls?family_id={fam}").json()
    assert live[0]["purpose"] == "consent"
    tools = [{"name": "consent", "args": {"answer": "yes"}}, {"name": "mood_consent", "args": {"answer": "yes"}}]
    assert client.post(f"/v1/sim/calls/{live[0]['id']}/answer", json={"tools": tools}).json()["status"] == "completed"
    member = next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["id"] == elder)
    assert member["consent_status"] == "given" and member["mood_consent"] is True
