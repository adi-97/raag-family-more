import re
import unicodedata

INDIC_START, INDIC_END, BLOCK = 0x0900, 0x0D7F, 0x80
CLASS_AT = {
    **{o: "k" for o in range(0x15, 0x19)},
    **{o: "s" for o in range(0x1A, 0x1E)},
    **{o: "t" for o in (*range(0x1F, 0x23), *range(0x24, 0x28))},
    **{o: "n" for o in (0x19, 0x1E, 0x23, 0x28, 0x29)},
    **{o: "p" for o in range(0x2A, 0x2E)},
    0x2E: "m", 0x2F: "y", 0x30: "r", 0x31: "r", 0x32: "l", 0x33: "l", 0x34: "l", 0x35: "v",
    0x36: "s", 0x37: "s", 0x38: "s", 0x39: "k",
}
LATIN_PAIRS = (("ch", "s"), ("sh", "s"), ("th", "t"), ("dh", "t"), ("bh", "p"), ("ph", "p"), ("kh", "k"), ("gh", "k"), ("zh", "l"))
LATIN_CLASS = {
    **dict.fromkeys("kghqc", "k"), **dict.fromkeys("jszx", "s"), **dict.fromkeys("td", "t"), **dict.fromkeys("pbf", "p"),
    **dict.fromkeys("vw", "v"), "n": "n", "m": "m", "y": "y", "r": "r", "l": "l",
}
SHORT_ENDINGS = ("", "k", "vk", "t", "yt", "yk", "kk")
MIN_PREFIX = 3


def _latin(word: str) -> str:
    word = unicodedata.normalize("NFKD", word.lower())
    for pair, cls in LATIN_PAIRS:
        word = word.replace(pair, cls)
    out = [LATIN_CLASS[c] for c in word if c in LATIN_CLASS]
    return "".join(c for i, c in enumerate(out) if i == 0 or c != out[i - 1])


def _indic(word: str) -> str:
    out = []
    for ch in word:
        point = ord(ch)
        if INDIC_START <= point <= INDIC_END and (cls := CLASS_AT.get((point - INDIC_START) % BLOCK)):
            out.append(cls)
    return "".join(c for i, c in enumerate(out) if i == 0 or c != out[i - 1])


def _is_indic(word: str) -> bool:
    return any(INDIC_START <= ord(ch) <= INDIC_END for ch in word)


def skeleton(word: str) -> str:
    return _indic(word) if _is_indic(word) else _latin(word)


def said_in_script(name: str, text: str) -> bool:
    key = _latin(name.split()[0]) if name.strip() else ""
    if len(key) < 2:
        return False
    for word in re.findall(r"\S+", text):
        if not _is_indic(word):
            continue
        heard = _indic(word)
        if len(key) >= MIN_PREFIX and heard.startswith(key):
            return True
        if heard in {key + end for end in SHORT_ENDINGS}:
            return True
    return False
