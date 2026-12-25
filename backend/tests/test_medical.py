import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import create_app
from app.models import MedicalProfile, MedicalRecord


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def demo(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    elder = next(m["id"] for m in members if m["role"] == "elder")
    child = next(m["id"] for m in members if m["role"] == "child")
    return fam, elder, child


def test_get_shape_with_seed(client, demo):
    fam, elder, _ = demo
    body = client.get(f"/v1/families/{fam}/members/{elder}/medical").json()
    assert body["member_id"] == elder
    assert body["profile"]["blood_group"] == "B+"
    assert body["profile"]["updated_at_ist"]
    assert [r["on"] for r in body["records"]] == sorted((r["on"] for r in body["records"]), reverse=True)
    assert {r["kind"] for r in body["records"]} == {"visit", "report", "prescription"}
    assert body["medicines"] and {"id", "name", "instructions", "active", "times", "reminder_id"} <= set(body["medicines"][0])
    assert any(m["times"] for m in body["medicines"])
    assert {"bp", "sugar"} <= {r["kind"] for r in body["readings"]}


def test_profile_upsert_and_empty(client, demo):
    fam, elder, _ = demo
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    other = next(m["id"] for m in members if m["role"] == "adult")
    empty = client.get(f"/v1/families/{fam}/members/{other}/medical").json()
    assert empty["profile"]["blood_group"] is None and empty["profile"]["updated_at_ist"] is None
    r = client.put(f"/v1/families/{fam}/members/{other}/medical/profile", json={"blood_group": "O+", "hospital": "Apollo"})
    assert r.json()["blood_group"] == "O+"
    r = client.put(f"/v1/families/{fam}/members/{other}/medical/profile", json={"blood_group": "A-"})
    assert r.json()["blood_group"] == "A-" and r.json()["hospital"] is None
    assert client.put(f"/v1/families/{fam}/members/{other}/medical/profile", json={"blood_group": "x" * 20}).status_code == 422


def test_record_crud(client, demo):
    fam, elder, _ = demo
    r = client.post(f"/v1/families/{fam}/medical/records", json={"member_id": elder, "kind": "vaccination", "title": "Flu shot", "on": "2026-12-01"})
    assert r.status_code == 201
    rid = r.json()["id"]
    assert r.json()["doctor"] is None
    r = client.patch(f"/v1/families/{fam}/medical/records/{rid}", json={"notes": "Left arm", "title": "Flu vaccine"})
    assert r.json()["notes"] == "Left arm" and r.json()["title"] == "Flu vaccine"
    assert client.patch(f"/v1/families/{fam}/medical/records/{rid}", json={"title": None}).status_code == 422
    assert client.post(f"/v1/families/{fam}/medical/records", json={"member_id": elder, "kind": "bogus", "title": "x", "on": "2026-12-01"}).status_code == 422
    assert client.delete(f"/v1/families/{fam}/medical/records/{rid}").status_code == 204
    assert client.delete(f"/v1/families/{fam}/medical/records/{rid}").status_code == 404
    other = client.post("/v1/families", json={"name": "Other", "language": "en-IN"}).json()["id"]
    existing = client.get(f"/v1/families/{fam}/members/{elder}/medical").json()["records"][0]["id"]
    assert client.patch(f"/v1/families/{other}/medical/records/{existing}", json={"notes": "x"}).status_code == 404


def test_reading_validation(client, demo):
    fam, elder, _ = demo
    url = f"/v1/families/{fam}/readings"
    ok = client.post(url, json={"member_id": elder, "kind": "bp", "systolic": 120, "diastolic": 80, "at": "2026-12-25T09:00:00+05:30"})
    assert ok.status_code == 201 and ok.json()["label"] == "BP 120/80" and ok.json()["unit"] == "mmHg"
    assert client.post(url, json={"member_id": elder, "kind": "bp", "systolic": 80, "diastolic": 90}).status_code == 422
    assert client.post(url, json={"member_id": elder, "kind": "bp", "systolic": 300, "diastolic": 80}).status_code == 422
    assert client.post(url, json={"member_id": elder, "kind": "bp", "systolic": 120}).status_code == 422
    assert client.post(url, json={"member_id": elder, "kind": "bp", "systolic": 120, "diastolic": 80, "at": "2026-12-25T09:00:00"}).status_code == 422
    sugar = client.post(url, json={"member_id": elder, "kind": "sugar", "value": 110}).json()
    assert sugar["unit"] == "mg/dL" and sugar["value"] == 110
    assert client.post(url, json={"member_id": elder, "kind": "spo2", "value": 97}).json()["unit"] == "%"
    assert client.post(url, json={"member_id": elder, "kind": "pulse", "value": 400}).status_code == 422
    assert client.post(url, json={"member_id": elder, "kind": "temperature", "value": 98.6}).json()["unit"] == "F"
    assert client.post(url, json={"member_id": elder, "kind": "weight"}).status_code == 422
    assert client.post(url, json={"member_id": elder, "kind": "mood", "value": 3}).status_code == 422


def test_child_has_no_medical_records(client, demo):
    fam, _, child = demo
    assert client.get(f"/v1/families/{fam}/members/{child}/medical").status_code == 422
    assert client.put(f"/v1/families/{fam}/members/{child}/medical/profile", json={}).status_code == 422
    assert client.post(f"/v1/families/{fam}/medical/records", json={"member_id": child, "kind": "visit", "title": "x", "on": "2026-12-01"}).status_code == 422
    assert client.post(f"/v1/families/{fam}/readings", json={"member_id": child, "kind": "pulse", "value": 80}).status_code == 422


def test_delete_family_purges_medical_rows(client, demo):
    fam, _, _ = demo
    assert client.delete(f"/v1/families/{fam}").status_code == 204
    with client.app.state.factory() as session:
        assert session.scalar(select(func.count()).select_from(MedicalRecord)) == 0
        assert session.scalar(select(func.count()).select_from(MedicalProfile)) == 0


def test_profile_booking_link(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    amma = next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["role"] == "elder")
    url = f"/v1/families/{fam}/members/{amma['id']}/medical/profile"
    r = client.put(url, json={"doctor_name": "Dr. Meena", "booking_app": "practo", "booking_url": "https://www.practo.com/"})
    assert r.status_code == 200 and r.json()["booking_app"] == "practo"
    assert client.put(url, json={"booking_url": "http://insecure.example"}).status_code == 422
