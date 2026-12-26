import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import app_call


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def ring_amma(client, ring_app=True):
    client.post("/v1/clock", json={"at": "2026-12-25T08:55:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    amma = next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["role"] == "elder")
    client.put(f"/v1/families/{fam}/settings", json={"elders": {str(amma["id"]): {"ring_app": ring_app}}})
    client.post("/v1/tick")
    client.post("/v1/clock", json={"at": "2026-12-25T09:00:00+05:30"})
    client.post("/v1/tick")
    return fam, amma


def token_of(client, fam, amma_id):
    return next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["id"] == amma_id)["link_token"]


def test_call_rings_on_her_page_and_she_answers(client):
    fam, amma = ring_amma(client)
    token = token_of(client, fam, amma["id"])
    assert client.get(f"/v1/sim/calls?family_id={fam}").json() == []
    call = client.get(f"/v1/link/{token}/call").json()["call"]
    assert call and not call["answered"]
    medicine = next(s for s in call["steps"] if s["kind"] == "reply")
    assert client.post(f"/v1/link/{token}/call/{call['id']}/reply", json={"i": medicine["i"], "text": "aama"}).status_code == 409
    assert client.post(f"/v1/link/{token}/call/{call['id']}/answer").json()["answered"]
    assert client.post(f"/v1/link/{token}/call/{call['id']}/reply", json={"i": medicine["i"], "text": "seri, eduthutten"}).json()["understood"]
    assert client.post(f"/v1/link/{token}/call/{call['id']}/end").json()["status"] == "completed"
    dash = client.get(f"/v1/families/{fam}/dashboard").json()
    assert next(u for u in dash["upcoming"] if u["event_id"] == medicine["key"])["status"] == "done"
    assert client.get(f"/v1/link/{token}/call").json()["call"] is None


def test_without_the_setting_calls_stay_in_the_simulator(client):
    fam, amma = ring_amma(client, ring_app=False)
    token = token_of(client, fam, amma["id"])
    assert client.get(f"/v1/link/{token}/call").json()["call"] is None
    assert len(client.get(f"/v1/sim/calls?family_id={fam}").json()) == 1


def test_hanging_up_without_answering_counts_as_no_answer(client):
    fam, amma = ring_amma(client)
    token = token_of(client, fam, amma["id"])
    call = client.get(f"/v1/link/{token}/call").json()["call"]
    assert client.post(f"/v1/link/{token}/call/{call['id']}/end").json()["status"] == "no_answer"


def test_unanswered_ring_times_out(client):
    fam, amma = ring_amma(client)
    token = token_of(client, fam, amma["id"])
    call_id = client.get(f"/v1/link/{token}/call").json()["call"]["id"]
    client.post("/v1/clock", json={"at": "2026-12-25T09:01:00+05:30"})
    client.post("/v1/tick")
    assert client.get(f"/v1/link/{token}/call").json()["call"]["id"] == call_id
    client.post("/v1/clock", json={"at": "2026-12-25T09:05:00+05:30"})
    client.post("/v1/tick")
    assert client.get(f"/v1/link/{token}/call").json()["call"] is None


def test_another_token_cannot_touch_the_call(client):
    fam, amma = ring_amma(client)
    token = token_of(client, fam, amma["id"])
    call_id = client.get(f"/v1/link/{token}/call").json()["call"]["id"]
    assert client.post(f"/v1/link/not-a-token/call/{call_id}/answer").status_code == 404


def test_consent_steps_become_yes_no_choices():
    script = {
        "greeting": "Hello",
        "lines": ["One", "Two"],
        "items": [{"key": "consent", "tool": "consent", "answers": ["yes", "no"], "prompt": "Okay?", "expects_answer": True}],
        "closing": "Bye",
    }
    found = app_call.steps(script)
    assert [s["kind"] for s in found] == ["say", "say", "say", "choice", "say"]
    choice = found[3]
    assert app_call.choice_of(choice, "yes") == "yes"
    assert app_call.choice_of(choice, "no thank you") == "no"


def test_an_answered_call_left_open_is_closed_with_what_she_said(client):
    fam, amma = ring_amma(client)
    token = token_of(client, fam, amma["id"])
    call = client.get(f"/v1/link/{token}/call").json()["call"]
    medicine = next(s for s in call["steps"] if s["kind"] == "reply")
    client.post(f"/v1/link/{token}/call/{call['id']}/answer")
    client.post(f"/v1/link/{token}/call/{call['id']}/reply", json={"i": medicine["i"], "text": "seri, eduthutten"})
    client.post("/v1/clock", json={"at": "2026-12-25T09:20:00+05:30"})
    client.post("/v1/tick")
    assert client.get(f"/v1/link/{token}/call").json()["call"] is None
    dash = client.get(f"/v1/families/{fam}/dashboard").json()
    assert next(u for u in dash["upcoming"] if u["event_id"] == medicine["key"])["status"] == "done"
