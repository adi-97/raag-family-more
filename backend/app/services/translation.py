from dataclasses import dataclass
from typing import Protocol

from app.languages import Language, written_in
from app.models import TranslationStatus


class Translator(Protocol):
    def translate(self, text: str, source: str, target: str) -> str | None: ...


class NullTranslator:
    def translate(self, text: str, source: str, target: str) -> str | None:
        return None


@dataclass(frozen=True)
class Translation:
    text: str | None
    status: str


_translator: Translator = NullTranslator()


def get_translator() -> Translator:
    return _translator


def set_translator(translator: Translator) -> None:
    global _translator
    _translator = translator


def translate(text: str, source: str, target: str) -> Translation:
    if source == target:
        return Translation(None, TranslationStatus.NOT_NEEDED)
    translated = get_translator().translate(text, source, target)
    if translated is None:
        return Translation(None, TranslationStatus.PENDING)
    return Translation(translated, TranslationStatus.DONE)


class LanguageIdentifier(Protocol):
    def identify(self, text: str) -> str | None: ...


class NullIdentifier:
    def identify(self, text: str) -> str | None:
        return None


_identifier: LanguageIdentifier = NullIdentifier()


def get_identifier() -> LanguageIdentifier:
    return _identifier


def set_identifier(identifier: LanguageIdentifier) -> None:
    global _identifier
    _identifier = identifier


def reply_language(text: str, usual: str) -> str:
    seen = written_in(text, usual)
    if seen != Language.ENGLISH or usual == Language.ENGLISH:
        return seen
    try:
        found = get_identifier().identify(text)
    except Exception:
        found = None
    return Language.ENGLISH.value if found == Language.ENGLISH else usual
