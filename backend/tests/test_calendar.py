import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def seeded(client):
    client.post("/v1/clock", json={"at": "2026-12-25T08:55:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    client.post("/v1/tick")
    return fam


def test_month_view_projects_reminders_and_keeps_outcomes(client):
    fam = seeded(client)
    view = client.get(f"/v1/families/{fam}/calendar?month=2026-12").json()
    assert view["month"] == "2026-12"
    days = view["days"]
    assert all(d.startswith("2026-12-") for d in days)
    late = [e for e in days.get("2026-12-30", []) if e["kind"] == "medicine"]
    assert late and late[0]["status"] == "scheduled" and late[0]["routine"]
    assert any(e["event_id"] for d in days.values() for e in d)
    bills = [e for d in days.values() for e in d if e["category"] == "bills"]
    assert bills and all(not e["routine"] for e in bills)


def test_month_view_defaults_to_now_and_validates(client):
    fam = seeded(client)
    assert client.get(f"/v1/families/{fam}/calendar").json()["month"] == "2026-12"
    jan = client.get(f"/v1/families/{fam}/calendar?month=2027-01").json()
    assert any(e["category"] == "bills" for d in jan["days"].values() for e in d)
    assert client.get(f"/v1/families/{fam}/calendar?month=2026-13").status_code == 422


def test_paused_reminder_is_not_projected(client):
    fam = seeded(client)
    rem = next(r for r in client.get(f"/v1/families/{fam}/reminders").json() if r["kind"] == "medicine")
    client.patch(f"/v1/families/{fam}/reminders/{rem['id']}", json={"active": False})
    days = client.get(f"/v1/families/{fam}/calendar?month=2027-01").json()["days"]
    assert not any(e["reminder_id"] == rem["id"] for d in days.values() for e in d)


def _all(view):
    return [e for d in view["days"].values() for e in d]


def test_festivals_and_birthdays_are_all_day_occasions(client):
    fam = seeded(client)
    jan = _all(client.get(f"/v1/families/{fam}/calendar?month=2027-01").json())
    pongal = [e for e in jan if e["kind"] == "festival" and e["title"] == "Pongal"]
    assert pongal and pongal[0]["at_ist"].startswith("2027-01-14") and pongal[0]["all_day"] and pongal[0]["category"] == "occasions"
    march = _all(client.get(f"/v1/families/{fam}/calendar?month=2027-03").json())
    arjun = [e for e in march if e["kind"] == "birthday" and e.get("name") == "Arjun"]
    assert arjun and arjun[0]["age"] == 10 and arjun[0]["at_ist"].startswith("2027-03-14")
    days = client.get(f"/v1/families/{fam}/calendar?month=2027-03").json()["days"]["2027-03-14"]
    assert days[0]["all_day"]


def test_pet_and_plant_chores_are_routine(client):
    fam = seeded(client)
    care = [e for e in _all(client.get(f"/v1/families/{fam}/calendar?month=2026-12").json()) if e["kind"] in ("pet", "plant")]
    daily = [e for e in care if "fed" in e["title"] or "watered" in e["title"]]
    assert daily and all(e["routine"] and e["category"] == "pets" for e in daily)
    vaccine = [e for e in _all(client.get(f"/v1/families/{fam}/calendar?month=2027-01").json()) if "vaccination" in e["title"]]
    assert vaccine and not vaccine[0]["routine"]


def test_coming_up_uses_due_dates_and_lists_each_reminder_once(client):
    fam = seeded(client)
    rows = client.get(f"/v1/families/{fam}/calendar/upcoming").json()
    assert rows and rows == sorted(rows, key=lambda e: e["at_ist"][:10])
    assert all(not e["routine"] for e in rows)
    ids = [e["reminder_id"] for e in rows if e["reminder_id"]]
    assert len(ids) == len(set(ids))
    vaccine = next(e for e in rows if "vaccination" in e["title"])
    assert vaccine["at_ist"].startswith("2027-01-04") and vaccine["days_left"] == 10
    assert any(e["kind"] == "festival" and e["title"] == "New Year" and e["days_left"] == 7 for e in rows)
    assert client.get(f"/v1/families/{fam}/calendar/upcoming?days=0").status_code == 422
