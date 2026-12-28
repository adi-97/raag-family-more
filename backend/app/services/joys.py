import re
from datetime import datetime, timedelta
from urllib.parse import quote_plus

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import JoyLog, JoySession, Member, Role, Story
from app.services import bill_insights, closeness, music, news
from app.services.dashboard import register_section
from app.services.joys_content import ASKS, EN, GAMES, MEMORY_QUESTIONS, NEWS_LANG, PAID, RIDDLES, SAY, STEPS, STOP, YES
from app.services.translation import get_translator
from app.timeutil import IST

SESSION_TTL = timedelta(minutes=10)
STEP_LENGTH = 4
CALL_LENGTH = 6
SPOKEN_NEWS = 3
STORY_WORDS = 6
SONG_FILLER = {"i", "a", "an", "the", "me", "to", "on", "can", "you", "some", "old", "want", "would", "like", "please", "let's", "lets", "put", "is", "ஒரு", "ഒരു", "है", "कोई", "एक", "একটি", "একটা", "আমাকে", "એક", "મને", "ಒಂದು", "ನನಗೆ", "मला", "ଗୋଟିଏ", "ମୋତେ", "ਇੱਕ", "ਮੈਨੂੰ", "ఒక", "నాకు",
               "today", "good", "nice", "something", "any", "tell", "sing", "for", "my", "now",
               "இன்னைக்கு", "இன்று", "எனக்கு", "நல்ல", "ஏதாவது", "சொல்லு", "சொல்லுங்க", "ஒண்ணு",
               "inniki", "innaikku", "enakku", "nalla", "edhavadhu", "ethavathu", "sollu", "sollunga", "onnu",
               "आज", "मुझे", "अच्छा", "अच्छी", "कुछ", "सुनाओ", "aaj", "mujhe", "accha", "achha", "acchi", "kuch", "koi", "sunao"}
SONG_STEMS = ("hear", "listen", "play", "kelk", "kelu", "podu", "suna", "suno", "baja", "கேட்க", "கேள", "போடு", "பாடு", "सुन", "बजा", "गा", "കേൾ", "ഇട", "പാട", "কেল", "শুন", "শোন", "বাজা", "গাও", "સાંભળ", "વગાડ", "ಕೇಳ", "ಹಾಕ", "ಹಾಡ", "ऐक", "लाव", "वाजव", "ଶୁଣ", "ବଜା", "ଲଗା", "ଗାଅ", "ਸੁਣ", "ਲਾ", "ਵਜਾ", "వినా", "వేయ", "పెట్ట", "పాడ")
def _has(text: str, words) -> bool:
    return any(w in text for w in words)


def _local(table: dict, language: str) -> str:
    if language in table:
        return table[language]
    return get_translator().translate(table[EN], EN, language) or table[EN]


def say(key: str, language: str, **values) -> str:
    return _local(SAY[key], language).format(**values)


def game_of(text: str) -> str | None:
    low = text.lower()
    return next((name for name, words in GAMES.items() if _has(low, words)), None)


def intent_of(text: str) -> str | None:
    if game_of(text):
        return "game"
    low = text.lower()
    return next((name for name, words in ASKS.items() if _has(low, words)), None)


def _riddle(index: int, language: str) -> tuple[str, tuple[str, ...]]:
    entry = RIDDLES[index % len(RIDDLES)]
    if language in entry:
        return entry[language]
    question, answers = entry[EN]
    return _local({EN: question}, language), answers


def _count(session: Session, elder: Member, activity: str) -> int:
    return session.scalar(select(func.count()).select_from(JoyLog).where(JoyLog.elder_id == elder.id, JoyLog.activity == activity)) or 0


GIVE_UP = (
    "don't know", "dont know", "tell me", "give up", "தெரியல", "தெரியாது", "நீயே சொல்லு", "நீங்களே சொல்லுங்க", "पता नहीं", "नहीं पता", "बता दो", "तुम बताओ",
    "അറിയില്ല", "പറഞ്ഞു താ", "জানি না", "বলে দাও", "ખબર નથી", "કહી દો", "ಗೊತ್ತಿಲ್ಲ", "ಹೇಳಿ ಬಿಡು", "माहीत नाही", "सांग ना", "ଜାଣିନି", "କହିଦିଅ", "ਪਤਾ ਨਹੀਂ", "ਦੱਸ ਦਿਓ", "తెలియదు", "చెప్పేయ్",
)


