import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import agent
from app.services.agent import NullCompanion


class Hello:
    def __init__(self, answer):
        self.answer, self.seen = answer, []

    def talk(self, system, messages):
        self.seen.append(system)
        return self.answer


@pytest.fixture
def elder(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as client:
        client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = client.post("/v1/demo/seed").json()["id"]
        members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
        token = next(m["link_token"] for m in members if m["role"] == "elder")
        ids = {m["name"]: m["id"] for m in members}
        ids["elder"] = next(m["id"] for m in members if m["role"] == "elder")
        yield client, fam, token, ids
    agent.set_companion(NullCompanion())


def greet(client, token):
    return client.post(f"/v1/link/{token}/greet", json={"language": "ta-IN"}).json()


def move(client, at):
    client.post("/v1/clock", json={"at": at})


def test_sarvam_greets_her_and_asks_how_she_feels(elder):
    client, _, token, _ = elder
    hello = Hello("காலை வணக்கம் அம்மா! இன்னைக்கு எப்படி இருக்கீங்க?")
    agent.set_companion(hello)
    move(client, "2026-12-28T10:00:00+05:30")
    r = greet(client, token)
    assert r["greeting"] == hello.answer and "how she is feeling" in hello.seen[0]


def test_without_sarvam_she_still_gets_a_greeting(elder):
    client, _, token, _ = elder
    move(client, "2026-12-28T10:00:00+05:30")
    assert "எப்படி" in greet(client, token)["greeting"]


def test_new_messages_are_read_after_the_greeting_and_none_means_nothing(elder):
    client, fam, token, ids = elder
    move(client, "2026-12-28T10:00:00+05:30")
    greet(client, token)
    move(client, "2026-12-28T12:00:00+05:30")
    client.post(f"/v1/families/{fam}/postcards", json={"from_member_id": ids["Priya"], "to_member_id": ids["elder"], "text": "Amma, I will come on Sunday."})
    r = greet(client, token)
    assert len(r["messages"]) == 1 and r["reply"].startswith(r["greeting"]) and "செய்தி" in r["reply"]
    move(client, "2026-12-28T15:00:00+05:30")
    quiet = greet(client, token)
    assert quiet["messages"] == [] and quiet["reply"] == quiet["greeting"]


def test_no_second_greeting_while_she_is_chatting(elder):
    client, _, token, _ = elder
    move(client, "2026-12-28T10:00:00+05:30")
    assert greet(client, token)["reply"]
    move(client, "2026-12-28T10:05:00+05:30")
    assert greet(client, token)["reply"] is None
