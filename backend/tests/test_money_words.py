import pytest

from app.services.intake import rule_extract


def paise(said):
    return [p.args["amount_paise"] for p in rule_extract(said, []).proposals if p.kind == "expense"]


@pytest.mark.parametrize(
    "said, amount",
    [
        ("spent ₹1,250 on groceries", 125000),
        ("paid rs 1,25,000 for the operation", 12500000),
        ("paid ₹12,500.75 rent", 1250075),
        ("spent rs.450.50 on medicine", 45050),
        ("spent 500 rupees on vegetables", 50000),
        ("paid ₹ 80 for auto", 8000),
        ("kharch 2000", 200000),
        ("cost ₹1250", 125000),
    ],
)
def test_spoken_amounts_become_whole_paise(said, amount):
    assert paise(said) == [amount]
    assert all(isinstance(p, int) for p in paise(said))


def test_no_amount_no_expense():
    assert paise("I feel fine today") == []


def test_a_comma_after_the_amount_is_just_punctuation():
    assert paise("Bought Amma's tablets for ₹240, calling her now") == [24000]
    assert paise("spent ₹1,250, then went home") == [125000]
