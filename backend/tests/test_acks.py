import pytest

from app.reminders.acks import Ack, classify


@pytest.mark.parametrize(
    "text",
    [
        "Haan, thank you",
        "theek hai",
        "Thik hai beta",
        "sari",
        "sheri",
        "athe, kazhichu",
        "ശരി",
        "അതെ കഴിച്ചു",
        "saramilla",
        "हाँ ले लिया",
        "ठीक है",
        "சரி",
        "ஆமா எடுத்துட்டேன்",
        "Yes, I took it after breakfast",
        "le liya na",
        "ok ok",
        "Thank you, no problem",
        "koi baat nahi",
    ],
)
def test_natural_acknowledgements_count_as_done(text):
    assert classify(text) == Ack.DONE


@pytest.mark.parametrize("text", ["later", "baad mein", "pinne", "പിന്നെ", "not yet", "abhi nahi", "அப்புறம்"])
def test_later(text):
    assert classify(text) == Ack.LATER


@pytest.mark.parametrize("text", ["no", "nahi liya", "illa", "ഇല്ല", "kazhichilla", "நான் எடுக்கல", "I forgot", "not taken"])
def test_no(text):
    assert classify(text) == Ack.NO


@pytest.mark.parametrize("text", ["", "   ", None, "what is the weather", "hmm"])
def test_unclear(text):
    assert classify(text) == Ack.UNCLEAR
