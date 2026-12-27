from datetime import date

import pytest

from app.services import bill_insights as bi
from app.models import Bill

TODAY = date(2026, 12, 25)
NAMES = {1: "Priya", 2: "Rahul"}


def bill(id, name, category, amount, due, payer=1, frequency="monthly", paid_on=None, paid=None):
    return Bill(
        id=id, family_id=1, home_member_id=9, payer_id=payer, name=name, category=category, amount_paise=amount,
        frequency=frequency, next_due=due, remind_days_before=2, last_paid_on=paid_on, last_paid_paise=paid,
        active=True, archived=False,
    )


def sample():
    return [
        bill(1, "Electricity", "electricity", 185_000, date(2026, 12, 20)),
        bill(2, "Internet", "internet", 69_900, date(2026, 12, 26), payer=2),
        bill(3, "Water", "water", 32_000, date(2027, 1, 5)),
        bill(4, "Cooking gas", "gas", 90_000, date(2026, 12, 30), paid_on=date(2026, 12, 1), paid=120_000),
    ]


def keys(items):
    return [i["key"] for i in items]


def test_ordering_and_overdue():
    items = bi.build(sample(), NAMES, TODAY)
    ks = keys(items)
    assert ks[0] == "overdue:1"
    assert items[0]["tone"] == "bad" and items[0]["values"]["days"] == 5 and items[0]["amount_paise"] == 185_000
    assert ks.index("due_tomorrow:2") < ks.index("month_total") < ks.index("due_soon:3")
    assert "clear" not in ks
    for item in items:
        assert {"key", "tone", "icon", "title", "detail", "plain", "bill_id", "amount_paise", "values"} <= set(item)


def test_due_soon_and_charge_change():
    items = {i["key"]: i for i in bi.build(sample(), NAMES, TODAY)}
    assert items["due_soon:4"]["tone"] == "warn"
    up = items["charge_up:4"]
    assert up["values"]["pct"] == 33 and up["amount_paise"] == 120_000
    small = sample()
    small[3].last_paid_paise = 95_000
    assert "charge_up:4" not in keys(bi.build(small, NAMES, TODAY))
    small[3].last_paid_paise = 60_000
    assert "charge_down:4" in keys(bi.build(small, NAMES, TODAY))


def test_month_total_and_payers():
    items = {i["key"]: i for i in bi.build(sample(), NAMES, TODAY)}
    assert items["month_total"]["amount_paise"] == 185_000 + 69_900 + 90_000
    assert items["monthly_spend"]["amount_paise"] == 185_000 + 69_900 + 32_000 + 90_000
    assert keys([items["biggest:1"]]) == ["biggest:1"]
    assert items["payer:1"]["values"]["count"] == 3 and items["payer:2"]["values"]["who"] == "Rahul"


def test_all_clear():
    items = bi.build([bill(1, "Water", "water", 32_000, date(2027, 2, 20))], NAMES, TODAY)
    assert items[0]["key"] == "clear" and items[0]["tone"] == "ok"
    assert "payer:1" not in keys(items)


@pytest.mark.parametrize("lang", bi.LANGUAGES)
def test_spoken_every_language(lang):
    items = bi.build(sample(), NAMES, TODAY)
    for item in items:
        text = bi.spoken(item, lang)
        assert text and "{" not in text
    first = bi.spoken(items[0], lang)
    assert "₹1,850" in first and "Electricity" in first


def test_spoken_languages_differ():
    item = bi.build(sample(), NAMES, TODAY)[0]
    texts = {bi.spoken(item, lang) for lang in bi.LANGUAGES}
    assert len(texts) == 11
    assert "1 day" in bi.spoken({**item, "values": {**item["values"], "days": 1}}, "en")


def asked(text, lang="en"):
    return bi.answer(text, bi.build(sample(), NAMES, TODAY), lang)


def test_answer_rules_english():
    assert "Electricity" in asked("which bill is overdue?")
    assert "₹3,449" in asked("what is the total this month")
    assert "Internet" in asked("when is the internet bill due")
    assert "Electricity" in asked("what is my biggest bill")
    assert "33 percent" in asked("did the gas bill go up")
    assert "Priya" in asked("who pays")
    assert asked("tell me a joke") is None


def test_answer_tamil_and_hindi():
    ta = asked("கரண்ட் பில் எப்போ கட்டணும்", "ta")
    assert "Electricity" in ta and "தாமதமாகிவிட்டது" in ta
    ta_total = asked("மொத்தம் எவ்வளவு", "ta")
    assert "₹" in ta_total and "மொத்தம்" in ta_total
    hi = asked("बिजली का बिल कब देना है", "hi")
    assert "Electricity" in hi and "बकाया" in hi
    assert "कुल" in asked("कुल कितना भरना है", "hi")
    assert "बकाया" in asked("कौन सा बिल बकाया है", "hi")


def test_answer_no_overdue():
    items = bi.build([bill(1, "Water", "water", 32_000, date(2027, 2, 20))], NAMES, TODAY)
    assert bi.answer("any overdue?", items, "en") == "No bill is overdue."


@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    return client.post("/v1/demo/seed").json()["id"]


def test_endpoints(client, fam):
    r = client.get(f"/v1/families/{fam}/bills/insights?language=ta")
    assert r.status_code == 200
    items = r.json()["items"]
    assert items and all(i["spoken"] for i in items)
    assert items[0]["key"].startswith("due_tomorrow")
    en = client.get(f"/v1/families/{fam}/bills/insights?language=xx").json()["items"]
    assert en[0]["spoken"] == en[0]["plain"]
    ask = client.post(f"/v1/families/{fam}/bills/ask", json={"question": "மொத்தம் எவ்வளவு", "language": "ta"})
    assert ask.status_code == 200 and "₹" in ask.json()["answer"]
    assert client.post(f"/v1/families/{fam}/bills/ask", json={"question": "hello", "language": "en"}).json() == {"answer": None}
    assert client.get("/v1/families/9999/bills/insights").status_code == 404
