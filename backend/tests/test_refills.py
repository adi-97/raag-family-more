import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def home(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        c.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = c.post("/v1/demo/seed").json()["id"]
        members = c.get(f"/v1/families/{fam}/dashboard").json()["members"]
        elder = next(m for m in members if m["role"] == "elder")
        med = c.post(f"/v1/families/{fam}/medicines", json={"member_id": elder["id"], "name": "Amlodipine", "times": ["09:00", "21:00"], "tablets_left": 6}).json()
        yield c, fam, med["medicine_id"]


def medicine(c, fam, mid):
    return next(m for m in c.get(f"/v1/families/{fam}/medicines").json() if m["id"] == mid)


def notes(c, fam):
    return [n["text"] for n in c.get(f"/v1/families/{fam}/dashboard").json()["notifications"]]


def test_stock_is_counted_in_days_at_her_dose(home):
    c, fam, mid = home
    m = medicine(c, fam, mid)
    assert (m["tablets_left"], m["days_left"], m["running_low"]) == (6, 3, True)


def test_the_family_is_told_once_a_day_when_it_runs_low(home):
    c, fam, mid = home
    c.post("/v1/tick")
    c.post("/v1/tick")
    low = [t for t in notes(c, fam) if "Amlodipine" in t and "runs out" in t]
    assert len(low) == 1


def test_a_refill_tops_up_and_clears_the_warning(home):
    c, fam, mid = home
    m = c.post(f"/v1/families/{fam}/medicines/{mid}/refill", json={"tablets": 30}).json()
    assert (m["tablets_left"], m["days_left"], m["running_low"]) == (36, 18, False)
    assert c.post(f"/v1/families/{fam}/medicines/{mid}/refill", json={"tablets": 0}).status_code == 422


def _intake(c, fam, text):
    members = c.get(f"/v1/families/{fam}/dashboard").json()["members"]
    me = next(m for m in members if m["role"] == "me")
    return c.post(f"/v1/families/{fam}/members/{me['id']}/intake", json={"text": text}).json()


def test_a_purchase_refills_and_records_the_spend(home):
    c, fam, mid = home
    out = _intake(c, fam, "Bought Amma's Amlodipine, 30 tablets for ₹240")
    kinds = {d["kind"]: d for d in out["decisions"]}
    assert kinds["refill"]["verdict"] == "saved_shared" and kinds["expense"]["summary"].startswith("Spent ₹240")
    assert "medicine_taken" not in kinds
    assert medicine(c, fam, mid)["tablets_left"] == 36


def test_the_model_cannot_turn_a_purchase_into_a_dose(home):
    from app.services import intake
    from app.services.intake import ExtractionResult, Proposal

    class Wrong:
        def extract(self, system, text, tools):
            return ExtractionResult([Proposal("medicine_taken", {"medicine": "Amlodipine", "her_words": text})], set())

    c, fam, mid = home
    before = intake.get_extractor()
    intake.set_extractor(Wrong())
    try:
        out = _intake(c, fam, "got 10 Amlodipine tablets today")
    finally:
        intake.set_extractor(before)
    assert [d["kind"] for d in out["decisions"]] == ["refill"]
    assert medicine(c, fam, mid)["tablets_left"] == 16


def test_no_count_or_unclear_medicine_means_no_refill(home):
    c, fam, mid = home
    _intake(c, fam, "Bought Amma's tablets for ₹240")
    _intake(c, fam, "Bought 20 tablets")
    assert medicine(c, fam, mid)["tablets_left"] == 6
