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