def agrees(text: str) -> bool:
    return _matches(text, YES)


def _matches(text: str, answers) -> bool:
    low = text.lower()
    for answer in answers:
        word = answer.lower()
        if word.isascii() and re.search(rf"\b{re.escape(word)}\b", low):
            return True
        if not word.isascii() and word in low:
            return True
    return False


def _log(session: Session, elder: Member, activity: str, now: datetime, finished: bool = False) -> None:
    session.add(JoyLog(family_id=elder.family_id, elder_id=elder.id, activity=activity, finished=finished, at=now))


def _turn(text: str, activity: str, open_: bool, link: dict | None = None) -> dict:
    out = {"reply": text, "joy": {"activity": activity, "open": open_}}
    if link:
        out["link"] = link
    return out


def _keep(session: Session, elder: Member, activity: str, state: dict, now: datetime) -> None:
    row = session.get(JoySession, elder.id) or JoySession(elder_id=elder.id)
    row.activity, row.state, row.updated_at = activity, state, now
    session.add(row)


def _end(session: Session, elder: Member) -> None:
    row = session.get(JoySession, elder.id)
    if row is not None:
        session.delete(row)


def _start_riddle(session, elder, text, language, now, detail=""):
    start = _count(session, elder, "riddle")
    _log(session, elder, "riddle", now)
    _keep(session, elder, "riddle", {"index": start, "asked": 1, "tries": 0, "more": False}, now)
    return _turn(_riddle(start, language)[0], "riddle", True)


def _answer_riddle(session, elder, state, text, language, now):
    if state["more"]:
        if not agrees(text):
            _end(session, elder)
            return _turn(say("bye", language), "riddle", False)
        if state["asked"] >= len(RIDDLES):
            _end(session, elder)
            return _turn(say("riddles_done", language), "riddle", False)
        index = state["index"] + 1
        _log(session, elder, "riddle", now)
        _keep(session, elder, "riddle", {"index": index, "asked": state["asked"] + 1, "tries": 0, "more": False}, now)
        return _turn(_riddle(index, language)[0], "riddle", True)
    question, answers = _riddle(state["index"], language)
    if _matches(text, answers):
        _keep(session, elder, "riddle", {**state, "more": True}, now)
        _finish(session, elder)
        return _turn(f"{say('right', language)} {say('another', language)}", "riddle", True)
    if state["tries"] == 0 and not _matches(text, GIVE_UP):
        _keep(session, elder, "riddle", {**state, "tries": 1}, now)
        return _turn(f"{say('try_again', language)} {question}", "riddle", True)
    _keep(session, elder, "riddle", {**state, "more": True}, now)
    return _turn(f"{say('answer_was', language, answer=answers[0])} {say('another', language)}", "riddle", True)


def _finish(session: Session, elder: Member) -> None:
    row = session.scalars(select(JoyLog).where(JoyLog.elder_id == elder.id).order_by(JoyLog.id.desc()).limit(1)).first()
    if row is not None:
        row.finished = True


def _start_memory(session, elder, text, language, now, detail=""):
    index = session.scalar(select(func.count()).select_from(Story).where(Story.elder_id == elder.id, Story.kind == "memory")) or 0
    question = _local(MEMORY_QUESTIONS[index % len(MEMORY_QUESTIONS)], language)
    _log(session, elder, "memory", now)
    _keep(session, elder, "memory", {"question": question}, now)
    return _turn(question, "memory", True)


def _answer_memory(session, elder, state, text, language, now):
    closeness.save_story(session, elder, text.strip(), "memory", now, question=state["question"])
    _finish(session, elder)
    _end(session, elder)
    return _turn(say("memory_thanks", language), "memory", False)


def _story_link(language: str) -> dict:
    return {"url": "#stories", "label": say("story_record", language)}


def _save_story(session, elder, text, language, now):
    closeness.save_story(session, elder, text.strip(), "story", now)
    _finish(session, elder)
    _end(session, elder)
    return _turn(say("story_thanks", language), "story", False, _story_link(language))


def _start_story(session, elder, text, language, now, detail=""):
    _log(session, elder, "story", now)
    if len(detail.split()) >= STORY_WORDS:
        return _save_story(session, elder, detail, language, now)
    _keep(session, elder, "story", {}, now)
    return _turn(say("story_go", language), "story", True, _story_link(language))


