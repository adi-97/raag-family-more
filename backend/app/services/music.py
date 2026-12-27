import json
import os
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.languages import LANGUAGE_NAMES, Language
from app.models import Member
from app.models.favourites import Favourite
from app.services.favourites import search_url, video_id

QUEUE = 8
TIMEOUT_SECONDS = 4
SEARCH = "https://www.googleapis.com/youtube/v3/search"
WATCH = "https://www.youtube.com/watch?v={id}"
FAVOURITES = "favourites"
DEVOTIONAL = "devotional"
MUSIC_KINDS = ("song", "bhajan")
FAVOURITE_WORDS = (
    "favourite", "favorite", "my songs", "fav ",
    "பிடித்த", "புடிச்ச", "பிடிச்ச", "pidicha", "pidiththa",
    "पसंद", "पसंदीदा", "pasand", "मनपसंद", "आवडत", "आवडी", "aavdat",
    "ഇഷ്ട", "ishta", "প্রিয়", "priyo", "મનપસંદ", "ગમત", "ಇಷ್ಟ", "ishtada", "ପସନ୍ଦ", "ପ୍ରିୟ", "ਪਸੰਦ", "ఇష్ట",
)
DEVOTIONAL_WORDS = (
    "devotional", "bhajan", "bhakti", "kirtan", "god song", "temple song", "suprabhatam", "slokam", "stotram",
    "பக்தி", "சாமி பாட்டு", "சாமி பாடல்", "சுப்ரபாதம்", "ஸ்லோகம்", "bakthi", "saami paattu",
    "भजन", "भक्ति", "आरती", "कीर्तन", "aarti",
    "ഭക്തി", "ഭജന", "കീർത്തന", "ভক্তি", "ভজন", "কীর্তন", "ભક્તિ", "ભજન", "આરતી", "ಭಕ್ತಿ", "ಭಜನೆ",
    "भक्ती", "ଭକ୍ତି", "ଭଜନ", "ਭਜਨ", "ਸ਼ਬਦ", "ਕੀਰਤਨ", "gurbani", "భక్తి", "భజన", "కీర్తన",
)


@dataclass(frozen=True)
class Track:
    title: str
    video_id: str


class Finder(Protocol):
    def find(self, query: str, limit: int) -> list[Track]: ...


class NullFinder:
    def find(self, query: str, limit: int) -> list[Track]:
        return []


class YouTubeFinder:
    def __init__(self, key: str):
        self.key = key

    def find(self, query: str, limit: int) -> list[Track]:
        params = {"part": "snippet", "type": "video", "videoEmbeddable": "true", "videoCategoryId": "10", "maxResults": limit, "regionCode": "IN", "q": query, "key": self.key}
        request = urllib.request.Request(f"{SEARCH}?{urllib.parse.urlencode(params)}", headers={"User-Agent": "Raag/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                items = json.loads(response.read()).get("items", [])
        except Exception:
            return []
        return [Track(i["snippet"]["title"][:120], i["id"]["videoId"]) for i in items if i.get("id", {}).get("videoId")]


def _default_finder() -> Finder:
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    return YouTubeFinder(key) if key else NullFinder()


_finder: Finder | None = None


def get_finder() -> Finder:
    global _finder
    if _finder is None:
        _finder = _default_finder()
    return _finder


def set_finder(finder: Finder | None) -> None:
    global _finder
    _finder = finder


def _has(text: str, words) -> bool:
    low = f" {text.lower()} "
    return any(w in low for w in words)


def kind_of(text: str, detail: str = "") -> str | None:
    said = f"{detail} {text}"
    if detail.strip().lower() == FAVOURITES or _has(said, FAVOURITE_WORDS):
        return FAVOURITES
    if detail.strip().lower() == DEVOTIONAL or _has(said, DEVOTIONAL_WORDS):
        return DEVOTIONAL
    return None


def _favourites(session: Session, elder: Member, kinds=MUSIC_KINDS) -> list[Favourite]:
    return list(session.scalars(select(Favourite).where(Favourite.elder_id == elder.id, Favourite.kind.in_(kinds)).order_by(Favourite.position, Favourite.id)))


def _words(text: str) -> set[str]:
    return {w for w in re.split(r"[\s·,.()\-]+", text.lower()) if len(w) >= 3}


def _resolved(favourite: Favourite) -> Track | None:
    found = video_id(favourite.url)
    if found:
        return Track(favourite.title, found)
    tracks = get_finder().find(favourite.title, 1)
    if not tracks:
        return None
    favourite.url = WATCH.format(id=tracks[0].video_id)
    return Track(favourite.title, tracks[0].video_id)


def _search_query(query: str, language: str) -> str:
    tongue = LANGUAGE_NAMES.get(language, "") if language != Language.ENGLISH else ""
    return f"{query} {tongue} songs".strip() if "song" not in query.lower() else query


def queue_for(session: Session, elder: Member, query: str, kind: str | None, language: str) -> list[Track]:
    if kind == FAVOURITES:
        rows = _favourites(session, elder)
        search = ""
    elif kind == DEVOTIONAL:
        rows = _favourites(session, elder, ("bhajan",))
        search = _search_query("devotional bhajan", language)
    else:
        wanted = _words(query)
        rows = [f for f in _favourites(session, elder) if wanted and wanted & _words(f.title)]
        search = _search_query(query, language) if query.strip() else ""
    tracks = [t for t in (_resolved(f) for f in rows[:QUEUE]) if t]
    if search and len(tracks) < QUEUE:
        seen = {t.video_id for t in tracks}
        tracks += [t for t in get_finder().find(search, QUEUE) if t.video_id not in seen][: QUEUE - len(tracks)]
    return tracks


def music_out(tracks: list[Track], query: str) -> dict:
    return {"tracks": [{"title": t.title, "video_id": t.video_id} for t in tracks], "search_url": search_url(f"{query} songs" if query else "songs")}
