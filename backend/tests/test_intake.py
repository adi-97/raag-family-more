import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import CaptureVerdict, EventStatus, Member, MemberStatus, ReminderEvent
from app.services import intake
from app.services.lines import line


class FakeExtractor:
    def __init__(self, result: intake.ExtractionResult | None):
        self.result = result

    def extract(self, system: str, text: str, tools: list[dict]) -> intake.ExtractionResult | None:
        return self.result


@pytest.fixture()
def env(tmp_path):
    db_path = tmp_path / "test.db"
    app = create_app(f"sqlite:///{db_path}", run_worker=False)
    intake.set_extractor(intake.NullExtractor())
    client = TestClient(app)
    client.post("/v1/clock", json={"at": "2026-12-25T09:05:00+05:30"})
    seeded = client.post("/v1/demo/seed").json()
    family_id = seeded["id"]
    client.post("/v1/tick")
    dash = client.get(f"/v1/families/{family_id}/dashboard").json()
    elder = next(m for m in dash["members"] if m["role"] == "elder")
    yield client, app, family_id, elder["id"], elder["link_token"]
    intake.set_extractor(intake.NullExtractor())


def test_extracts_and_saves_reading_expense_and_need(env):
    client, _, family_id, elder_id, token = env
    res = client.post(
        f"/v1/link/{token}/intake",
        json={"text": "My BP is 134/86 today, spent 250 on vegetables, and I need dosa batter."},
    )
    assert res.status_code == 201
    body = res.json()
    verdicts = {(d["kind"], d["verdict"]) for d in body["decisions"]}
    assert ("reading", CaptureVerdict.SAVED_SHARED) in verdicts
    assert ("expense", CaptureVerdict.SAVED_SHARED) in verdicts
    assert ("need", CaptureVerdict.SAVED_SHARED) in verdicts
    assert body["reply"].startswith(line("noted", "ta-IN", name="Amma")[:-1])

    health = client.get(f"/v1/families/{family_id}/health", params={"member_id": elder_id}).json()
    assert any(r["systolic"] == 134 and r["diastolic"] == 86 for r in health["readings"])

    expenses = client.get(f"/v1/families/{family_id}/expenses").json()
    assert any(e["amount_paise"] == 25_000 and e["category"] == "groceries" for e in expenses["items"])

    dash = client.get(f"/v1/families/{family_id}/dashboard").json()
    assert any("dosa batter" in n["text"].lower() for n in dash["orders"]["needs"])
    assert len(dash["intake"]) >= 3


def test_dedupes_identical_reading_and_expense(env):
    client, _, _, _, token = env
    payload = {"text": "My sugar is 128 and I spent Rs 150 on milk"}
    first = client.post(f"/v1/link/{token}/intake", json=payload).json()
    assert all(d["verdict"] == CaptureVerdict.SAVED_SHARED for d in first["decisions"])

    second = client.post(f"/v1/link/{token}/intake", json=payload).json()
    assert all(d["verdict"] == CaptureVerdict.DROPPED and d["reason"] == "duplicate" for d in second["decisions"])


def test_invalid_reading_rejected_by_code_gate(env):
    client, _, _, _, token = env
    res = client.post(f"/v1/link/{token}/intake", json={"text": "My BP is 80/140"})
    assert res.status_code == 201
    decisions = res.json()["decisions"]
    assert len(decisions) == 1
    assert decisions[0]["kind"] == "reading"
    assert decisions[0]["verdict"] == CaptureVerdict.DROPPED
    assert decisions[0]["reason"] == "out_of_range_or_invalid"


def test_privacy_hold_back_hides_from_family_views_and_ledger(env):
    client, _, family_id, _, token = env
    res = client.post(
        f"/v1/link/{token}/intake",
        json={"text": "Spent 500 at temple, don't tell Priya"},
    )
    assert res.status_code == 201
    decision = res.json()["decisions"][0]
    assert decision["verdict"] == CaptureVerdict.SAVED_PRIVATE
    assert "500" not in decision["utterance"]
    assert "500" not in (decision["summary"] or "")

    expenses = client.get(f"/v1/families/{family_id}/expenses").json()
    assert all(e["amount_paise"] != 50_000 for e in expenses["items"])

    ledger = client.get(f"/v1/families/{family_id}/intake", params={"verdict": "saved_private"}).json()
    assert len(ledger) == 1
    assert "temple" not in ledger[0]["utterance"]


