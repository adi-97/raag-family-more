import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import scheduler
from app.calls.registry import TOOL_HANDLERS, ToolCall
from app.calls.service import new_call
from app.main import create_app
from app.models import Alert, AlertLevel, Call, CallStatus, EventStatus, Expense, Mood, Need, Notification, Reading, ReminderEvent
from tests.conftest import add_reminder, ist
from tests.test_safety import CHECK_IN, run_call


def start_check_in(session, fam, mood_consent=True, day=25):
    fam["amma"].mood_consent = mood_consent
    add_reminder(session, fam, **CHECK_IN)
    scheduler.tick(session, ist(2026, 12, day, 18, 30))
    call = session.scalar(select(Call).where(Call.status == CallStatus.QUEUED))
    return call, session.scalar(select(ReminderEvent).where(ReminderEvent.call_id == call.id))


def tool(event, name, **args):
    return ToolCall(name, args, event.id)


def finish(session, call, event, tools, reply="all fine", minute=40):
    run_call(session, call, ist(2026, 12, 25, 18, minute), replies={event.id: reply} if reply else {}, tools=tools)
    session.refresh(event)


def summary(session, fam):
    note = session.scalar(select(Notification).where(Notification.member_id == fam["priya"].id))
    return note.text if note else None


def test_prompt_lists_the_questions_and_reads_back(session, family):
    call, event = start_check_in(session, family)
    item = call.script["items"][0]
    assert item["kind"] == "check_in" and item["expects_answer"] and item["read_back"]
    assert [q["key"] for q in item["questions"]] == ["sleep", "pain", "mood", "readings", "expenses", "needs"]
    assert "Priya" in item["pass_on"] and "don't tell Priya" in item["pass_on"]


def test_mood_question_is_left_out_without_mood_consent(session, family):
    call, _ = start_check_in(session, family, mood_consent=False)
    assert "mood" not in [q["key"] for q in call.script["items"][0]["questions"]]


def test_tools_store_records_linked_to_the_call(session, family):
    call, event = start_check_in(session, family)
    finish(
        session,
        call,
        event,
        [
            tool(event, "log_mood", score=4, words="cheerful"),
            tool(event, "log_reading", kind="bp", systolic=138, diastolic=88),
            tool(event, "log_reading", kind="sugar", value=126, unit="mg/dL"),
            tool(event, "log_expense", amount_paise=57000, category="Medicine", note="tablets"),
            tool(event, "create_need", text="dosa batter", category="food"),
        ],
    )
    assert event.status == EventStatus.DONE and event.outcome_text == "all fine"
    mood = session.scalar(select(Mood))
    assert (mood.score, mood.words, mood.call_id, mood.member_id) == (4, "cheerful", call.id, family["amma"].id)
    bp, sugar = session.scalars(select(Reading).order_by(Reading.id)).all()
    assert (bp.kind, bp.systolic, bp.diastolic, bp.call_id) == ("bp", 138, 88, call.id)
    assert (sugar.value, sugar.unit) == (126.0, "mg/dL")
    expense = session.scalar(select(Expense))
    assert (expense.amount_paise, expense.category, expense.call_id) == (57000, "medicine", call.id)
    assert session.scalar(select(Need)).call_id == call.id


def test_family_gets_a_three_line_summary_of_shared_items(session, family):
    call, event = start_check_in(session, family)
    finish(
        session,
        call,
        event,
        [
            tool(event, "log_mood", score=4),
            tool(event, "log_reading", kind="bp", systolic=138, diastolic=88),
            tool(event, "log_expense", amount_paise=57000, category="medicine"),
            tool(event, "create_need", text="dosa"),
        ],
    )
    assert summary(session, family).split("\n") == ["Amma: mood 4/5, BP 138/88.", "Spent ₹570 (medicine).", "Needs: dosa."]


def test_hold_back_keeps_items_out_of_the_summary_even_when_said_last(session, family):
    call, event = start_check_in(session, family)
    finish(
        session,
        call,
        event,
        [
            tool(event, "log_mood", score=4),
            tool(event, "log_reading", kind="bp", systolic=150, diastolic=95),
            tool(event, "log_expense", amount_paise=100000, category="gift"),
            tool(event, "create_need", text="a new phone"),
            tool(event, "hold_back", items=["reading", "expense", "need", "bogus"]),
        ],
    )
    assert summary(session, family) == "Amma: mood 4/5."
    assert session.scalar(select(Reading)).shared is False
    assert session.scalar(select(Expense)).shared is False
    need = session.scalar(select(Need))
    assert need.shared is False
    assert session.scalar(select(Alert).where(Alert.kind == "need")) is None


