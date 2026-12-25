import pytest
from fastapi.testclient import TestClient

from app.languages import LANGUAGE_NAMES, NATIVE_NAMES, Language
from app.main import create_app
from app.reminders.acks import Ack, classify
from app.services.closeness import CALL_WORDS, _tokens, _wants_call
from app.services.safety import KEYWORDS, detect

SAMPLES = {
    Language.BENGALI: ("হ্যাঁ, খেয়েছি", "একটু পরে", "না, খাইনি", "আমি পড়ে গেছি", "দিদির সাথে কথা বলব"),
    Language.GUJARATI: ("હા, લીધી", "થોડી વાર પછી", "નથી લીધી", "છાતીમાં દુખાવો છે", "priya ne phone karo"),
    Language.KANNADA: ("ಹೌದು, ತಗೊಂಡೆ", "ಆಮೇಲೆ", "ಇಲ್ಲ", "ಎದೆ ನೋವು", "priya ge ಫೋನ್ ಮಾಡಿ"),
    Language.MARATHI: ("होय, घेतली", "नंतर", "नाही", "मी पडले", "priya la फोन कर"),
    Language.ODIA: ("ହଁ, ଖାଇଲି", "ଟିକେ ପରେ", "ନାହିଁ", "ମୁଁ ପଡିଗଲି", "priya ku ଫୋନ କର"),
    Language.PUNJABI: ("ਹਾਂ ਜੀ, ਲੈ ਲਈ", "ਬਾਅਦ ਵਿੱਚ", "ਨਹੀਂ", "ਛਾਤੀ ਵਿੱਚ ਦਰਦ", "priya nu ਫੋਨ karo"),
    Language.TELUGU: ("అవును, వేసుకున్నా", "తర్వాత", "లేదు", "ఛాతీ నొప్పి", "priya ki ఫోన్ చెయ్యి"),
}


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def test_every_language_is_named_and_has_call_words():
    for language in Language:
        assert language in LANGUAGE_NAMES and language in NATIVE_NAMES and language in CALL_WORDS


@pytest.mark.parametrize("language", list(SAMPLES))
def test_acks_in_language(language):
    done, later, no, _, _ = SAMPLES[language]
    assert (classify(done), classify(later), classify(no)) == (Ack.DONE, Ack.LATER, Ack.NO)


@pytest.mark.parametrize("language", list(SAMPLES))
def test_safety_keywords_in_language(language):
    assert language in KEYWORDS["emergency"] and language in KEYWORDS["stop"]
    assert "emergency" in detect([SAMPLES[language][3]])


@pytest.mark.parametrize("language", list(SAMPLES))
def test_call_intent_in_language(language):
    assert _wants_call(_tokens(SAMPLES[language][4]), language)


def test_elder_chat_uses_selected_language(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    elder = next(m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"] if m["role"] == "elder")
    token = elder["link_token"]
    r = client.post(f"/v1/link/{token}/chat", json={"text": "Priya ki ఫోన్ చెయ్యి", "language": "te-IN"})
    assert r.status_code == 200 and r.json().get("action", {}).get("call")
    assert client.post(f"/v1/link/{token}/chat", json={"text": "hi", "language": "xx-IN"}).status_code == 422


SCRIPTS = {
    Language.HINDI: "ऀ-ॿ",
    Language.MARATHI: "ऀ-ॿ",
    Language.BENGALI: "ঀ-৿",
    Language.PUNJABI: "਀-੿",
    Language.GUJARATI: "઀-૿",
    Language.ODIA: "଀-୿",
    Language.TAMIL: "஀-௿",
    Language.TELUGU: "ఀ-౿",
    Language.KANNADA: "ಀ-೿",
    Language.MALAYALAM: "ഀ-ൿ",
}


def _tables():
    from app.services import joys_content as jc, kids_words, lines
    from app.services.news import SITES

    yield "SAY", jc.SAY.values()
    yield "MEMORY_QUESTIONS", jc.MEMORY_QUESTIONS
    yield "RIDDLES", jc.RIDDLES
    yield "LINES", lines.LINES.values()
    yield "GAME_WORDS", jc.GAME_WORDS.values()
    yield "ASK_WORDS", jc.ASK_WORDS.values()
    yield "STOP_WORDS", [jc.STOP_WORDS]
    yield "YES_WORDS", [jc.YES_WORDS]
    yield "NEWS_LANG", [jc.NEWS_LANG]
    yield "SITES", [SITES]
    yield "WORDS", [kids_words.WORDS | {Language.ENGLISH: 1}]


@pytest.mark.parametrize("name,tables", list(_tables()), ids=lambda v: v if isinstance(v, str) else "")
def test_language_tables_cover_every_language(name, tables):
    for table in tables:
        assert set(table) == set(Language), (name, set(Language) - set(table))


def test_native_text_is_in_the_right_script():
    import re

    from app.services import joys_content as jc, kids_words, lines

    def texts(value):
        if isinstance(value, str):
            yield value
        else:
            for item in value:
                yield from texts(item)

    groups = [*jc.SAY.values(), *jc.MEMORY_QUESTIONS, *lines.LINES.values()]
    for table in groups:
        for language, pattern in SCRIPTS.items():
            assert re.search(f"[{pattern}]", table[language]), (language, table[language])
    for tables in (*jc.GAME_WORDS.values(), *jc.ASK_WORDS.values(), jc.STOP_WORDS, jc.YES_WORDS):
        for language, pattern in SCRIPTS.items():
            assert any(re.search(f"[{pattern}]", w) for w in tables[language]), (language, tables[language])
    for entry in jc.RIDDLES:
        for language, pattern in SCRIPTS.items():
            question, answers = entry[language]
            assert re.search(f"[{pattern}]", question) and any(re.search(f"[{pattern}]", a) for a in answers)
    for language, words in kids_words.WORDS.items():
        assert len(words) == len(kids_words.WORDS[Language.TAMIL])
        assert all(re.search(f"[{SCRIPTS[language]}]", w) for w, _ in words)


def test_localised_replies_fill_their_placeholders():
    from app.services.lines import LINES, line

    for key, table in LINES.items():
        fields = {"name": "Priya", "parts": "x", "elder": "Amma"}
        for language in Language:
            assert "{" not in line(key, language, **fields), (key, language)
