import json
from functools import cache
from pathlib import Path

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.services.dashboard import register_section

from app.models import FamilySettings, Member

DEFAULTS_FILE = Path(__file__).resolve().parent.parent / "config" / "defaults.json"


@cache
def defaults() -> dict:
    return json.loads(DEFAULTS_FILE.read_text(encoding="utf-8"))


def _text(value: str | None, limit: str) -> str | None:
    if value is None:
        return None
    value = " ".join(value.split())
    if len(value) > defaults()["limits"][limit]:
        raise ValueError(f"at most {defaults()['limits'][limit]} characters")
    return value or None


class ElderPrefs(BaseModel):
    grandkids_call: str | None = None
    city: str | None = None
    ring_app: bool | None = None

    @field_validator("grandkids_call")
    @classmethod
    def _call(cls, value):
        return _text(value, "nickname")

    @field_validator("city")
    @classmethod
    def _city(cls, value):
        return _text(value, "city")


class PrefsIn(BaseModel):
    assistant_name: str | None = None
    hub_title: str | None = None
    themes: dict[str, str] = Field(default_factory=dict)
    elders: dict[int, ElderPrefs] = Field(default_factory=dict)

    @field_validator("assistant_name")
    @classmethod
    def _assistant(cls, value):
        return _text(value, "assistant_name")

    @field_validator("hub_title")
    @classmethod
    def _title(cls, value):
        return _text(value, "hub_title")

    @field_validator("themes")
    @classmethod
    def _themes(cls, value):
        choices = defaults()["theme_choices"]
        for screen, theme in value.items():
            if theme not in choices.get(screen, ()):
                raise ValueError(f"unknown theme {theme!r} for {screen!r}")
        return value


def stored(session: Session, family_id: int) -> dict:
    row = session.get(FamilySettings, family_id)
    return dict(row.prefs or {}) if row else {}


def merged(session: Session, family_id: int) -> dict:
    base, own = defaults(), stored(session, family_id)
    return {
        "assistant_name": own.get("assistant_name") or base["assistant_name"],
        "hub_title": own.get("hub_title"),
        "elder_nickname": base["elder_nickname"],
        "weather_city": base["weather_city"],
        "grandkids_defaults": base["grandkids_call"],
        "themes": {**base["themes"], **own.get("themes", {})},
        "elders": own.get("elders", {}),
        "theme_choices": base["theme_choices"],
        "nickname_suggestions": base["nickname_suggestions"],
    }


def update(session: Session, family_id: int, changes: PrefsIn) -> dict:
    row = session.get(FamilySettings, family_id) or FamilySettings(family_id=family_id)
    session.add(row)
    own = dict(row.prefs or {})
    fields = changes.model_dump(exclude_unset=True)
    for key in ("assistant_name", "hub_title"):
        if key in fields:
            own[key] = fields[key]
    if "themes" in fields:
        own["themes"] = {**own.get("themes", {}), **fields["themes"]}
    if "elders" in fields:
        elders = dict(own.get("elders", {}))
        for elder_id, values in fields["elders"].items():
            elders[str(elder_id)] = {**elders.get(str(elder_id), {}), **values}
        own["elders"] = elders
    row.prefs = own
    session.flush()
    return merged(session, family_id)


def assistant_name(session: Session, family_id: int) -> str:
    return stored(session, family_id).get("assistant_name") or defaults()["assistant_name"]


def elder_word(elder: Member | None) -> str:
    return (elder.form_of_address or elder.name) if elder else defaults()["elder_nickname"]


def grandkids_call(session: Session, elder: Member) -> str:
    own = stored(session, elder.family_id).get("elders", {}).get(str(elder.id), {})
    return own.get("grandkids_call") or defaults()["grandkids_call"].get(elder.language) or elder.form_of_address or elder.name


def city(session: Session, elder: Member) -> str:
    return stored(session, elder.family_id).get("elders", {}).get(str(elder.id), {}).get("city") or defaults()["weather_city"]


def register() -> None:
    register_section("settings", lambda session, family_id, now: merged(session, family_id))
