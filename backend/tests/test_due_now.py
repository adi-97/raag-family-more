import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import agent
from app.services.agent import NullCompanion, NullPlanner, ToolCall
from tests.test_agent import FakePlanner


class Voice:
    def __init__(self, answer):
        self.answer, self.seen = answer, []

    def talk(self, system, messages):
        self.seen.append((system, messages))
        return self.answer


@pytest.fixture
def amma(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as client:
        client.post("/v1/clock", json={"at": "2026-12-28T07:00:00+05:30"})
        fam = client.post("/v1/demo/seed").json()["id"]
        client.post("/v1/tick")
        members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
        token = next(m["link_token"] for m in members if m["role"] == "elder")
        yield client, token
    agent.set_companion(NullCompanion())
    agent.set_planner(NullPlanner())


def at(client, when):
    client.post("/v1/clock", json={"at": when})
    client.post("/v1/tick")


def due(client, token):
    return client.get(f"/v1/link/{token}/due").json()


def test_nothing_is_due_before_the_time(amma):
    client, token = amma
    at(client, "2026-12-28T08:30:00+05:30")
    assert all(d["kind"] != "medicine" for d in due(client, token))


def test_at_the_time_sarvam_reminds_her_in_its_own_words(amma):
    client, token = amma
    at(client, "2026-12-28T09:05:00+05:30")
    pill = next(d for d in due(client, token) if d["kind"] == "medicine")
    voice = Voice("அம்மா, காலை சாப்பாட்டுக்கு அப்புறம் BP மாத்திரை போடுற நேரம். போட்டீங்களா?")
    agent.set_companion(voice)
    r = client.post(f"/v1/link/{token}/due/{pill['event_id']}/say", json={"language": "ta-IN"}).json()
    assert r["text"] == voice.answer and pill["title"] in voice.seen[0][0]


def test_without_sarvam_the_fixed_line_reminds_her(amma):
    client, token = amma
    at(client, "2026-12-28T09:05:00+05:30")
    pill = next(d for d in due(client, token) if d["kind"] == "medicine")
    r = client.post(f"/v1/link/{token}/due/{pill['event_id']}/say", json={"language": "ta-IN"}).json()
    assert pill["title"] in r["text"] and "நேரம்" in r["text"]


def test_saying_she_took_it_marks_it_done(amma):
    client, token = amma
    at(client, "2026-12-28T09:05:00+05:30")
    pill = next(d for d in due(client, token) if d["kind"] == "medicine")
    planner = FakePlanner(ToolCall("mark_done", {"event_id": pill["event_id"], "her_words": "மாத்திரை போட்டுட்டேன்"}))
    agent.set_planner(planner)
    r = client.post(f"/v1/link/{token}/chat", json={"text": "ஆமா, மாத்திரை போட்டுட்டேன்", "language": "ta-IN"}).json()
    assert r["done"]["event_id"] == pill["event_id"]
    assert "mark_done" in {t["function"]["name"] for t in planner.seen[0][2]}
    assert all(d["event_id"] != pill["event_id"] for d in due(client, token))
    doses = client.get(f"/v1/link/{token}/doses").json()
    assert next(d for d in doses if d["event_id"] == pill["event_id"])["taken"]


def test_a_made_up_done_is_refused(amma):
    client, token = amma
    at(client, "2026-12-28T09:05:00+05:30")
    pill = next(d for d in due(client, token) if d["kind"] == "medicine")
    agent.set_planner(FakePlanner(ToolCall("mark_done", {"event_id": pill["event_id"], "her_words": "I took it"})))
    r = client.post(f"/v1/link/{token}/chat", json={"text": "இன்னைக்கு மழை வருமா?", "language": "ta-IN"}).json()
    assert "done" not in r
    assert any(d["event_id"] == pill["event_id"] for d in due(client, token))


def test_sneham_knows_her_day_when_chatting(amma):
    client, token = amma
    at(client, "2026-12-28T10:00:00+05:30")
    voice = Voice("இன்னைக்கு ராத்திரி சர்க்கரை மாத்திரை இருக்கு அம்மா.")
    agent.set_companion(voice)
    agent.set_planner(FakePlanner(ToolCall("reply", {"text": "சரி."})))
    client.post(f"/v1/link/{token}/chat", json={"text": "இன்னைக்கு என்ன இருக்கு?", "language": "ta-IN"})
    assert "Her reminders today" in voice.seen[-1][0]
