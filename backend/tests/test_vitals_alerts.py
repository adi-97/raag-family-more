import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.models import AlertLevel, Medicine, Reminder, ReminderEvent


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path/'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def _seed(client):
    client.post("/v1/clock", json={"at": "2026-12-26T08:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    dash = client.get(f"/v1/families/{fam}/dashboard").json()
    elder = next(m for m in dash["members"] if m["role"] == "elder")
    return fam, elder["id"], elder["link_token"]


def _vital_alerts(client, fam):
    return [a for a in client.get(f"/v1/families/{fam}/dashboard").json()["alerts"] if a["kind"] == "vital"]


def test_bp_urgent_alert(client):
    fam, elder_id, _ = _seed(client)
    res = client.post(f"/v1/families/{fam}/readings", json={"member_id": elder_id, "kind": "bp", "systolic": 182, "diastolic": 112})
    assert res.status_code == 201 and res.json()["flag"] == "urgent"
    alerts = _vital_alerts(client, fam)
    assert len(alerts) == 1
    assert alerts[0]["level"] == AlertLevel.URGENT
    assert "Amma" in alerts[0]["text"] and "182/112" in alerts[0]["text"]
    assert alerts[0]["assigned_to"] == "Priya"


def test_bp_warning_and_low_systolic(client):
    fam, elder_id, _ = _seed(client)
    res = client.post(f"/v1/families/{fam}/readings", json={"member_id": elder_id, "kind": "bp", "systolic": 165, "diastolic": 102})
    assert res.status_code == 201 and res.json()["flag"] == "warn"
    alerts = _vital_alerts(client, fam)
    assert len(alerts) == 1
    assert alerts[0]["level"] == AlertLevel.ACTION
    assert "165/102" in alerts[0]["text"]

    low = client.post(f"/v1/families/{fam}/readings", json={"member_id": elder_id, "kind": "bp", "systolic": 85, "diastolic": 55})
    assert low.status_code == 201 and low.json()["flag"] == "warn"
    alerts = _vital_alerts(client, fam)
    assert len(alerts) == 2
    assert all(a["level"] == AlertLevel.ACTION for a in alerts)


def test_normal_bp_raises_no_alert(client):
    fam, elder_id, _ = _seed(client)
    res = client.post(f"/v1/families/{fam}/readings", json={"member_id": elder_id, "kind": "bp", "systolic": 120, "diastolic": 80})
    assert res.status_code == 201 and res.json()["flag"] is None
    assert _vital_alerts(client, fam) == []


def test_same_reading_never_raises_second_alert(client):
    fam, elder_id, token = _seed(client)
    payload = {"member_id": elder_id, "kind": "bp", "systolic": 182, "diastolic": 112}
    assert client.post(f"/v1/families/{fam}/readings", json=payload).status_code == 201
    assert client.post(f"/v1/families/{fam}/readings", json=payload).status_code == 201
    client.post(f"/v1/link/{token}/intake", json={"text": "My BP is 182/112 today"})
    alerts = _vital_alerts(client, fam)
    assert len(alerts) == 1


def test_sugar_thresholds_and_spoken_paths(client):
    fam, elder_id, token = _seed(client)
    low = client.post(f"/v1/families/{fam}/readings", json={"member_id": elder_id, "kind": "sugar", "value": 58})
    assert low.status_code == 201 and low.json()["flag"] == "urgent"
    alerts = _vital_alerts(client, fam)
    assert len(alerts) == 1 and alerts[0]["level"] == AlertLevel.URGENT and "58" in alerts[0]["text"]

    warn = client.post(f"/v1/families/{fam}/readings", json={"member_id": elder_id, "kind": "sugar", "value": 195})
    assert warn.status_code == 201 and warn.json()["flag"] == "warn"
    alerts = _vital_alerts(client, fam)
    assert len(alerts) == 2 and any(a["level"] == AlertLevel.ACTION and "195" in a["text"] for a in alerts)

    spoken = client.post(f"/v1/link/{token}/intake", json={"text": "My sugar is 265 today"})
    assert spoken.status_code == 201
    alerts = _vital_alerts(client, fam)
    assert any(a["level"] == AlertLevel.URGENT and "265" in a["text"] for a in alerts)

    client.post("/v1/clock", json={"at": "2026-12-26T18:30:00+05:30"})
    client.post("/v1/tick")
    calls = [c for c in client.get(f"/v1/sim/calls?family_id={fam}").json() if c["script"]["items"][0]["kind"] == "check_in"]
    event_id = calls[0]["script"]["items"][0]["event_id"]
    client.post(
        f"/v1/sim/calls/{calls[0]['id']}/answer",
        json={"replies": {str(event_id): "checked"}, "tools": [{"name": "log_reading", "args": {"kind": "bp", "systolic": 188, "diastolic": 114}, "event_id": event_id}]},
    )
    alerts = _vital_alerts(client, fam)
    assert any(a["level"] == AlertLevel.URGENT and "188/114" in a["text"] for a in alerts)


def test_spo2_pulse_temperature_alerts_and_medical_view_flags(client):
    fam, elder_id, _ = _seed(client)
    url = f"/v1/families/{fam}/readings"

    spo2_urg = client.post(url, json={"member_id": elder_id, "kind": "spo2", "value": 88})
    assert spo2_urg.status_code == 201 and spo2_urg.json()["flag"] == "urgent"
    alerts = _vital_alerts(client, fam)
    assert any(a["level"] == AlertLevel.URGENT and "88%" in a["text"] and "Amma" in a["text"] for a in alerts)

    spo2_act = client.post(url, json={"member_id": elder_id, "kind": "spo2", "value": 93})
    assert spo2_act.status_code == 201 and spo2_act.json()["flag"] == "warn"
    alerts = _vital_alerts(client, fam)
    assert any(a["level"] == AlertLevel.ACTION and "93%" in a["text"] for a in alerts)

    pulse_urg = client.post(url, json={"member_id": elder_id, "kind": "pulse", "value": 135})
    assert pulse_urg.status_code == 201 and pulse_urg.json()["flag"] == "urgent"
    alerts = _vital_alerts(client, fam)
    assert any(a["level"] == AlertLevel.URGENT and "135 bpm" in a["text"] for a in alerts)

    temp_act = client.post(url, json={"member_id": elder_id, "kind": "temperature", "value": 101})
    assert temp_act.status_code == 201 and temp_act.json()["flag"] == "warn"
    alerts = _vital_alerts(client, fam)
    assert any(a["level"] == AlertLevel.ACTION and "101°F" in a["text"] for a in alerts)

    normal_weight = client.post(url, json={"member_id": elder_id, "kind": "weight", "value": 62})
    assert normal_weight.status_code == 201 and normal_weight.json()["flag"] is None

    view = client.get(f"/v1/families/{fam}/members/{elder_id}/medical").json()
    by_id = {r["id"]: r for r in view["readings"]}
    assert by_id[spo2_urg.json()["id"]]["flag"] == "urgent"
    assert by_id[spo2_act.json()["id"]]["flag"] == "warn"
    assert by_id[pulse_urg.json()["id"]]["flag"] == "urgent"
    assert by_id[temp_act.json()["id"]]["flag"] == "warn"
    assert by_id[normal_weight.json()["id"]]["flag"] is None
    seeded_normal = [r for r in view["readings"] if r["id"] not in (spo2_urg.json()["id"], spo2_act.json()["id"], pulse_urg.json()["id"], temp_act.json()["id"])]
    assert seeded_normal and all("flag" in r and r["flag"] is None for r in seeded_normal)


def test_restart_stopped_medicine_replans_once(client):
    fam, elder_id, _ = _seed(client)
    client.post("/v1/tick")
    med = next(m for m in client.get(f"/v1/families/{fam}/medicines?member_id={elder_id}").json() if m["name"] == "BP tablet")
    assert client.delete(f"/v1/families/{fam}/medicines/{med['id']}").status_code == 204
    stopped = next(m for m in client.get(f"/v1/families/{fam}/medicines?member_id={elder_id}").json() if m["id"] == med["id"])
    assert stopped["active"] is False and stopped["reminder_id"] is None
    assert [u for u in client.get(f"/v1/families/{fam}/dashboard").json()["upcoming"] if u["title"] == "BP tablet"] == []

    r1 = client.patch(f"/v1/families/{fam}/medicines/{med['id']}", json={"active": True})
    assert r1.status_code == 200 and r1.json()["active"] is True and r1.json()["reminder_id"] is not None
    r2 = client.patch(f"/v1/families/{fam}/medicines/{med['id']}", json={"active": True})
    assert r2.status_code == 200 and r2.json()["active"] is True
    client.post("/v1/tick")

    upcoming = [u for u in client.get(f"/v1/families/{fam}/dashboard").json()["upcoming"] if u["title"] == "BP tablet"]
    assert upcoming
    slots = [u["at_ist"] for u in upcoming]
    assert len(slots) == len(set(slots))

    with client.app.state.factory() as session:
        reminders = session.scalars(select(Reminder).where(Reminder.medicine_id == med["id"])).all()
        assert len(reminders) == 1
        events = session.scalars(select(ReminderEvent).where(ReminderEvent.reminder_id == reminders[0].id)).all()
        times = [e.scheduled_for for e in events]
        assert events and len(times) == len(set(times))


def test_delete_for_good_purges_medicine_and_events(client):
    fam, elder_id, _ = _seed(client)
    client.post("/v1/tick")
    med = next(m for m in client.get(f"/v1/families/{fam}/medicines?member_id={elder_id}").json() if m["name"] == "BP tablet")
    rem_id = med["reminder_id"]
    assert client.delete(f"/v1/families/{fam}/medicines/{med['id']}").status_code == 204
    assert client.delete(f"/v1/families/{fam}/medicines/{med['id']}/purge").status_code == 204
    assert client.delete(f"/v1/families/{fam}/medicines/{med['id']}/purge").status_code == 404

    listed = client.get(f"/v1/families/{fam}/medicines?member_id={elder_id}").json()
    assert all(m["id"] != med["id"] for m in listed)
    assert [u for u in client.get(f"/v1/families/{fam}/dashboard").json()["upcoming"] if u["title"] == "BP tablet"] == []

    with client.app.state.factory() as session:
        assert session.get(Medicine, med["id"]) is None
        assert session.get(Reminder, rem_id) is None
        assert session.scalars(select(ReminderEvent).where(ReminderEvent.reminder_id == rem_id)).all() == []