def test_hold_back_everything_sends_no_summary_but_safety_concerns_still_go(session, family):
    call, event = start_check_in(session, family)
    finish(
        session,
        call,
        event,
        [
            tool(event, "hold_back", items=["mood", "reading", "expense", "need"]),
            tool(event, "log_mood", score=3),
            tool(event, "flag_concern", text="my knee hurts a lot"),
        ],
    )
    assert session.scalar(select(Mood)).shared is False
    concern = session.scalar(select(Alert).where(Alert.kind == "concern"))
    assert concern.level == AlertLevel.ACTION and "knee" in concern.text
    assert summary(session, family) == "Amma: mentioned my knee hurts a lot."


@pytest.mark.parametrize(
    "args",
    [
        {"kind": "bp", "systolic": 400, "diastolic": 88},
        {"kind": "bp", "systolic": 138, "diastolic": 10},
        {"kind": "bp", "systolic": 80, "diastolic": 120},
        {"kind": "bp", "systolic": "138", "diastolic": 88},
        {"kind": "bp"},
        {"kind": "sugar", "value": 5},
        {"kind": "weight", "value": 900},
        {"kind": "temperature", "value": 98.6, "unit": "K"},
        {"kind": "pulse", "value": 70},
    ],
)
def test_invalid_readings_are_ignored(session, family, args):
    call, event = start_check_in(session, family)
    finish(session, call, event, [tool(event, "log_reading", **args)])
    assert session.scalars(select(Reading)).all() == []
    assert event.status == EventStatus.DONE


def test_an_unclear_reading_asks_the_family_to_check(session, family):
    call, event = start_check_in(session, family)
    finish(session, call, event, [tool(event, "log_reading", kind="bp", systolic=400, diastolic=88)])
    alert = session.scalar(select(Alert).where(Alert.kind == "reading_unclear"))
    assert alert.level == AlertLevel.INFO and alert.text == "BP reading unclear. Please check with Amma."


def test_valid_temperature_in_fahrenheit_is_kept(session, family):
    call, event = start_check_in(session, family)
    finish(session, call, event, [tool(event, "log_reading", kind="temperature", value=98.6, unit="F")])
    assert session.scalar(select(Reading)).value == 98.6


@pytest.mark.parametrize("args", [{"score": 0}, {"score": 6}, {"score": "4"}, {"score": 2.5}, {}])
def test_invalid_moods_are_ignored(session, family, args):
    call, event = start_check_in(session, family)
    finish(session, call, event, [tool(event, "log_mood", **args)])
    assert session.scalars(select(Mood)).all() == []


@pytest.mark.parametrize("args", [{"amount_paise": -1}, {"amount_paise": "450"}, {"amount_paise": 4.5}, {}])
def test_invalid_expenses_are_ignored(session, family, args):
    call, event = start_check_in(session, family)
    finish(session, call, event, [tool(event, "log_expense", **args)])
    assert session.scalars(select(Expense)).all() == []


def test_numbers_are_never_taken_from_the_transcript(session, family):
    call, event = start_check_in(session, family)
    finish(session, call, event, [], reply="BP 138 by 88, spent 450 on medicine")
    assert session.scalars(select(Reading)).all() == [] and session.scalars(select(Expense)).all() == []
    assert event.status == EventStatus.DONE


def test_silence_marks_the_check_in_missed_as_unclear(session, family):
    call, event = start_check_in(session, family)
    finish(session, call, event, [], reply=None)
    assert event.status == EventStatus.MISSED and event.skip_reason == "unclear"
    assert summary(session, family) is None


def test_mood_is_not_stored_without_consent(session, family):
    call, event = start_check_in(session, family, mood_consent=False)
    finish(session, call, event, [tool(event, "log_mood", score=1)])
    assert session.scalars(select(Mood)).all() == []


def low_mood_call(session, fam, day, score):
    call = new_call(session, fam["amma"], "reminders", ist(2026, 12, day, 18, 30))
    TOOL_HANDLERS["log_mood"](session, call, None, {"score": score}, ist(2026, 12, day, 18, 35))
    return call


def low_mood_alerts(session):
    return session.scalars(select(Alert).where(Alert.kind == "low_mood")).all()


def test_three_low_days_in_a_row_nudge_the_family_once_a_week(session, family):
    family["amma"].mood_consent = True
    low_mood_call(session, family, 23, 2)
    low_mood_call(session, family, 24, 1)
    assert low_mood_alerts(session) == []
    low_mood_call(session, family, 25, 2)
    alert = low_mood_alerts(session)[0]
    assert alert.level == AlertLevel.ACTION
    assert alert.text == "Amma has sounded low this week. A call or visit might mean a lot."
    low_mood_call(session, family, 25, 1)
    assert len(low_mood_alerts(session)) == 1


def test_a_better_day_or_a_gap_breaks_the_run(session, family):
    family["amma"].mood_consent = True
    for day, score in ((22, 2), (23, 4), (24, 2), (25, 2)):
        low_mood_call(session, family, day, score)
    assert low_mood_alerts(session) == []
    for day, score in ((20, 1), (22, 1), (23, 1)):
        low_mood_call(session, family, day, score)
    assert low_mood_alerts(session) == []


