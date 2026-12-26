import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def set_clock(client, iso):
    client.post("/v1/clock", json={"at": iso})


def new_family(client):
    fam = client.post("/v1/families", json={"name": "Priya", "language": "en-IN"}).json()["id"]
    owner = client.get(f"/v1/families/{fam}/dashboard").json()["members"][0]["id"]
    return fam, owner


def add_child(client, fam, owner, name="Kavya", birth="2025-06-01"):
    return client.post(
        f"/v1/families/{fam}/members",
        json={"role": "child", "name": name, "language": "en-IN", "birth_date": birth, "parent_id": owner, "parent_consent": True},
    )


def test_demo_flow_medicine_call_end_to_end(client):
    set_clock(client, "2026-12-25T08:55:00+05:30")
    fam = client.post("/v1/demo/seed").json()["id"]
    client.post("/v1/tick")
    set_clock(client, "2026-12-25T09:00:00+05:30")
    client.post("/v1/tick")
    calls = client.get(f"/v1/sim/calls?family_id={fam}").json()
    assert len(calls) == 1
    script = calls[0]["script"]
    assert script["family_message"]["text"] == "Arjun says: Paati, medicine time! Love you!"
    assert script["language"] == "ta-IN"
    event_id = script["items"][0]["event_id"]
    r = client.post(f"/v1/sim/calls/{calls[0]['id']}/answer", json={"replies": {str(event_id): "seri, eduthutten"}})
    assert r.json()["status"] == "completed"
    dash = client.get(f"/v1/families/{fam}/dashboard").json()
    assert next(u for u in dash["upcoming"] if u["event_id"] == event_id)["status"] == "done"


def test_child_needs_parent_consent(client):
    fam, owner = new_family(client)
    r = client.post(f"/v1/families/{fam}/members", json={"role": "child", "name": "Kavya", "language": "en-IN", "birth_date": "2025-06-01"})
    assert r.status_code == 422
    r = add_child(client, fam, owner)
    assert r.status_code == 201 and r.json()["age_band"] == "baby"


def test_only_supported_languages(client):
    r = client.post("/v1/families", json={"name": "Priya", "language": "ur-IN"})
    assert r.status_code == 422


def test_reminder_to_a_child_is_refused(client):
    fam, owner = new_family(client)
    kid = add_child(client, fam, owner, "Arjun", "2017-06-01").json()["id"]
    r = client.post(
        f"/v1/families/{fam}/reminders",
        json={"for_member_id": kid, "reminded_member_id": kid, "kind": "school", "title": "x", "channel": "notification", "schedule": {"type": "daily", "times": ["08:00"]}},
    )
    assert r.status_code == 422


def test_delete_family_purges_everything(client):
    set_clock(client, "2026-12-25T09:00:00+05:30")
    fam = client.post("/v1/demo/seed").json()["id"]
    client.post("/v1/tick")
    assert client.delete(f"/v1/families/{fam}").status_code == 204
    assert client.get(f"/v1/families/{fam}/dashboard").status_code == 404


def test_web_pages_are_served(client):
    assert "js/home.js" in client.get("/").text
    assert client.get("/static/manifest.webmanifest").status_code == 200
    assert "elder.js" in client.get("/elder").text
    assert "elder.js" in client.get("/link/abc").text
    assert "family/app.js" in client.get("/family").text
    assert "family/app.js" in client.get("/family/bills").text
    assert client.get("/static/js/lib.js").status_code == 200


def test_grandkids_message_opens_every_medicine_call(client):
    set_clock(client, "2026-12-25T08:00:00+05:30")
    fam, owner = new_family(client)
    amma = client.post(f"/v1/families/{fam}/members", json={"role": "elder", "name": "Kamala", "language": "ta-IN", "phone": "+91 98400 12345"}).json()["id"]
    client.post(f"/v1/families/{fam}/members/{amma}/consent_call")
    client.post("/v1/tick")
    consent = client.get(f"/v1/sim/calls?family_id={fam}").json()[0]["id"]
    client.post(f"/v1/sim/calls/{consent}/answer", json={"tools": [{"name": "consent", "args": {"answer": "yes"}}]})
    client.post(f"/v1/families/{fam}/medicines", json={"member_id": amma, "name": "BP tablet", "times": ["09:00"]})
    kid = add_child(client, fam, owner, "Arjun", "2017-06-01").json()["id"]
    client.post(f"/v1/families/{fam}/clips", json={"recorded_by_id": kid, "text": "Paati, medicine time!"})
    client.post(f"/v1/families/{fam}/medicines", json={"member_id": amma, "name": "Sugar tablet", "times": ["09:00"]})
    client.post("/v1/tick")
    set_clock(client, "2026-12-25T09:00:00+05:30")
    client.post("/v1/tick")
    calls = client.get(f"/v1/sim/calls?family_id={fam}").json()
    reminder = next(c for c in calls if c["purpose"] == "reminders")
    assert reminder["script"]["family_message"]["text"] == "Arjun says: Paati, medicine time!"
    assert client.post(f"/v1/families/{fam}/clips", json={"recorded_by_id": kid, "purpose": "other", "text": "x"}).status_code == 422


def test_doses_planned_before_consent_come_back_once_she_agrees(client):
    set_clock(client, "2026-12-25T10:00:00+05:30")
    fam, owner = new_family(client)
    amma = client.post(f"/v1/families/{fam}/members", json={"role": "elder", "name": "Kamala", "language": "ta-IN", "phone": "+91 98400 12345"}).json()["id"]
    client.post(f"/v1/families/{fam}/medicines", json={"member_id": amma, "name": "BP tablet", "times": ["09:00"]})
    client.post("/v1/tick")
    statuses = lambda: {u["status"] for u in client.get(f"/v1/families/{fam}/dashboard").json()["upcoming"]}
    assert "skipped" in statuses()
    client.post(f"/v1/families/{fam}/members/{amma}/consent_call")
    client.post("/v1/tick")
    consent = client.get(f"/v1/sim/calls?family_id={fam}").json()[0]["id"]
    client.post(f"/v1/sim/calls/{consent}/answer", json={"tools": [{"name": "consent", "args": {"answer": "yes"}}]})
    assert "skipped" not in statuses()
