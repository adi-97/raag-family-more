import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import hearing, intake
from app.services.hearing import NullTranscriber
from tests.test_hear import FakeTranscriber, wav


@pytest.fixture
def env(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    intake.set_extractor(intake.NullExtractor())
    with TestClient(app) as client:
        client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = client.post("/v1/demo/seed").json()["id"]
        members = {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}
        yield client, fam, members
    hearing.set_transcriber(NullTranscriber())


def test_activity_merges_sources_newest_first(env):
    client, fam, members = env
    token = members["Kamala"]["link_token"]
    client.post(f"/v1/link/{token}/intake", json={"text": "I spent 175 on milk and I need dosa batter"})
    client.post(f"/v1/families/{fam}/postcards", json={"from_member_id": members["Priya"]["id"], "to_member_id": members["Kamala"]["id"], "text": "Miss you Amma"})
    feed = client.get(f"/v1/families/{fam}/activity").json()
    assert len(feed) <= 50
    assert [i["at"] for i in feed] == sorted((i["at"] for i in feed), reverse=True)
    kinds = {i["kind"] for i in feed}
    assert {"intake", "message"} <= kinds
    badges = {i["badge"] for i in feed if i["kind"] == "intake"}
    assert "saved" in badges
    assert all({"at", "kind", "who", "text"} <= set(i) for i in feed)
    assert sum("175" in i["text"] for i in feed) == 1


def test_activity_shows_who_claimed_a_need(env):
    client, fam, members = env
    need = client.post(f"/v1/families/{fam}/needs", json={"member_id": members["Kamala"]["id"], "text": "rice flour"}).json()
    client.post(f"/v1/families/{fam}/needs/{need['id']}/claim", json={"member_id": members["Rahul"]["id"]})
    feed = client.get(f"/v1/families/{fam}/activity").json()
    row = next(i for i in feed if i["kind"] == "need" and "rice flour" in i["text"])
    assert "Rahul is on it" in row["text"]


def test_activity_limit_and_unknown_family(env):
    client, fam, _ = env
    assert len(client.get(f"/v1/families/{fam}/activity", params={"limit": 2}).json()) <= 2
    assert client.get("/v1/families/9999/activity").status_code == 404


def test_member_intake_attributes_expense_and_settles_need(env):
    client, fam, members = env
    priya = members["Priya"]
    need = client.post(f"/v1/families/{fam}/needs", json={"member_id": members["Kamala"]["id"], "text": "BP tablets"}).json()
    res = client.post(f"/v1/families/{fam}/members/{priya['id']}/intake", json={"text": "Bought Amma's tablets for ₹240, calling her now"})
    assert res.status_code == 201
    body = res.json()
    assert body["reply"].startswith("Noted, ")
    assert any(d["kind"] == "expense" and d["verdict"] == "saved_shared" for d in body["decisions"])
    expenses = client.get(f"/v1/families/{fam}/expenses").json()["items"]
    mine = [e for e in expenses if e["amount_paise"] == 24_000]
    assert mine and mine[0]["member_id"] == priya["id"]
    needs = client.get(f"/v1/families/{fam}/needs").json()
    row = next(n for n in (needs["needs"] if isinstance(needs, dict) else needs) if n["id"] == need["id"])
    assert row["claimed_by_id"] == priya["id"] and row["status"] == "handled"
    feed = client.get(f"/v1/families/{fam}/activity").json()
    spent = next(i for i in feed if i["kind"] == "intake" and "240" in i["text"])
    assert spent["who"] == "Priya" and spent["badge"] == "saved"


def test_member_intake_skips_elder_safety_scan_and_refuses_children(env):
    client, fam, members = env
    priya = members["Priya"]
    res = client.post(f"/v1/families/{fam}/members/{priya['id']}/intake", json={"text": "Amma wants me to stop calling, stop"})
    assert res.status_code == 201
    assert all(d["kind"] != "safety" for d in res.json()["decisions"])
    kid = members["Arjun"]
    assert client.post(f"/v1/families/{fam}/members/{kid['id']}/intake", json={"text": "I spent 50 on milk"}).status_code == 422
    assert client.post(f"/v1/families/{fam}/members/99999/intake", json={"text": "hi"}).status_code == 404
    assert client.post(f"/v1/families/{fam}/members/{priya['id']}/intake", json={"text": ""}).status_code == 422


def test_member_hear_transcribes_for_a_sibling(env):
    client, fam, members = env
    priya = members["Priya"]
    url = f"/v1/families/{fam}/members/{priya['id']}/hear"
    hearing.set_transcriber(FakeTranscriber("bought milk for 40"))
    res = client.post(url, content=wav(1), params={"language": "hi-IN"})
    assert res.status_code == 200 and res.json()["text"] == "bought milk for 40" and res.json()["language"] == "hi-IN"
    assert client.post(url, content=b"nope").status_code == 422
    hearing.set_transcriber(FakeTranscriber(""))
    assert client.post(url, content=wav(1)).status_code == 422
    hearing.set_transcriber(FakeTranscriber(error=True))
    assert client.post(url, content=wav(1)).status_code == 503
    assert client.post(f"/v1/families/{fam}/members/{members['Arjun']['id']}/hear", content=wav(1)).status_code == 422


def test_closeness_section_carries_nudge_starter_and_phone(env):
    client, fam, members = env
    token = members["Kamala"]["link_token"]
    before = client.get(f"/v1/families/{fam}/dashboard").json()["closeness"][0]
    assert before["phone"] == members["Kamala"]["phone"] and "nudge_due" in before
    client.post(f"/v1/link/{token}/intake", json={"text": "I spent 120 on milk"})
    client.post(f"/v1/families/{fam}/conversations", json={"elder_id": members["Kamala"]["id"], "with_member_id": members["Priya"]["id"], "kind": "call"})
    after = client.get(f"/v1/families/{fam}/dashboard").json()["closeness"][0]
    assert after["last_real_conversation_days"] == 0 and after["nudge_due"] is False


def test_a_sibling_cannot_confirm_her_dose(env):
    client, fam, members = env
    proposal = intake.Proposal("medicine_taken", {"medicine": "BP tablet", "her_words": "tablets"})
    intake.set_extractor(type("Fake", (), {"extract": lambda self, *a: intake.ExtractionResult([proposal], set())})())
    try:
        body = client.post(f"/v1/families/{fam}/members/{members['Priya']['id']}/intake", json={"text": "Bought Amma's tablets"}).json()
    finally:
        intake.set_extractor(intake.NullExtractor())
    assert {(d["kind"], d["reason"]) for d in body["decisions"]} == {("medicine_taken", "only_she_confirms")}
