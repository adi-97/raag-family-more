import base64

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import documents

PDF = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4 prescription").decode()
READ = {
    "document_type": "prescription",
    "doctor_name": "Dr. Meena",
    "medicines": [
        {"name": "Metformin 500 mg", "when": "1-0-1 after food"},
        {"name": "BP tablet", "when": "morning"},
        {"name": "Atorvastatin 10 mg", "dose": "0-0-1", "when": "at night"},
    ],
    "tests": [
        {"name": "HbA1c", "value": "8.2", "unit": "%", "reference_range": "4.0 - 5.6"},
        {"name": "LDL", "value": "90", "unit": "mg/dL", "reference_range": "< 100"},
    ],
}


class FakeReader:
    def __init__(self):
        self.polls = 0

    def start(self, data, content_type, filename, schema):
        assert content_type == "application/pdf" and "medicines" in schema
        return "job-1"

    def poll(self, job_id):
        self.polls += 1
        if self.polls == 1:
            return "running", None, None
        return "completed", READ, {"doctor_name": {"confidence": 0.4, "sources": []}}


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c
    documents.set_reader(documents.NullDocReader())


def family(client):
    client.post("/v1/clock", json={"at": "2026-12-26T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    amma = next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["role"] == "elder")
    return fam, amma


def test_the_demo_lab_report_shows_what_is_out_of_range(client):
    fam, _ = family(client)
    doc = next(d for d in client.get(f"/v1/families/{fam}/documents").json() if d["kind"] == "lab_report")
    flagged = {t["name"]: t["flag"] for t in doc["insights"]["out_of_range"]}
    assert flagged == {"HbA1c": "high", "Fasting blood sugar": "high", "LDL cholesterol": "high", "Haemoglobin": "low"}


def test_a_prescription_is_read_and_compared_with_her_medicines(client):
    reader = FakeReader()
    documents.set_reader(reader)
    fam, amma = family(client)
    made = client.post(f"/v1/families/{fam}/documents", json={"member_id": amma["id"], "kind": "prescription", "filename": "rx.pdf", "file": PDF})
    assert made.status_code == 201 and made.json()["status"] == "reading"
    assert next(d for d in client.get(f"/v1/families/{fam}/documents").json() if d["id"] == made.json()["id"])["status"] == "reading"
    client.post("/v1/clock", json={"at": "2026-12-26T10:00:10+05:30"})
    client.get(f"/v1/families/{fam}/documents")
    client.post("/v1/clock", json={"at": "2026-12-26T10:00:20+05:30"})
    doc = next(d for d in client.get(f"/v1/families/{fam}/documents").json() if d["id"] == made.json()["id"])
    assert doc["status"] == "read" and doc["doctor"] == "Dr. Meena"
    medicines = {m["name"]: m for m in doc["insights"]["medicines"]}
    assert medicines["Metformin 500 mg"]["on_list"] is False and medicines["Metformin 500 mg"]["times"] == ["09:00", "21:00"]
    assert medicines["BP tablet"]["on_list"] is True
    assert medicines["Atorvastatin 10 mg"]["times"] == ["21:00"]
    assert doc["insights"]["not_on_prescription"] == ["sugar tablet"]
    assert [t["name"] for t in doc["insights"]["out_of_range"]] == ["HbA1c"]
    assert doc["insights"]["unsure"] == ["doctor_name"]
    assert client.get(f"/v1/families/{fam}/documents/{doc['id']}/file").content.startswith(b"%PDF")


def test_without_sarvam_the_file_is_kept_unread(client):
    fam, amma = family(client)
    made = client.post(f"/v1/families/{fam}/documents", json={"member_id": amma["id"], "kind": "lab_report", "file": PDF}).json()
    assert made["status"] == "unread" and made["insights"] is None
    assert client.delete(f"/v1/families/{fam}/documents/{made['id']}").status_code == 204
    assert client.get(f"/v1/families/{fam}/documents/{made['id']}/file").status_code == 404


def test_only_pdfs_and_photos_are_accepted(client):
    fam, amma = family(client)
    bad = "data:text/plain;base64," + base64.b64encode(b"hello there, not a file").decode()
    assert client.post(f"/v1/families/{fam}/documents", json={"member_id": amma["id"], "kind": "prescription", "file": bad}).status_code == 422
    assert client.post(f"/v1/families/{fam}/documents", json={"member_id": amma["id"], "kind": "selfie", "file": PDF}).status_code == 422


@pytest.mark.parametrize(
    "value, reference, flag",
    [("8.2", "4.0 - 5.6", "high"), ("3.1", "4.0–5.6", "low"), ("90", "< 100", "normal"), ("142", "<100", "high"), ("45", "> 40", "normal"), ("n/a", "1-2", None)],
)
def test_reference_ranges_are_read_in_code(value, reference, flag):
    assert documents.flag_of(value, reference) == flag


@pytest.mark.parametrize(
    "value, reference, flag",
    [
        ("212", "below 200", "high"),
        ("134", "Below 100", "high"),
        ("95", "less than 100", "normal"),
        ("45", "above 40", "normal"),
        ("35", "more than 40", "low"),
        ("180", "Desirable: below 200", "normal"),
        ("7.8", "4.0 - 5.6", "high"),
        ("120", "< 100", "high"),
    ],
)
def test_reference_ranges_written_in_words_are_checked(value, reference, flag):
    assert documents.flag_of(value, reference) == flag