def test_mood_requires_consent(env):
    client, app, family_id, elder_id, token = env
    with app.state.factory() as session:
        elder = session.get(Member, elder_id)
        elder.mood_consent = False
        session.commit()

    res = client.post(f"/v1/link/{token}/intake", json={"text": "I am feeling low today"})
    assert res.status_code == 201
    decision = res.json()["decisions"][0]
    assert decision["kind"] == "mood"
    assert decision["verdict"] == CaptureVerdict.DROPPED
    assert decision["reason"] == "no_mood_consent"

    health = client.get(f"/v1/families/{family_id}/health", params={"member_id": elder_id}).json()
    assert health["mood_enabled"] is False


def test_medicine_taken_marks_open_dose_done(env):
    client, app, _, _, token = env
    res = client.post(f"/v1/link/{token}/intake", json={"text": "I took my morning tablet"})
    assert res.status_code == 201
    decision = res.json()["decisions"][0]
    assert decision["kind"] == "medicine_taken"
    assert decision["verdict"] == CaptureVerdict.SAVED_SHARED
    assert decision["target_table"] == "reminder_events"

    with app.state.factory() as session:
        event = session.get(ReminderEvent, decision["target_id"])
        assert event is not None
        assert event.status == EventStatus.DONE


def test_safety_overrides_hold_back_and_masks_otp(env):
    client, _, family_id, _, token = env
    res = client.post(
        f"/v1/link/{token}/intake",
        json={"text": "Someone called about digital arrest and asked for OTP 482913, don't tell Priya"},
    )
    assert res.status_code == 201
    body = res.json()
    assert "482913" not in body["masked_text"]
    assert "••••" in body["masked_text"]
    assert any(d["kind"] == "safety" and d["verdict"] == CaptureVerdict.ESCALATED and d["reason"] == "scam" for d in body["decisions"])

    dash = client.get(f"/v1/families/{family_id}/dashboard").json()
    assert any(a["kind"] == "scam" and a["level"] == "urgent" for a in dash["alerts"])


def test_stop_signal_opts_out_elder(env):
    client, app, _, elder_id, token = env
    res = client.post(f"/v1/link/{token}/intake", json={"text": "Please stop these calls"})
    assert res.status_code == 201
    assert any(d["kind"] == "safety" and d["reason"] == "stop" for d in res.json()["decisions"])
    with app.state.factory() as session:
        assert session.get(Member, elder_id).status == MemberStatus.OPTED_OUT


def test_chitchat_is_dropped_and_not_saved(env):
    client, _, family_id, _, token = env
    res = client.post(f"/v1/link/{token}/intake", json={"text": "Good morning, what a lovely breeze today"})
    assert res.status_code == 201
    body = res.json()
    assert body["reply"] is None
    assert len(body["decisions"]) == 1
    assert body["decisions"][0]["kind"] == "chitchat"
    assert body["decisions"][0]["verdict"] == CaptureVerdict.DROPPED
    assert body["decisions"][0]["reason"] == "ephemeral_conversation"

    ledger = client.get(f"/v1/families/{family_id}/intake", params={"verdict": "dropped"}).json()
    assert len(ledger) == 1


def test_llm_proposals_validated_by_code_policy(env):
    client, _, _, _, token = env
    intake.set_extractor(
        FakeExtractor(
            intake.ExtractionResult(
                proposals=[
                    intake.Proposal("reading", {"kind": "bp", "systolic": 130, "diastolic": 82, "her_words": "BP 130 by 82"}),
                    intake.Proposal("reading", {"kind": "sugar", "value": 9999, "unit": "mg/dL", "her_words": "sugar 9999"}),
                    intake.Proposal("expense", {"amount_paise": -500, "category": "other", "her_words": "paid -5"}),
                ],
                hold_back={"reading"},
            )
        )
    )
    res = client.post(f"/v1/link/{token}/intake", json={"text": "Checked my vitals, BP 130 by 82, sugar 9999, paid -5"})
    assert res.status_code == 201
    by_reason = {(d["kind"], d["verdict"], d["reason"]) for d in res.json()["decisions"]}
    assert ("reading", CaptureVerdict.SAVED_PRIVATE, "held_back_by_elder") in by_reason
    assert ("reading", CaptureVerdict.DROPPED, "out_of_range_or_invalid") in by_reason
    assert ("expense", CaptureVerdict.DROPPED, "invalid_amount") in by_reason


