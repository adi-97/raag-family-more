import base64

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def home(client, at="2026-12-26T08:00:00+05:30"):
    client.post("/v1/clock", json={"at": at})
    fam = client.post("/v1/demo/seed").json()["id"]
    client.post("/v1/tick")
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    amma = next(m for m in members if m["role"] == "elder")
    return fam, members, amma["link_token"]


def test_her_pillbox_lists_todays_doses_and_she_can_tick_one(client):
    fam, _, token = home(client)
    doses = client.get(f"/v1/link/{token}/doses").json()
    assert doses and all(not d["taken"] for d in doses)
    soon = next(d for d in doses if d["can_take"])
    later = next((d for d in doses if not d["can_take"]), None)
    taken = client.post(f"/v1/link/{token}/doses/{soon['event_id']}/taken").json()
    assert taken["taken"] and not taken["can_take"]
    assert client.post(f"/v1/link/{token}/doses/{soon['event_id']}/taken").status_code == 200
    if later:
        assert client.post(f"/v1/link/{token}/doses/{later['event_id']}/taken").status_code == 409
    upcoming = client.get(f"/v1/families/{fam}/dashboard").json()["upcoming"]
    assert next(u for u in upcoming if u["event_id"] == soon["event_id"])["status"] == "done"


def test_another_link_cannot_tick_her_dose(client):
    _, _, token = home(client)
    dose = client.get(f"/v1/link/{token}/doses").json()[0]
    assert client.post(f"/v1/link/not-her-link/doses/{dose['event_id']}/taken").status_code == 404


def test_help_raises_one_urgent_alert_and_says_who_to_call(client):
    fam, members, token = home(client)
    first = client.post(f"/v1/link/{token}/help").json()
    client.post(f"/v1/link/{token}/help")
    priya = next(m for m in members if m["role"] == "me")
    assert first["helper"]["id"] == priya["id"] and first["helper"]["tel"].startswith("tel:") and first["emergency"] == "tel:112"
    alerts = [a for a in client.get(f"/v1/families/{fam}/dashboard").json()["alerts"] if a["kind"] == "help"]
    assert len(alerts) == 1 and alerts[0]["level"] == "urgent" and "Help" in alerts[0]["text"]


def test_family_faces_load_through_her_link(client):
    fam, members, token = home(client)
    priya = next(m for m in members if m["role"] == "me")
    client.put(f"/v1/families/{fam}/members/{priya['id']}/photo", json={"image": PNG})
    contact = next(c for c in client.get(f"/v1/link/{token}").json()["contacts"] if c["id"] == priya["id"])
    assert contact["photo_url"].startswith(f"/v1/link/{token}/photo/{priya['id']}")
    assert client.get(contact["photo_url"]).content.startswith(b"\x89PNG")
    assert client.get(f"/v1/link/not-her-link/photo/{priya['id']}").status_code == 404
