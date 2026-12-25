from dataclasses import dataclass
from typing import Protocol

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
