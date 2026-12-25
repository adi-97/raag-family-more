import pytest
from fastapi.testclient import TestClient

from app.main import create_app

NOW = "2026-12-25T08:00:00+05:30"


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": NOW})
    return client.post("/v1/demo/seed").json()["id"]


def reminders(client, fam):
    return client.get(f"/v1/families/{fam}/reminders").json()


def medicine_reminder(client, fam):
    return next(r for r in reminders(client, fam) if r["medicine_id"])


def upcoming_for(client, fam, title):
    return [u for u in client.get(f"/v1/families/{fam}/dashboard").json()["upcoming"] if u["title"] == title]


def test_list_has_categories_and_next_time(client, fam):
    rows = reminders(client, fam)
    assert rows
    med = medicine_reminder(client, fam)
    assert med["category"] == "health" and med["next_at_ist"]
    assert [(r["category"], r["title"]) for r in rows] == sorted((r["category"], r["title"]) for r in rows)
    assert {"id", "kind", "title", "for_member_id", "reminded_member_id", "channel", "schedule", "amount_paise", "done_rule", "active"} <= set(med)


def test_patch_schedule_moves_upcoming_without_tick(client, fam):
    med = medicine_reminder(client, fam)
    before = {u["at_ist"] for u in upcoming_for(client, fam, med["title"])}
    assert before
    r = client.patch(f"/v1/families/{fam}/reminders/{med['id']}", json={"schedule": {"type": "daily", "times": ["21:30"]}})
    assert r.status_code == 200 and r.json()["schedule"]["times"] == ["21:30"]
    after = upcoming_for(client, fam, med["title"])
    assert after and all("T21:30" in u["at_ist"] for u in after)
    assert r.json()["next_at_ist"].startswith("2026-12-25T21:30")


def test_pause_and_resume(client, fam):
    med = medicine_reminder(client, fam)
    url = f"/v1/families/{fam}/reminders/{med['id']}"
    r = client.patch(url, json={"active": False})
    assert r.json()["active"] is False and r.json()["next_at_ist"] is None
    assert upcoming_for(client, fam, med["title"]) == []
    r = client.patch(url, json={"active": True})
    assert r.json()["next_at_ist"]
    assert upcoming_for(client, fam, med["title"])


def test_delete_hides_reminder_and_medicine_stays_listed_inactive(client, fam):
    med = medicine_reminder(client, fam)
    assert client.delete(f"/v1/families/{fam}/reminders/{med['id']}").status_code == 204
    assert all(r["id"] != med["id"] for r in reminders(client, fam))
    assert client.patch(f"/v1/families/{fam}/reminders/{med['id']}", json={"active": True}).status_code == 404
    medicines = client.get(f"/v1/families/{fam}/medicines").json()
    assert next(m for m in medicines if m["id"] == med["medicine_id"])["active"] is False
    assert client.delete(f"/v1/families/{fam}").status_code == 204


def test_bad_schedule_is_422(client, fam):
    med = medicine_reminder(client, fam)
    r = client.patch(f"/v1/families/{fam}/reminders/{med['id']}", json={"schedule": {"type": "nonsense"}})
    assert r.status_code == 422
    assert medicine_reminder(client, fam)["schedule"] == med["schedule"]
    r = client.patch(f"/v1/families/{fam}/reminders/{med['id']}", json={"reminded_member_id": 99999})
    assert r.status_code == 404


def test_medicine_patch_times_changes_reminder_and_calls(client, fam):
    client.post("/v1/tick")
    med = medicine_reminder(client, fam)
    listed = client.get(f"/v1/families/{fam}/medicines?member_id={med['for_member_id']}").json()
    item = next(m for m in listed if m["id"] == med["medicine_id"])
    assert item["reminder_id"] == med["id"] and item["times"] == med["schedule"]["times"]
    r = client.patch(f"/v1/families/{fam}/medicines/{item['id']}", json={"times": ["19:45"], "name": "Renamed"})
    assert r.status_code == 200 and r.json()["times"] == ["19:45"] and r.json()["name"] == "Renamed"
    updated = medicine_reminder(client, fam)
    assert updated["schedule"]["times"] == ["19:45"] and updated["title"] == "Renamed"
    client.post("/v1/tick")
    assert client.get(f"/v1/sim/calls?family_id={fam}").json() == []
    client.post("/v1/clock", json={"at": "2026-12-25T19:45:00+05:30"})
    client.post("/v1/tick")
    calls = client.get(f"/v1/sim/calls?family_id={fam}").json()
    assert any(c["member_id"] == med["for_member_id"] for c in calls)
    assert any("Renamed" in str(i) for c in calls for i in c["script"]["items"])
    assert client.patch(f"/v1/families/{fam}/medicines/{item['id']}", json={"times": ["25:99"]}).status_code == 422
    assert client.patch(f"/v1/families/{fam}/medicines/{item['id']}", json={"times": []}).status_code == 422


def test_medicine_delete(client, fam):
    med = medicine_reminder(client, fam)
    assert client.delete(f"/v1/families/{fam}/medicines/{med['medicine_id']}").status_code == 204
    assert all(r["id"] != med["id"] for r in reminders(client, fam))
    item = next(m for m in client.get(f"/v1/families/{fam}/medicines").json() if m["id"] == med["medicine_id"])
    assert item["active"] is False and item["reminder_id"] is None
