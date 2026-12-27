import pytest

from app.services import safety
from app.services.spoken_names import said_in_script


@pytest.mark.parametrize(
    "name, text",
    [
        ("Priya", "ப்ரியாவுக்கு போன் பண்ணு"),
        ("Priya", "பிரியாவை கூப்பிடு"),
        ("Rahul", "ராகுலுக்கு போன் போடு"),
        ("Priya", "प्रिया को फोन करो"),
        ("Rahul", "राहुल को फोन"),
        ("Arjun", "அர்ஜுனுக்கு போன்"),
    ],
)
def test_a_name_written_in_her_script_is_found(name, text):
    assert said_in_script(name, text)


@pytest.mark.parametrize(
    "name, text",
    [
        ("Meera", "நான் மறந்துட்டேன்"),
        ("Priya", "பிரச்சனை இல்ல"),
        ("Rahul", "ரகசியம்"),
        ("Priya", "Priya-ku phone pannu"),
    ],
)
def test_other_words_are_not_taken_for_a_name(name, text):
    assert not said_in_script(name, text)


@pytest.mark.parametrize(
    "text",
    [
        "My chest is hurting badly",
        "chhati mein bahut dard hai",
        "நெஞ்சுல ரொம்ப வலியா இருக்கு",
        "nenju valikkuthu",
        "naan keezha vizhunthutten",
        "I slipped and fell, I can't get up",
    ],
)
def test_pain_and_falls_are_heard_however_she_words_them(text):
    assert "emergency" in safety.detect([text])


@pytest.mark.parametrize(
    "text",
    [
        "I fell asleep early yesterday",
        "enakku konjam help pannu",
        "the glass fell",
        "my fellow walkers",
        "bukhar aur sir dard hai",
        "I have seen the pain balm",
    ],
)
def test_everyday_sentences_do_not_call_112(text):
    assert "emergency" not in safety.detect([text])


@pytest.mark.parametrize("text, signal", [("The bank called and asked for my ATM PIN", "scam"), ("இனிமே போன் பண்ணாதீங்க", "stop"), ("ini phone pannatheenga", "stop")])
def test_new_scam_and_stop_phrases(text, signal):
    assert signal in safety.detect([text])
