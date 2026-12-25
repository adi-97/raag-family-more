import re
from datetime import datetime
from urllib.parse import parse_qs, quote_plus, urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import JoyLog, Member, Role
from app.models.favourites import Favourite
from app.services.dashboard import register_section
from app.services.demo import DemoFamily, register_seeder

KINDS = ("song", "bhajan", "story", "series", "radio", "other")
LIMIT = 30
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}


class FavouriteError(ValueError):
    pass


class FavouriteNotFound(FavouriteError):
    pass


def video_id(url: str) -> str | None:
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    if host == "youtu.be":
        candidate = parts.path.lstrip("/").split("/")[0]
    elif host in YOUTUBE_HOSTS and parts.path == "/watch":
        candidate = parse_qs(parts.query).get("v", [""])[0]
    elif host in YOUTUBE_HOSTS and parts.path.startswith(("/shorts/", "/embed/", "/live/")):
        candidate = parts.path.split("/")[2]
    else:
        return None
    return candidate if VIDEO_ID.match(candidate) else None


def search_url(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(query)}"


def favourite_out(f: Favourite) -> dict:
    return {"id": f.id, "kind": f.kind, "title": f.title, "url": f.url, "video_id": video_id(f.url), "position": f.position}


def _elder(session: Session, family_id: int, elder_id: int) -> Member:
    elder = session.get(Member, elder_id)
    if elder is None or elder.family_id != family_id or elder.role != Role.ELDER:
        raise FavouriteError("favourites are kept for a parent in this family")
    return elder


def _rows(session: Session, elder_id: int) -> list[Favourite]:
    return list(session.scalars(select(Favourite).where(Favourite.elder_id == elder_id).order_by(Favourite.position, Favourite.id)))


def list_for(session: Session, elder: Member) -> list[dict]:
    return [favourite_out(f) for f in _rows(session, elder.id)]


def add(session: Session, family_id: int, elder_id: int, kind: str, title: str, url: str | None, now: datetime) -> Favourite:
    elder = _elder(session, family_id, elder_id)
    title = title.strip()
    if kind not in KINDS:
        raise FavouriteError("unknown kind")
    if not title:
        raise FavouriteError("give it a name")
    link = (url or "").strip() or search_url(title)
    if urlparse(link).scheme != "https":
        raise FavouriteError("links must start with https://")
    count = session.scalar(select(func.count()).select_from(Favourite).where(Favourite.elder_id == elder.id)) or 0
    if count >= LIMIT:
        raise FavouriteError(f"keep it to {LIMIT} favourites")
    row = Favourite(family_id=family_id, elder_id=elder.id, kind=kind, title=title[:120], url=link[:400], position=count, created_at=now)
    session.add(row)
    session.flush()
    return row


def _owned(session: Session, family_id: int, favourite_id: int) -> Favourite:
    row = session.get(Favourite, favourite_id)
    if row is None or row.family_id != family_id:
        raise FavouriteNotFound("favourite not found")
    return row


def move(session: Session, family_id: int, favourite_id: int, position: int) -> None:
    row = _owned(session, family_id, favourite_id)
    rows = [r for r in _rows(session, row.elder_id) if r.id != row.id]
    rows.insert(max(0, min(position, len(rows))), row)
    for i, r in enumerate(rows):
        r.position = i


def remove(session: Session, family_id: int, favourite_id: int) -> None:
    row = _owned(session, family_id, favourite_id)
    elder_id = row.elder_id
    session.delete(row)
    session.flush()
    for i, r in enumerate(_rows(session, elder_id)):
        r.position = i


def played(session: Session, elder: Member, favourite_id: int, now: datetime) -> None:
    row = session.get(Favourite, favourite_id)
    if row is None or row.elder_id != elder.id:
        raise FavouriteNotFound("favourite not found")
    session.add(JoyLog(family_id=elder.family_id, elder_id=elder.id, activity="favourite", finished=True, at=now))


def section(session: Session, family_id: int, now: datetime) -> list[dict]:
    elders = session.scalars(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER).order_by(Member.id))
    return [{"elder_id": e.id, "name": e.form_of_address or e.name, "items": list_for(session, e)} for e in elders]


DEMO = (
    ("song", "Kurai Ondrum Illai · M.S. Subbulakshmi"),
    ("song", "Malarnthum Malaradha · Pasamalar (1961)"),
    ("song", "Pon Ondru Kanden · Padithal Mattum Podhuma (1962)"),
    ("bhajan", "Vishnu Sahasranamam · M.S. Subbulakshmi"),
    ("story", "Ponniyin Selvan audiobook in Tamil"),
)


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    amma = demo.members["amma"]
    for kind, title in DEMO:
        add(session, demo.family.id, amma.id, kind, title, None, now)


def register() -> None:
    register_section("favourites", section)
    register_seeder(seed_demo)
