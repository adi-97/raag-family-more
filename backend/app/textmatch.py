import re
import unicodedata


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text).casefold()
    text = "".join(c if c in "' " or unicodedata.category(c)[0] in "LMN" else " " for c in text)
    text = re.sub(r"\s+", " ", text).strip()
    return f" {text} "


def flatten(by_language: dict) -> tuple[str, ...]:
    return tuple(word for words in by_language.values() for word in words)