def test_chat_endpoint_records_care_data_and_acknowledges(env):
    client, _, family_id, elder_id, token = env
    res = client.post(f"/v1/link/{token}/chat", json={"text": "My BP is 128/82 today", "language": "en-IN"})
    assert res.status_code == 200
    body = res.json()
    assert "BP 128/82" in body["reply"]
    assert len(body["captured"]) == 1

    health = client.get(f"/v1/families/{family_id}/health", params={"member_id": elder_id}).json()
    assert any(r["systolic"] == 128 and r["diastolic"] == 82 for r in health["readings"])


def test_parse_extraction_handles_valid_and_malformed_json():
    parsed = intake.parse_extraction(
        "record_care_data",
        '{"hold_back":["expense","unknown"],"items":[{"kind":"expense","args":{"amount_paise":10000}},{"kind":"bad","args":{}}]}',
    )
    assert parsed is not None
    assert parsed.hold_back == {"expense"}
    assert len(parsed.proposals) == 1
    assert parsed.proposals[0].kind == "expense"
    typed = intake.parse_extraction(
        "record_care_data",
        '{"readings":[{"kind":"bp","systolic":136,"diastolic":84}],"expenses":[{"amount_paise":18000,"category":"groceries"}],"needs":[{"text":"coffee powder"}]}',
    )
    assert typed is not None
    assert [p.kind for p in typed.proposals] == ["reading", "expense", "need"]
    assert intake.parse_extraction("other_tool", "{}") is None
    assert intake.parse_extraction("record_care_data", "not json") is None


def test_numbers_she_never_said_are_not_saved(env):
    client, _, family_id, elder_id, token = env
    intake.set_extractor(
        FakeExtractor(
            intake.ExtractionResult(
                proposals=[
                    intake.Proposal("reading", {"kind": "bp", "systolic": 120, "diastolic": 80}),
                    intake.Proposal("expense", {"amount_paise": 50000, "category": "groceries"}),
                ],
                hold_back=set(),
            )
        )
    )
    res = client.post(f"/v1/link/{token}/intake", json={"text": "என் மகளிடம் பேசணும்"})
    reasons = {(d["kind"], d["reason"]) for d in res.json()["decisions"]}
    assert reasons == {("reading", "not_in_her_words"), ("expense", "not_in_her_words")}
    health = client.get(f"/v1/families/{family_id}/health", params={"member_id": elder_id}).json()
    assert not any(r["systolic"] == 120 and r["diastolic"] == 80 for r in health["readings"])


def test_facts_must_quote_her_words(env):
    client, _, _, _, token = env
    intake.set_extractor(
        FakeExtractor(
            intake.ExtractionResult(
                proposals=[
                    intake.Proposal("mood", {"score": 3, "her_words": "feeling okay"}),
                    intake.Proposal("medicine_taken", {"medicine": "BP tablet"}),
                    intake.Proposal("story", {"kind": "memory", "text": "We played in the river", "her_words": "played in the river"}),
                ],
                hold_back=set(),
            )
        )
    )
    res = client.post(f"/v1/link/{token}/intake", json={"text": "As a child I played in the river every evening"})
    reasons = {(d["kind"], d["reason"]) for d in res.json()["decisions"]}
    assert ("mood", "not_in_her_words") in reasons
    assert ("medicine_taken", "not_in_her_words") in reasons
    assert not any(kind == "story" and reason == "not_in_her_words" for kind, reason in reasons)


def test_a_question_is_never_saved_as_her_story(env):
    client, _, _, _, token = env
    intake.set_extractor(FakeExtractor(intake.ExtractionResult([intake.Proposal("story", {"kind": "memory", "text": "If it rains today", "her_words": "மழை வருமா"})], set())))
    res = client.post(f"/v1/link/{token}/intake", json={"text": "இன்னைக்கு மழை வருமா?"})
    assert {(d["kind"], d["reason"]) for d in res.json()["decisions"]} == {("story", "a_question")}


def test_a_message_to_pass_on_is_not_saved_as_her_story(env):
    client, _, _, _, token = env
    intake.set_extractor(FakeExtractor(intake.ExtractionResult([intake.Proposal("story", {"kind": "story", "text": "Sanjay should order food", "her_words": "sanjay ta solli food order pannanum"})], set())))
    res = client.post(f"/v1/link/{token}/intake", json={"text": "sanjay ta solli food order pannanum avanuku message anupu"})
    assert {(d["kind"], d["reason"]) for d in res.json()["decisions"]} == {("story", "too_short_for_a_story")}
