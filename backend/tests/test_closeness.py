from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import scheduler
from app.calls.registry import CallResult, ToolCall, run_tools
from app.calls.service import new_call
from app.main import create_app
from app.models import Alert, Member, Notification, Postcard, Role, Story, TranslationStatus
from app.providers import SimulatorProvider
from app.services import closeness
from app.services.lines import line
from app.services.translation import NullTranslator, set_translator
from app.worker import run_jobs
from tests.conftest import ist


class UpperTranslator:
    def translate(self, text, source, target):
        return text.upper()


@pytest.fixture(autouse=True)
def null_translator():
    set_translator(NullTranslator())
    yield
    set_translator(NullTranslator())


@pytest.fixture
def circle(session, family):
    fam = family["family"]
    rahul = Member(family_id=fam.id, role=Role.ADULT, name="Rahul", language="hi-IN", phone="+919800000003")
    kavya = Member(family_id=fam.id, role=Role.CHILD, name="Kavya", language="en-IN", birth_date=date(2025, 6, 1))
    session.add_all([rahul, kavya])
    session.flush()
    family["amma"].link_token = "tok-amma"
    session.commit()
    return {**family, "rahul": rahul, "kavya": kavya}


def test_conversation_logging_and_days_since(session, circle):
    now = ist(2026, 12, 25, 10)
    assert closeness.closeness_section(session, circle["family"].id, now)[0]["last_real_conversation_days"] is None
    closeness.log_conversation(session, circle["amma"], circle["priya"], "call", now - timedelta(days=3))
    closeness.log_conversation(session, circle["amma"], circle["rahul"], "video", now - timedelta(days=1))
    summary = closeness.closeness_section(session, circle["family"].id, now)[0]
    assert summary["last_real_conversation_days"] == 1 and summary["last_with"] == "Rahul"


def test_conversation_with_a_child_is_refused(session, circle):
    with pytest.raises(closeness.ClosenessError):
        closeness.log_conversation(session, circle["amma"], circle["kavya"], "call", ist(2026, 12, 25))


def test_weekly_nudge_is_warm_and_once_per_week(session, circle):
    amma, now = circle["amma"], ist(2026, 12, 25, 10)
    closeness.log_conversation(session, amma, circle["priya"], "call", now - timedelta(days=8))
    session.add(Story(family_id=amma.family_id, elder_id=amma.id, kind="story", question="How did you celebrate Sankranti?", text="x", language="ml-IN", created_at=now))
    session.commit()
    closeness.weekly_nudge(session, now)
    closeness.weekly_nudge(session, now + timedelta(hours=3))
    alerts = session.scalars(select(Alert).where(Alert.kind == "call_nudge")).all()
    assert len(alerts) == 1 and alerts[0].level == "info"
    assert alerts[0].text.startswith("Amma would love to hear from you.") and "Sankranti" in alerts[0].text
    assert "haven't" not in alerts[0].text
    closeness.weekly_nudge(session, now + timedelta(days=7))
    assert len(session.scalars(select(Alert).where(Alert.kind == "call_nudge")).all()) == 2


def test_no_nudge_after_a_recent_conversation(session, circle):
    now = ist(2026, 12, 25, 10)
    closeness.log_conversation(session, circle["amma"], circle["priya"], "call", now - timedelta(days=5))
    closeness.weekly_nudge(session, now)
    assert session.scalars(select(Alert).where(Alert.kind == "call_nudge")).all() == []


