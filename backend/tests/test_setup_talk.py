from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import setup_talk

TODAY = date(2026, 12, 26)
SPEC = "My mother Kamala, Mysuru, speaks Kannada. BP tablet after breakfast, sugar tablet after dinner. Electricity bill on the 5th."


@pytest.fixture
def reader():
    yield
    setup_talk.set_reader(setup_talk.NullReader())


class FakeReader:
    def __init__(self, answer):
        self.answer, self.calls = answer, 0

    def read(self, system, text, tool):
        self.calls += 1
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_rules_read_the_spec_example():
    d = setup_talk.draft(SPEC, TODAY)
    assert d["source"] == "rules"
    assert d["elder"]["name"] == "Kamala"
    assert (d["elder"]["language"], d["elder"]["city"], d["elder"]["relation"]) == ("kn-IN", "Mysuru", "mother")
    assert [(m["name"], m["times"]) for m in d["medicines"]] == [("BP tablet", ["09:00"]), ("Sugar tablet", ["21:00"])]
    assert [(b["category"], b["next_due"]) for b in d["bills"]] == [("electricity", "2027-01-05")]
    assert d["questions"] == ["What is her phone number? Reminder calls need it."]


def test_rules_keep_amounts_and_both_times():
    d = setup_talk.draft("Amma Lakshmi in Pune, Marathi. Metformin 500 mg after breakfast and after dinner. Water bill on 20th, ₹1,200.", TODAY)
    assert d["elder"]["form_of_address"] == "Amma"
    assert d["medicines"][0]["times"] == ["09:00", "21:00"]
    assert d["bills"][0]["amount_paise"] == 120000


@pytest.mark.parametrize(
    "said, expected",
    [("9 am", ["09:00"]), ("9:30 pm", ["21:30"]), ("saade chhe baje shaam", ["18:30"]), ("paune saat subah", ["06:45"]), ("sava aath raat", ["20:15"]), ("raat ko", ["21:00"]), ("khali pet", ["07:30"]), ("whenever", [])],
)
def test_times_are_worked_out_in_code(said, expected):
    assert setup_talk.times_in(said) == expected


def test_due_day_rolls_to_next_month_and_clamps():
    assert setup_talk.next_due(31, date(2027, 2, 1)) == date(2027, 2, 28)
    assert setup_talk.next_due(5, date(2026, 12, 26)) == date(2027, 1, 5)
    assert setup_talk.next_due(26, date(2026, 12, 26)) == date(2026, 12, 26)


def test_model_answer_is_checked_in_code(reader):
    fake = FakeReader({
        "elder": {"name": "Kamala", "language": "Kannada", "smartphone": True},
        "medicines": [{"name": "BP tablet", "when": ["after breakfast"]}, {"name": "Vitamin D"}, {"name": ""}],
        "bills": [{"name": "Electricity", "category": "lottery", "due_day": 45, "amount_rupees": -5}],
        "unclear": ["Is the sugar tablet before or after food?"],
    })
    setup_talk.set_reader(fake)
    d = setup_talk.draft("anything", TODAY)
    assert d["source"] == "sarvam" and fake.calls == 1
    assert d["elder"]["language"] == "kn-IN" and d["elder"]["device_type"] == "smartphone"
    assert [(m["name"], m["times"]) for m in d["medicines"]] == [("BP tablet", ["09:00"]), ("Vitamin D", [])]
    assert d["bills"] == [{"name": "Electricity", "category": "other", "next_due": None, "frequency": "monthly", "amount_paise": None}]
    assert d["questions"] == [
        "What is her phone number? Reminder calls need it.",
        "When should she take the Vitamin D?",
        "Which day of the month is the Electricity due?",
        "Is the sugar tablet before or after food?",
    ]


@pytest.mark.parametrize("answer", [RuntimeError("down"), None, "not a dict"])
def test_model_failure_falls_back_to_rules_once(reader, answer):
    fake = FakeReader(answer)
    setup_talk.set_reader(fake)
    d = setup_talk.draft(SPEC, TODAY)
    assert d["source"] == "rules" and fake.calls == 1 and d["elder"]["name"] == "Kamala"


def test_api_reads_without_saving(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as client:
        client.post("/v1/clock", json={"at": "2026-12-26T10:00:00+05:30"})
        fam = client.post("/v1/families", json={"name": "Priya", "language": "en-IN"}).json()["id"]
        r = client.post(f"/v1/families/{fam}/setup/read", json={"text": SPEC})
        assert r.status_code == 200 and r.json()["elder"]["name"] == "Kamala"
        assert [m["role"] for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]] == ["me"]
        assert client.post(f"/v1/families/{fam}/setup/read", json={"text": "x" * 2000}).status_code == 422
        assert client.post("/v1/families/999/setup/read", json={"text": SPEC}).status_code == 404


def test_tamil_timing_words_and_gaps_filled_from_her_words(reader):
    said = "My mother Kamala lives in Chennai, she speaks Tamil. Amlodipine 5 mg kaalai tiffin apram, Metformin 500 mg raathiri saapadu apram."
    rules = setup_talk.draft(said, TODAY)
    assert [(m["name"], m["times"]) for m in rules["medicines"]] == [("Amlodipine 5 mg", ["09:00"]), ("Metformin 500 mg", ["21:00"])]
    setup_talk.set_reader(FakeReader({"elder": {"name": "Kamala"}, "medicines": [{"name": "Metformin 500 mg"}], "bills": []}))
    model = setup_talk.draft(said, TODAY)
    assert model["elder"]["language"] == "ta-IN" and model["medicines"][0]["times"] == ["21:00"] and model["questions"] == ["What is her phone number? Reminder calls need it."]


def test_known_parent_is_not_asked_about_again():
    d = setup_talk.draft("Thyroid tablet at 7 am.", TODAY, {"name": "Kamala", "language": "ta-IN", "phone": "+91 98400 12345"})
    assert d["questions"] == [] and d["medicines"][0]["times"] == ["07:00"]


@pytest.mark.parametrize(
    "said, expected",
    [("paune ek raat", ["00:45"]), ("paune barah dopahar", ["11:45"]), ("25 pm", []), ("raat 9 baje", ["21:00"]), ("dopahar 1 baje", ["13:00"])],
)
def test_hindi_times_land_on_the_right_half_of_the_day(said, expected):
    assert setup_talk.times_in(said) == expected


def test_a_two_word_city_is_kept_and_a_language_is_not_a_city():
    assert setup_talk.from_rules("My mother Kamala lives in New Delhi.")["elder"]["city"] == "New Delhi"
    assert "city" not in setup_talk.from_rules("My mother Kamala speaks in Tamil.")["elder"]


def test_model_bill_name_starts_with_a_capital(reader):
    setup_talk.set_reader(FakeReader({"elder": {"name": "Kamala"}, "medicines": [], "bills": [{"name": "electricity bill", "category": "electricity", "due_day": 10}]}))
    assert setup_talk.draft("anything", TODAY)["bills"][0]["name"] == "Electricity bill"