def _answer_story(session, elder, state, text, language, now):
    if len(text.split()) < STORY_WORDS:
        _keep(session, elder, "story", state, now)
        return _turn(say("story_go", language), "story", True, _story_link(language))
    return _save_story(session, elder, text, language, now)


def _start_recipe(session, elder, text, language, now, detail=""):
    _log(session, elder, "recipe", now)
    _keep(session, elder, "recipe", {"dish": None}, now)
    return _turn(say("recipe_name", language), "recipe", True)


def _answer_recipe(session, elder, state, text, language, now):
    if state["dish"] is None:
        dish = text.strip()[:80]
        _keep(session, elder, "recipe", {"dish": dish}, now)
        return _turn(say("recipe_steps", language, dish=dish), "recipe", True)
    closeness.save_story(session, elder, text.strip(), "recipe", now, question=state["dish"])
    _finish(session, elder)
    _end(session, elder)
    return _turn(say("recipe_thanks", language, dish=state["dish"]), "recipe", False)


def _news_link(language: str) -> dict:
    hl = NEWS_LANG.get(language, "en")
    return {"url": f"https://news.google.com/?hl={hl}-IN&gl=IN&ceid=IN:{hl}", "label": say("open", language)}


def _start_news(session, elder, text, language, now, detail=""):
    _log(session, elder, "news", now, finished=True)
    told = " ".join(f"{i}. {h.title}." for i, h in enumerate(news.headlines(language)[:SPOKEN_NEWS], 1))
    return _turn(f"{say('news', language)} {told}".strip(), "news", False, _news_link(language))


def _song_query(text: str) -> str:
    words = [w for w in re.split(r"[\s,.!?]+", text) if w]
    return " ".join(w for w in words if not _filler(w.lower()))


def _filler(word: str) -> bool:
    return word in SONG_FILLER or word.startswith(SONG_STEMS) or _has(word, ASKS["song"])


def _play(session, elder, song: str, language: str, now: datetime, kind: str | None = None) -> dict:
    _log(session, elder, "song", now, finished=True)
    tracks = music.queue_for(session, elder, song, kind, language)
    named = say(f"song_{kind}", language) if kind else song
    if not tracks:
        url = f"https://www.youtube.com/results?search_query={quote_plus((song or named) + ' song')}"
        return _turn(say("song_play", language, song=named), "song", False, {"url": url, "label": say("open", language)})
    return _turn(say("song_play", language, song=named), "song", False) | {"music": music.music_out(tracks, song)}


def _start_song(session, elder, text, language, now, detail=""):
    kind = music.kind_of(text, detail)
    named = detail.strip()[:80]
    if kind == music.FAVOURITES or (kind and named.lower() in ("", music.DEVOTIONAL)):
        return _play(session, elder, "", language, now, kind)
    song = named or _song_query(text)
    if song:
        return _play(session, elder, song, language, now)
    _keep(session, elder, "song", {}, now)
    return _turn(say("song_which", language), "song", True)


def _answer_song(session, elder, state, text, language, now):
    _end(session, elder)
    kind = music.kind_of(text)
    return _play(session, elder, "" if kind else text.strip()[:80], language, now, kind)


def _bill_items(session, elder, now: datetime) -> list[dict]:
    today = now.astimezone(IST).date()
    return bill_insights.insights(session, elder.family_id, today, elder.id) or bill_insights.insights(session, elder.family_id, today)


def _bill_turn(session, elder, items: list[dict], index: int, language: str, now: datetime) -> dict:
    _keep(session, elder, "bills", {"index": index}, now)
    more = say("bills_more" if index < len(items) - 1 else "bills_last", language)
    return _turn(f"{index + 1}/{len(items)}. {bill_insights.spoken(items[index], language)} {more}", "bills", True) | {"steps": {"at": index + 1, "of": len(items)}}


def _start_bills(session, elder, text, language, now, detail=""):
    if _matches(text, PAID):
        return None
    _log(session, elder, "bills", now)
    items = _bill_items(session, elder, now)
    if not items:
        return _turn(say("bills_none", language), "bills", False)
    return _bill_turn(session, elder, items, 0, language, now)


