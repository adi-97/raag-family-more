import os
import time
import urllib.request
from dataclasses import dataclass
from threading import Lock
from xml.etree import ElementTree

from app.services.joys_content import NEWS_LANG

TOP = 5
FRESH_SECONDS = 15 * 60
TIMEOUT_SECONDS = 5
MAX_FEED_BYTES = 2_000_000
FEED = "https://news.google.com/rss?hl={hl}-IN&gl=IN&ceid=IN:{hl}"
SITES = {
    "en-IN": ("The Hindu", "https://www.thehindu.com/"),
    "ta-IN": ("இந்து தமிழ் திசை", "https://www.hindutamil.in/"),
    "hi-IN": ("दैनिक भास्कर", "https://www.bhaskar.com/"),
    "ml-IN": ("മലയാള മനോരമ", "https://www.manoramaonline.com/"),
    "bn-IN": ("আনন্দবাজার পত্রিকা", "https://www.anandabazar.com/"),
    "gu-IN": ("દિવ્ય ભાસ્કર", "https://www.divyabhaskar.co.in/"),
    "kn-IN": ("ಪ್ರಜಾವಾಣಿ", "https://www.prajavani.net/"),
    "mr-IN": ("लोकसत्ता", "https://www.loksatta.com/"),
    "od-IN": ("ସମ୍ବାଦ", "https://sambad.in/"),
    "pa-IN": ("ਜਗਬਾਣੀ", "https://jagbani.punjabkesari.in/"),
    "te-IN": ("ఈనాడు", "https://www.eenadu.net/"),
}


@dataclass(frozen=True)
class Headline:
    title: str
    source: str
    url: str


_cache: dict[str, tuple[float, list[Headline]]] = {}
_lock = Lock()


def site_for(language: str) -> dict:
    name, url = SITES.get(language, SITES["en-IN"])
    return {"name": name, "url": url}


def _parse(feed: bytes) -> list[Headline]:
    rows = []
    for item in ElementTree.fromstring(feed).iter("item"):
        title = (item.findtext("title") or "").strip()
        source = (item.findtext("source") or "").strip()
        url = (item.findtext("link") or "").strip()
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3].strip()
        if title and url.startswith("https://"):
            rows.append(Headline(title, source, url))
        if len(rows) == TOP:
            break
    return rows


def _download(language: str) -> list[Headline]:
    hl = NEWS_LANG.get(language, "en")
    request = urllib.request.Request(FEED.format(hl=hl), headers={"User-Agent": "Raag/1.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return _parse(response.read(MAX_FEED_BYTES))


def headlines(language: str) -> list[Headline]:
    if os.environ.get("NEWS_FEED", "1") != "1":
        return []
    with _lock:
        hit = _cache.get(language)
        if hit and time.monotonic() - hit[0] < FRESH_SECONDS:
            return hit[1]
    try:
        rows = _download(language)
    except Exception:
        return hit[1] if hit else []
    with _lock:
        _cache[language] = (time.monotonic(), rows)
    return rows


def news_out(language: str) -> dict:
    return {"headlines": [h.__dict__ for h in headlines(language)], "site": site_for(language), "language": language}