def test_nudge_when_never_called_since_added(session, circle):
    amma = circle["amma"]
    amma.created_at = ist(2026, 12, 10)
    session.commit()
    closeness.weekly_nudge(session, ist(2026, 12, 25, 10))
    assert len(session.scalars(select(Alert).where(Alert.kind == "call_nudge")).all()) == 1


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def seeded(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()
    dash = client.get(f"/v1/families/{fam['id']}/dashboard").json()
    members = {m["name"]: m for m in dash["members"]}
    return fam["id"], fam["elder_link"].rsplit("/", 1)[1], members


def test_conversation_endpoint_and_dashboard_section(client):
    fam, token, members = seeded(client)
    before = client.get(f"/v1/families/{fam}/dashboard").json()["closeness"][0]
    assert before["last_real_conversation_days"] == 5 and before["last_with"] == "Priya"
    r = client.post(f"/v1/families/{fam}/conversations", json={"elder_id": members["Kamala"]["id"], "with_member_id": members["Rahul"]["id"], "kind": "video"})
    assert r.status_code == 201
    after = client.get(f"/v1/families/{fam}/dashboard").json()["closeness"][0]
    assert after["last_real_conversation_days"] == 0 and after["last_with"] == "Rahul"
    assert client.post(f"/v1/families/{fam}/conversations", json={"elder_id": members["Kamala"]["id"], "with_member_id": members["Arjun"]["id"], "kind": "call"}).status_code == 422


def test_elder_call_logs_conversation_and_refuses_children_and_strangers(client):
    fam, token, members = seeded(client)
    r = client.post(f"/v1/link/{token}/call", json={"member_id": members["Priya"]["id"]})
    assert r.status_code == 200 and r.json() == {"tel": "tel:+910000000001"}
    assert client.post(f"/v1/link/{token}/call", json={"member_id": members["Arjun"]["id"]}).status_code == 422
    other, _ = other_family(client)
    assert client.post(f"/v1/link/{token}/call", json={"member_id": other}).status_code == 404
    days = client.get(f"/v1/families/{fam}/dashboard").json()["closeness"][0]
    assert days["last_real_conversation_days"] == 0 and days["last_with"] == "Priya"
    contacts = client.get(f"/v1/link/{token}/contacts").json()
    assert [c["name"] for c in contacts] == ["Priya", "Rahul"]


def other_family(client):
    fam = client.post("/v1/families", json={"name": "Stranger", "language": "en-IN", "phone": "+911111111111"}).json()["id"]
    owner = client.get(f"/v1/families/{fam}/dashboard").json()["members"][0]["id"]
    return owner, fam


@pytest.mark.parametrize(
    "text,name",
    [
        ("I want to call Priya", "Priya"),
        ("Rahul se baat karni hai", "Rahul"),
        ("Priya ku phone pannu", "Priya"),
        ("Rahulinu vilikku", "Rahul"),
        ("PRIYA ko phone karo", "Priya"),
    ],
)
def test_chat_calls_the_named_member(client, text, name):
    fam, token, members = seeded(client)
    reply = client.post(f"/v1/link/{token}/chat", json={"text": text}).json()
    assert reply["reply"] == line("calling", "ta-IN", name=name)
    assert reply["action"]["call"] == members[name]["id"] and reply["action"]["tel"] == f"tel:{members[name]['phone']}"
    assert client.get(f"/v1/families/{fam}/dashboard").json()["closeness"][0]["last_with"] == name


def test_chat_unclear_falls_back_to_choices(client):
    _, token, _ = seeded(client)
    for text in ("hello", "phone karo", "mol ne vilikku", "beta"):
        reply = client.post(f"/v1/link/{token}/chat", json={"text": text}).json()
        assert reply["reply"] == line("who_to_call", "ta-IN") and "action" not in reply
        assert [c["name"] for c in reply["choices"]] == ["Priya", "Rahul"]


def test_chat_relation_word_with_a_single_contact(session, circle):
    circle["rahul"].phone = None
    session.commit()
    for text, language in (("beta ko phone karo", "hi-IN"), ("monu vilikku", "ml-IN"), ("ponnu koopidu", "ta-IN")):
        reply = closeness.chat_reply(session, _elder(circle, language), text, ist(2026, 12, 25))
        assert reply["reply"] == line("calling", language, name="Priya")


def _elder(circle, language):
    circle["amma"].language = language
    return circle["amma"]


def test_postcard_translation_statuses(session, circle):
    now, priya, amma = ist(2026, 12, 25, 10), circle["priya"], circle["amma"]
    pending = closeness.send_postcard(session, priya, amma, "Hello Amma", now)
    assert (pending.translation_status, pending.translated_text, pending.original_text) == (TranslationStatus.PENDING, None, "Hello Amma")
    circle["rahul"].language = "en-IN"
    same = closeness.send_postcard(session, circle["rahul"], priya, "Hi", now)
    assert same.translation_status == TranslationStatus.NOT_NEEDED
    set_translator(UpperTranslator())
    done = closeness.send_postcard(session, priya, amma, "Hello Amma", now)
    assert (done.translation_status, done.translated_text, done.original_text) == (TranslationStatus.DONE, "HELLO AMMA", "Hello Amma")


def test_postcard_to_a_child_is_refused_and_child_sender_needs_a_parent(session, circle):
    now = ist(2026, 12, 25, 10)
    with pytest.raises(closeness.ClosenessError):
        closeness.send_postcard(session, circle["priya"], circle["arjun"], "x", now)
    with pytest.raises(closeness.ClosenessError):
        closeness.send_postcard(session, circle["arjun"], circle["amma"], "x", now)
    with pytest.raises(closeness.ClosenessError):
        closeness.send_postcard(session, circle["arjun"], circle["amma"], "x", now, recorded_by=circle["amma"])
    card = closeness.send_postcard(session, circle["arjun"], circle["amma"], "Ammamma, hello", now, recorded_by=circle["priya"])
    assert card.from_member_id == circle["arjun"].id


def test_postcard_for_elder_is_announced_on_next_call_once(session, circle):
    now, amma = ist(2026, 12, 25, 10), circle["amma"]
    closeness.send_postcard(session, circle["arjun"], amma, "I won the quiz", now, recorded_by=circle["priya"])
    call = new_call(session, amma, "reminders", ist(2026, 12, 25, 11))
    script = {}
    closeness.announce_postcards(session, call, script)
    assert script["postcards"][0]["text"] == "You have a message from Arjun. I won the quiz"
    again = {}
    closeness.announce_postcards(session, call, again)
    assert again == {}
    assert session.scalar(select(Postcard)).delivered_at == call.scheduled_for


def test_postcard_for_adult_becomes_a_notification(session, circle):
    closeness.send_postcard(session, circle["amma"], circle["priya"], "Come soon", ist(2026, 12, 25, 10))
    note = session.scalar(select(Notification).where(Notification.member_id == circle["priya"].id))
    assert note.text == "Amma sent you a message: Come soon"


def test_postcard_endpoints_and_link_page(client):
    fam, token, members = seeded(client)
    r = client.post(
        f"/v1/families/{fam}/postcards",
        json={"from_member_id": members["Kavya"]["id"], "to_member_id": members["Kamala"]["id"], "text": "Ammamma!", "recorded_by_id": members["Priya"]["id"]},
    )
    assert r.status_code == 201 and r.json()["translation_status"] == "pending"
    assert client.post(f"/v1/families/{fam}/postcards", json={"from_member_id": members["Priya"]["id"], "to_member_id": members["Arjun"]["id"], "text": "x"}).status_code == 422
    cards = client.get(f"/v1/link/{token}/postcards").json()
    assert len(cards) == 2 and {c["from"] for c in cards} == {"Arjun", "Kavya"}
    heard = client.post(f"/v1/link/{token}/postcards/{cards[0]['id']}/heard").json()
    assert heard["heard_at_ist"] and heard["delivered_at_ist"]
    other, other_fam = other_family(client)
    assert client.post(f"/v1/link/{token}/postcards/9999/heard").status_code == 404


def test_send_postcard_tool_from_an_elder_call(session, circle):
    now = ist(2026, 12, 25, 10)
    call = new_call(session, circle["amma"], "reminders", now)
    tools = [ToolCall("send_postcard", {"to_member_id": circle["priya"].id, "text": "Tell Arjun well done"}), ToolCall("send_postcard", {"to_member_id": circle["arjun"].id, "text": "no"})]
    run_tools(session, call, None, CallResult("answered", tools=tools), now)
    cards = session.scalars(select(Postcard)).all()
    assert len(cards) == 1 and cards[0].from_member_id == circle["amma"].id and cards[0].call_id == call.id


def test_bedtime_story_notifies_the_parent_at_8_30_pm(session, circle):
    now, amma = ist(2026, 12, 25, 10), circle["amma"]
    call = new_call(session, amma, "reminders", now)
    tool = ToolCall("save_story", {"text": "Once there was an elephant", "kind": "bedtime", "for_child_id": circle["kavya"].id})
    run_tools(session, call, None, CallResult("answered", tools=[tool]), now)
    session.commit()
    story = session.scalar(select(Story))
    assert story.kind == "bedtime" and story.for_child_id == circle["kavya"].id and story.call_id == call.id
    scheduler.tick(session, ist(2026, 12, 25, 20, 29))
    scheduler.tick(session, ist(2026, 12, 25, 20, 30))
    run_jobs(session, ist(2026, 12, 25, 20, 30), SimulatorProvider(), "t")
    notes = session.scalars(select(Notification).where(Notification.member_id == circle["priya"].id)).all()
    assert [n.text for n in notes] == ["Ammamma recorded a story for Kavya tonight."]
    assert notes[0].created_at == ist(2026, 12, 25, 20, 30)


def test_late_bedtime_story_notifies_immediately(session, circle):
    now = ist(2026, 12, 25, 21, 15)
    closeness.save_story(session, circle["amma"], "A tale", "bedtime", now, circle["kavya"].id)
    note = session.scalar(select(Notification))
    assert note.member_id == circle["priya"].id and note.created_at == now


def test_plain_story_raises_an_info_alert_and_can_be_played(client):
    fam, token, members = seeded(client)
    stories = client.get(f"/v1/families/{fam}/stories").json()
    assert stories[0]["kind"] == "bedtime" and stories[0]["for_child"] == "Kavya" and stories[0]["played_at_ist"] is None
    assert client.post(f"/v1/families/{fam}/stories/{stories[0]['id']}/played").json()["played_at_ist"]
    assert client.post(f"/v1/families/{fam}/stories/999/played").status_code == 404


def test_save_story_kinds_are_validated(session, circle):
    now = ist(2026, 12, 25, 10)
    with pytest.raises(closeness.ClosenessError):
        closeness.save_story(session, circle["amma"], "t", "bedtime", now)
    with pytest.raises(closeness.ClosenessError):
        closeness.save_story(session, circle["amma"], "t", "song", now)
    story = closeness.save_story(session, circle["amma"], "My childhood", "story", now, question="Tell me about school")
    alert = session.scalar(select(Alert).where(Alert.kind == "story"))
    assert alert.level == "info" and "My childhood" in alert.text and story.translation_status == TranslationStatus.PENDING