def test_no_mood_nudge_without_consent(session, family):
    for day in (23, 24, 25):
        low_mood_call(session, family, day, 1)
    assert session.scalars(select(Mood)).all() == [] and low_mood_alerts(session) == []


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)) as c:
        client = c
        client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        yield client


def new_family(client):
    fam = client.post("/v1/families", json={"name": "Priya", "language": "en-IN"}).json()["id"]
    elder = client.post(f"/v1/families/{fam}/members", json={"role": "elder", "name": "Kamala", "language": "ml-IN"}).json()["id"]
    return fam, elder


def test_expenses_api_totals_by_month_and_category(client):
    fam, elder = new_family(client)
    url = f"/v1/families/{fam}/expenses"
    for amount, category in ((45000, "Medicine"), (12000, "groceries"), (5000, "medicine")):
        r = client.post(url, json={"member_id": elder, "amount_paise": amount, "category": category, "note": "x"})
        assert r.status_code == 201
    client.post("/v1/clock", json={"at": "2027-01-05T10:00:00+05:30"})
    client.post(url, json={"member_id": elder, "amount_paise": 7000})
    december = client.get(url, params={"month": "2026-12"}).json()
    assert december["total_paise"] == 62000
    assert december["by_category"] == {"medicine": 50000, "groceries": 12000}
    assert len(december["items"]) == 3
    january = client.get(url).json()
    assert january["month"] == "2027-01" and january["total_paise"] == 7000 and january["by_category"] == {"other": 7000}


def test_expenses_api_validation(client):
    fam, elder = new_family(client)
    url = f"/v1/families/{fam}/expenses"
    assert client.get(url, params={"month": "2026-13"}).status_code == 422
    assert client.post(url, json={"member_id": elder, "amount_paise": -5}).status_code == 422
    assert client.post(url, json={"member_id": 9999, "amount_paise": 5}).status_code == 404
    assert client.get("/v1/families/9999/expenses").status_code == 404
    owner = client.get(f"/v1/families/{fam}/dashboard").json()["members"][0]["id"]
    kid = client.post(
        f"/v1/families/{fam}/members",
        json={"role": "child", "name": "Kavya", "language": "en-IN", "birth_date": "2025-06-01", "parent_id": owner, "parent_consent": True},
    ).json()["id"]
    assert client.post(url, json={"member_id": kid, "amount_paise": 5}).status_code == 422


def seeded(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    dash = client.get(f"/v1/families/{fam}/dashboard").json()
    return fam, next(m["id"] for m in dash["members"] if m["role"] == "elder"), dash


def test_demo_has_a_check_in_reminder_and_past_care_data(client):
    fam, amma, dash = seeded(client)
    assert any(u["kind"] == "check_in" and u["channel"] == "call" for u in dash["upcoming"])
    care = dash["care"][0]
    assert care["member_id"] == amma and care["expenses_month_paise"] > 0
    assert {r["kind"] for r in care["readings"]} == {"bp", "sugar"} and len(care["mood_trend"]) == 3
    month = client.get(f"/v1/families/{fam}/expenses").json()
    assert month["total_paise"] == care["expenses_month_paise"]


def test_health_endpoint_hides_moods_without_consent(client):
    fam, amma, _ = seeded(client)
    health = client.get(f"/v1/families/{fam}/health", params={"member_id": amma}).json()
    assert health["mood_enabled"] and len(health["moods"]) == 3 and {"BP 138/88", "BP 142/90"} <= {r["label"] for r in health["readings"]}
    client.patch(f"/v1/families/{fam}/members/{amma}", json={"mood_consent": False})
    health = client.get(f"/v1/families/{fam}/health", params={"member_id": amma}).json()
    assert health["moods"] == [] and health["mood_enabled"] is False
    dash = client.get(f"/v1/families/{fam}/dashboard").json()
    assert dash["care"][0]["mood_trend"] is None


def test_health_reports_the_last_check_in(client):
    fam, amma, _ = seeded(client)
    client.post("/v1/clock", json={"at": "2026-12-25T18:30:00+05:30"})
    client.post("/v1/tick")
    live = [c for c in client.get(f"/v1/sim/calls?family_id={fam}").json() if c["script"]["items"][0]["kind"] == "check_in"]
    event_id = live[0]["script"]["items"][0]["event_id"]
    body = {
        "replies": {str(event_id): "slept well"},
        "tools": [{"name": "log_reading", "args": {"kind": "bp", "systolic": 131, "diastolic": 84}, "event_id": event_id}],
    }
    client.post(f"/v1/sim/calls/{live[0]['id']}/answer", json=body)
    health = client.get(f"/v1/families/{fam}/health", params={"member_id": amma}).json()
    assert health["last_check_in"]["status"] == "done"
    assert health["readings"][0]["label"] == "BP 131/84"
