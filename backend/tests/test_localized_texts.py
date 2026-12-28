import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.elder_page import HELP_TEXT
from app.main import create_app
from app.models import Alert, CaptureVerdict, Need
from app.services import budgets, check_in, intake, safety
from app.services.check_in import spending_kind
from app.services.translation import NullTranslator, set_translator

LOCALIZE = Path(__file__).resolve().parents[2] / "web" / "js" / "family" / "localize.js"
KEY = re.compile(r'^\s{2}(?:"((?:[^"\\]|\\.)*)"|(\w+)):', re.M)


class FakeExtractor:
    def __init__(self, result):
        self.result = result

    def extract(self, system, text, tools):
        return self.result


class TaggedTranslator:
    def translate(self, text, source, target):
        return f"[{source}>{target}] {text}"


@pytest.fixture()
def env(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    intake.set_extractor(intake.NullExtractor())
    set_translator(NullTranslator())
    client = TestClient(app)
    client.post("/v1/clock", json={"at": "2026-12-25T09:05:00+05:30"})
    family_id = client.post("/v1/demo/seed").json()["id"]
    dash = client.get(f"/v1/families/{family_id}/dashboard").json()
    elder = next(m for m in dash["members"] if m["role"] == "elder")
    yield client, app, family_id, elder["id"], elder["link_token"]
    intake.set_extractor(intake.NullExtractor())
    set_translator(NullTranslator())


def localized_keys() -> set[str]:
    return {quoted or bare for quoted, bare in KEY.findall(LOCALIZE.read_text(encoding="utf-8"))}


def test_every_server_alert_template_has_a_translation():
    keys = localized_keys()
    templates = [
        *safety.TEXT["alerts"].values(),
        *check_in.TEXT["alerts"].values(),
        budgets.NEAR_TEXT,
        budgets.OVER_TEXT,
        HELP_TEXT,
        "Have you fed {name}?",
        "Has {name} been out for a walk?",
        "Have you watered the {name}?",
        "{name}'s vaccination is due",
        "{name} bill due",
    ]
    missing = [t for t in templates if t not in keys]
    assert not missing
    assert all(what in keys for what in budgets.WHAT.values() if what != "Bills")


def test_spending_kind_keeps_categories_to_the_fixed_list():
    assert spending_kind("Vegetables") == "groceries"
    assert spending_kind("medicines") == "medicine"
    assert spending_kind("food") == "food"
    assert spending_kind("सब्ज़ी") == "other"
    assert spending_kind(None, "auto to the temple") == "transport"
    assert spending_kind(None, "") is None


def test_spoken_expense_with_a_made_up_category_is_saved_under_a_known_one(env):
    client, _, family_id, _, token = env
    intake.set_extractor(
        FakeExtractor(intake.ExtractionResult(proposals=[intake.Proposal("expense", {"amount_paise": 12_000, "category": "vegetables", "her_words": "spent 120"})], hold_back=set()))
    )
    res = client.post(f"/v1/link/{token}/intake", json={"text": "I spent 120 today"})
    assert res.status_code == 201
    items = client.get(f"/v1/families/{family_id}/expenses").json()["items"]
    assert any(e["amount_paise"] == 12_000 and e["category"] == "groceries" for e in items)


def test_one_scam_report_raises_one_alert_not_a_concern_as_well(env):
    client, app, family_id, elder_id, token = env
    words = "a man called asking for my OTP"
    intake.set_extractor(FakeExtractor(intake.ExtractionResult(proposals=[intake.Proposal("concern", {"text": words, "her_words": words})], hold_back=set())))
    res = client.post(f"/v1/link/{token}/intake", json={"text": f"Today {words}"})
    assert res.status_code == 201
    reasons = {(d["kind"], d["verdict"], d["reason"]) for d in res.json()["decisions"]}
    assert ("concern", CaptureVerdict.DROPPED, "safety_alert_open") in reasons
    with app.state.factory() as s:
        kinds = [a.kind for a in s.query(Alert).filter(Alert.family_id == family_id, Alert.member_id == elder_id)]
    assert kinds.count("scam") == 1
    assert "concern" not in kinds


def test_a_concern_without_a_safety_alert_still_reaches_the_family(env):
    client, app, family_id, elder_id, token = env
    words = "my knee hurts when I climb stairs"
    intake.set_extractor(FakeExtractor(intake.ExtractionResult(proposals=[intake.Proposal("concern", {"text": words, "her_words": words})], hold_back=set())))
    client.post(f"/v1/link/{token}/intake", json={"text": words})
    with app.state.factory() as s:
        assert s.query(Alert).filter(Alert.member_id == elder_id, Alert.kind == "concern").count() == 1


def test_need_texts_come_back_in_the_reader_language(env):
    client, app, family_id, elder_id, _ = env
    with app.state.factory() as s:
        need = Need(family_id=family_id, member_id=elder_id, text="আমার দুধ লাগবে")
        english = Need(family_id=family_id, member_id=elder_id, text="milk")
        s.add_all([need, english])
        s.commit()
        need_id, english_id = need.id, english.id
    set_translator(TaggedTranslator())
    body = client.get(f"/v1/families/{family_id}/needs/in/hi-IN").json()
    assert body["texts"][str(need_id)] == "[bn-IN>hi-IN] আমার দুধ লাগবে"
    assert body["texts"][str(english_id)] == "[en-IN>hi-IN] milk"
    same = client.get(f"/v1/families/{family_id}/needs/in/bn-IN").json()
    assert str(need_id) not in same["texts"]


def test_need_texts_refuse_an_unknown_language(env):
    client, _, family_id, _, _ = env
    assert client.get(f"/v1/families/{family_id}/needs/in/xx-IN").status_code == 422