def _answer_bills(session, elder, state, text, language, now):
    items = _bill_items(session, elder, now)
    if not items:
        _end(session, elder)
        return _turn(say("bills_none", language), "bills", False)
    index = min(int(state.get("index", 0)), len(items) - 1)
    step = len(text.split()) <= STEP_LENGTH
    if step and _matches(text, STEPS["back"]):
        return _bill_turn(session, elder, items, max(0, index - 1), language, now)
    if step and _matches(text, STEPS["again"]):
        return _bill_turn(session, elder, items, index, language, now)
    if step and (_matches(text, STEPS["next"]) or agrees(text)):
        if index + 1 >= len(items):
            _end(session, elder)
            _log(session, elder, "bills", now, finished=True)
            return _turn(say("bills_done", language), "bills", False)
        return _bill_turn(session, elder, items, index + 1, language, now)
    found = bill_insights.answer_for(session, elder.family_id, text, now.astimezone(IST).date(), language, items)
    if found:
        _keep(session, elder, "bills", {"index": index}, now)
        return _turn(f"{found} {say('bills_more', language)}", "bills", True)
    return None


def _start_game(session, elder, text, language, now, detail=""):
    kind = game_of(text) or "tictactoe"
    _log(session, elder, "game", now)
    url = f"/games?g={kind}&t={elder.link_token}" if elder.link_token else f"/games?g={kind}"
    return _turn(say("game", language), "game", False, {"url": url, "label": say("open", language)})


def log_game(session: Session, elder: Member, kind: str, now: datetime) -> None:
    _log(session, elder, kind, now, finished=True)


FLOWS = {
    "game": (_start_game, None),
    "riddle": (_start_riddle, _answer_riddle),
    "memory": (_start_memory, _answer_memory),
    "story": (_start_story, _answer_story),
    "recipe": (_start_recipe, _answer_recipe),
    "news": (_start_news, None),
    "song": (_start_song, _answer_song),
    "bills": (_start_bills, _answer_bills),
}


def _asked(row: JoySession, language: str) -> str:
    state = row.state or {}
    if row.activity == "memory":
        return state.get("question", "")
    if row.activity == "story":
        return say("story_go", language)
    if row.activity == "riddle":
        return say("another", language) if state.get("more") else _riddle(state["index"], language)[0]
    if row.activity == "recipe":
        return say("recipe_name", language) if state.get("dish") is None else say("recipe_steps", language, dish=state["dish"])
    if row.activity == "bills":
        return say("bills_more", language)
    return ""


def open_activity(session: Session, elder: Member, now: datetime, language: str) -> dict | None:
    row = session.get(JoySession, elder.id)
    if row is None or now - row.updated_at > SESSION_TTL:
        return None
    return {"activity": row.activity, "asked": _asked(row, language)}


def end_activity(session: Session, elder: Member) -> None:
    _end(session, elder)


def joy_reply(session: Session, elder: Member, text: str, now: datetime, language: str) -> dict | None:
    if elder.role != Role.ELDER or not text.strip():
        return None
    row = session.get(JoySession, elder.id)
    if closeness.wants_call(text, language) and (row is None or len(text.split()) <= CALL_LENGTH):
        _end(session, elder)
        return None
    if row is not None and now - row.updated_at > SESSION_TTL:
        session.delete(row)
        row = None
    if row is None:
        return None
    if _matches(text, STOP):
        activity = row.activity
        session.delete(row)
        return _turn(say("bye", language), activity, False)
    return FLOWS[row.activity][1](session, elder, row.state, text, language, now)


def joy_start(session: Session, elder: Member, text: str, now: datetime, language: str) -> dict | None:
    if elder.role != Role.ELDER or not text.strip():
        return None
    activity = intent_of(text)
    return FLOWS[activity][0](session, elder, text, language, now) if activity else None


def week_summary(session: Session, family_id: int, now: datetime) -> list[dict]:
    since = now - timedelta(days=7)
    rows = session.execute(
        select(JoyLog.elder_id, JoyLog.activity, func.count())
        .where(JoyLog.family_id == family_id, JoyLog.at >= since)
        .group_by(JoyLog.elder_id, JoyLog.activity)
    ).all()
    found: dict[int, dict] = {}
    for elder_id, activity, count in rows:
        found.setdefault(elder_id, {"elder_id": elder_id, "activities": {}})["activities"][activity] = count
    return list(found.values())


def register() -> None:
    closeness.register_chat_rule(joy_reply)
    closeness.register_chat_rule(joy_start)
    register_section("joys", week_summary)
