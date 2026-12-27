import pytest



def without_slip(body):
    body.pop("work_slip", None)
    return body


@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    return client.post("/v1/demo/seed").json()["id"]


@pytest.fixture
def chat(client, fam):
    rows = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    token = next(m["link_token"] for m in rows if m["role"] == "elder")
    return lambda text, language="en-IN": without_slip(client.post(f"/v1/link/{token}/chat", json={"text": text, "language": language}).json())


def joys(client, fam):
    return client.get(f"/v1/families/{fam}/dashboard").json()["joys"]


def stories(client, fam):
    return client.get(f"/v1/families/{fam}/stories").json()


def test_nothing_starts_unless_she_asks(chat, client, fam):
    assert "joy" not in chat("Call Priya")
    assert joys(client, fam) == []


def test_riddle_right_then_another_then_stop(chat, client, fam):
    first = chat("Tell me a riddle")
    assert first["joy"] == {"activity": "riddle", "open": True}
    assert "neck" in first["reply"]
    assert chat("is it a bottle?")["reply"].startswith("Correct")
    second = chat("yes")
    assert "coconut" not in second["reply"].lower() and second["joy"]["open"]
    assert chat("stop") == {"reply": "All right. Call me whenever you like.", "joy": {"activity": "riddle", "open": False}}
    week = joys(client, fam)[0]["activities"]
    assert week["riddle"] == 2


def test_riddle_wrong_twice_reveals_answer(chat):
    chat("puzzle please")
    assert chat("a cup")["reply"].startswith("Not quite")
    assert "The answer is: bottle." in chat("a pot")["reply"]
    assert chat("no thanks")["joy"]["open"] is False


def test_tamil_riddle_in_tamil(chat):
    first = chat("ஒரு விடுகதை சொல்லு", "ta-IN")
    assert "கழுத்து" in first["reply"]
    assert chat("குப்பி", "ta-IN")["reply"].startswith("சரியான")


def test_memory_is_saved_for_the_family(chat, client, fam):
    q = chat("I want to share a memory")
    assert q["joy"]["open"] and q["reply"].endswith("?")
    done = chat("We played pallanguzhi under the neem tree with my cousins.")
    assert done["joy"]["open"] is False
    memory = next(s for s in stories(client, fam) if s["kind"] == "memory")
    assert "pallanguzhi" in memory["text"]
    assert memory["question"] == q["reply"]


def test_recipe_two_steps(chat, client, fam):
    assert "Which dish" in chat("Can I give you a recipe?")["reply"]
    assert "rasam" in chat("Tomato rasam")["reply"]
    assert chat("Boil tamarind water, add tomato, pepper and jeera, then temper with mustard.")["joy"]["open"] is False
    recipe = next(s for s in stories(client, fam) if s["kind"] == "recipe")
    assert recipe["question"] == "Tomato rasam"


def test_news_opens_in_her_language(chat):
    r = chat("செய்தி படி", "ta-IN")
    assert r["link"]["url"].startswith("https://news.google.com/?hl=ta-IN")
    assert r["joy"]["open"] is False


def test_song_named_plays_at_once_or_asks(chat):
    r = chat("play MS Subbulakshmi song")
    assert "subbulakshmi" in r["link"]["url"].lower()
    assert chat("I want to hear a song")["reply"] == "Which song or singer would you like?"
    assert "youtube.com" in chat("Kurai Ondrum Illai")["link"]["url"]


def test_a_short_call_request_ends_a_game(chat):
    chat("riddle")
    r = chat("call Priya")
    assert "joy" not in r


def test_long_answer_mentioning_talk_stays_in_memory(chat, client, fam):
    chat("tell me a memory question")
    r = chat("My father would talk to the whole village every evening at the temple steps")
    assert r["joy"]["activity"] == "memory"


@pytest.mark.parametrize("text,language", [("பாட்டு கேட்கணும்", "ta-IN"), ("कोई गाना सुनाओ", "hi-IN"), ("ഒരു പാട്ട് കേൾക്കണം", "ml-IN"), ("play some music", "en-IN")])
def test_bare_song_asks_ask_which(chat, text, language):
    assert chat(text, language)["joy"] == {"activity": "song", "open": True}


@pytest.mark.parametrize("text,language,game", [
    ("let's play sudoku", "en-IN", "sudoku"),
    ("குறுக்கெழுத்து விளையாடலாம்", "ta-IN", "crossword"),
    ("மல்லிகைத் தோட்டம் விளையாடணும்", "ta-IN", "garden"),
    ("let's play jasmine garden", "en-IN", "garden"),
    ("कोई खेल खेलें", "hi-IN", "tictactoe"),
    ("നമുക്ക് കളിക്കാം", "ml-IN", "tictactoe"),
])
def test_games_open_only_when_asked(chat, text, language, game):
    r = chat(text, language)
    assert r["joy"] == {"activity": "game", "open": False}
    assert r["link"]["url"].startswith(f"/games?g={game}&t=")


def test_riddle_play_word_still_means_riddle(chat):
    assert chat("விடுகதை விளையாடலாம்", "ta-IN")["joy"]["activity"] == "riddle"


def test_game_wins_reach_the_family(client, fam, chat):
    rows = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    token = next(m["link_token"] for m in rows if m["role"] == "elder")
    assert client.post(f"/v1/link/{token}/games/won", json={"game": "sudoku"}).status_code == 204
    assert client.post(f"/v1/link/{token}/games/won", json={"game": "chess"}).status_code == 422
    assert client.post("/v1/link/nope/games/won", json={"game": "sudoku"}).status_code == 404
    assert joys(client, fam)[0]["activities"] == {"sudoku": 1}


def test_news_reads_out_the_top_headlines(chat, monkeypatch):
    from app.services import news

    monkeypatch.setattr(news, "headlines", lambda language: [news.Headline(f"செய்தி {i}", "Dinamani", "https://x.in") for i in range(5)])
    r = chat("இன்னைக்கு செய்தி சொல்லு")
    assert "1. செய்தி 0." in r["reply"] and "3. செய்தி 2." in r["reply"] and "செய்தி 3" not in r["reply"]


@pytest.mark.parametrize(
    "said, query",
    [
        ("இன்னைக்கு எனக்கு ஒரு நல்ல பாட்டு சொல்லு", ""),
        ("aaj mujhe koi accha gaana sunao", ""),
        ("play some good songs today", ""),
        ("Play Kanmani Anbodu", "Kanmani Anbodu"),
    ],
)
def test_song_titles_keep_only_the_song(said, query):
    from app.services.joys import _song_query

    assert _song_query(said) == query
