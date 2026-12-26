from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.calls.reminder_calls import MedicineItem
from app.main import create_app
from app.models import EventStatus, Medicine, Postcard, Reminder, ReminderEvent


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def seeded(client):
    client.post("/v1/clock", json={"at": "2026-12-26T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    docs = client.get(f"/v1/families/{fam}/documents").json()
    return fam, next(d for d in docs if d["kind"] == "prescription"), next(d for d in docs if d["kind"] == "lab_report")


def add(client, fam, doc, med, document_id=None):
    body = {"member_id": doc["member_id"], "name": med["name"], "times": med["times"], "document_id": doc["id"] if document_id is None else document_id}
    return client.post(f"/v1/families/{fam}/medicines", json=body)


def prescription(client, fam):
    return next(d for d in client.get(f"/v1/families/{fam}/documents").json() if d["kind"] == "prescription")


def test_medicines_added_from_a_prescription_show_their_reminders_and_doses(client):
    fam, rx, _ = seeded(client)
    meds = rx["insights"]["medicines"]
    assert [m["reminder"] for m in meds] == [None, None]
    assert meds[0]["times"] == ["09:00", "21:00"]
    res = add(client, fam, rx, meds[0])
    assert res.status_code == 201
    with client.app.state.factory() as session:
        reminder = session.get(Reminder, res.json()["reminder_id"])
        session.add_all([
            ReminderEvent(reminder_id=reminder.id, scheduled_for=datetime(2026, 12, 25, 3, 30, tzinfo=timezone.utc), deliver_at=datetime(2026, 12, 25, 3, 30, tzinfo=timezone.utc), status=EventStatus.DONE, trace_id="t1"),
            ReminderEvent(reminder_id=reminder.id, scheduled_for=datetime(2026, 12, 25, 15, 30, tzinfo=timezone.utc), deliver_at=datetime(2026, 12, 25, 15, 30, tzinfo=timezone.utc), status=EventStatus.MISSED, trace_id="t2"),
        ])
        session.commit()
    first = prescription(client, fam)["insights"]["medicines"][0]
    assert first["on_list"] and first["reminder"]["times"] == ["09:00", "21:00"]
    assert (first["reminder"]["taken"], first["reminder"]["due"]) == (1, 2)


def test_a_document_must_belong_to_the_same_person(client):
    fam, rx, _ = seeded(client)
    priya = next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["role"] == "me")
    res = client.post(f"/v1/families/{fam}/medicines", json={"member_id": priya["id"], "name": "Metformin", "times": ["09:00"], "document_id": rx["id"]})
    assert res.status_code == 422
    assert add(client, fam, rx, rx["insights"]["medicines"][0], document_id=99999).status_code == 422


def test_explaining_sends_her_a_plain_health_message_once_a_day(client):
    fam, rx, lab = seeded(client)
    res = client.post(f"/v1/families/{fam}/documents/{lab['id']}/explain")
    assert res.status_code == 201
    text = res.json()["text"]
    assert "HbA1c is 8.2 %, higher than normal" in text and "Haemoglobin is 11.2 g/dL, lower than normal" in text
    assert "Next visit: Review with diabetologist in 2 weeks." in text
    assert client.post(f"/v1/families/{fam}/documents/{lab['id']}/explain").status_code == 409
    rx_text = client.post(f"/v1/families/{fam}/documents/{rx['id']}/explain").json()["text"]
    assert rx_text.startswith("Dr. Meena Raghavan gave you 2 medicines: Metformin 500 mg (1-0-1, after food)")
    with client.app.state.factory() as session:
        cards = session.scalars(select(Postcard).where(Postcard.kind == "health")).all()
        assert len(cards) == 2 and all(c.to_member_id == rx["member_id"] for c in cards)
    token = next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["role"] == "elder")["link_token"]
    assert {p["kind"] for p in client.get(f"/v1/link/{token}/postcards").json()} >= {"health"}


def test_explaining_is_only_for_her_documents(client):
    fam, _, _ = seeded(client)
    priya = next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["role"] == "me")
    with client.app.state.factory() as session:
        from app.models import MedicalDocument
        doc = MedicalDocument(family_id=fam, member_id=priya["id"], kind="lab_report", filename="x.pdf", content_type="application/pdf", data=b"", status="read", result={"tests": []})
        session.add(doc)
        session.commit()
        doc_id = doc.id
    assert client.post(f"/v1/families/{fam}/documents/{doc_id}/explain").status_code == 409


def test_the_medicine_call_names_the_doctor_for_a_new_tablet(client):
    fam, rx, _ = seeded(client)
    res = add(client, fam, rx, rx["insights"]["medicines"][1])
    with client.app.state.factory() as session:
        reminder = session.get(Reminder, res.json()["reminder_id"])
        soon = ReminderEvent(reminder_id=reminder.id, scheduled_for=datetime(2026, 12, 26, 15, 30, tzinfo=timezone.utc), deliver_at=datetime(2026, 12, 26, 15, 30, tzinfo=timezone.utc), trace_id="t")
        later = ReminderEvent(reminder_id=reminder.id, scheduled_for=datetime(2027, 1, 20, 15, 30, tzinfo=timezone.utc), deliver_at=datetime(2027, 1, 20, 15, 30, tzinfo=timezone.utc), trace_id="u")
        item = MedicineItem()
        assert item.prompt(session, reminder, soon)["prompt"].startswith("This is the new tablet Dr. Meena Raghavan gave you. Have you taken the Atorvastatin 10 mg")
        assert item.prompt(session, reminder, later)["prompt"].startswith("Have you taken the Atorvastatin 10 mg")
        assert session.get(Medicine, res.json()["medicine_id"]).document_id == rx["id"]
