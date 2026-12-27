from enum import StrEnum


class Language(StrEnum):
    ENGLISH = "en-IN"
    HINDI = "hi-IN"
    BENGALI = "bn-IN"
    GUJARATI = "gu-IN"
    KANNADA = "kn-IN"
    MALAYALAM = "ml-IN"
    MARATHI = "mr-IN"
    ODIA = "od-IN"
    PUNJABI = "pa-IN"
    TAMIL = "ta-IN"
    TELUGU = "te-IN"


EN, HI, BN, GU, KN, ML, MR, OD, PA, TA, TE = (
    Language.ENGLISH, Language.HINDI, Language.BENGALI, Language.GUJARATI, Language.KANNADA, Language.MALAYALAM,
    Language.MARATHI, Language.ODIA, Language.PUNJABI, Language.TAMIL, Language.TELUGU,
)

ROW_ORDER = (
    Language.ENGLISH, Language.TAMIL, Language.HINDI, Language.MALAYALAM, Language.BENGALI, Language.GUJARATI,
    Language.KANNADA, Language.MARATHI, Language.ODIA, Language.PUNJABI, Language.TELUGU,
)

LANGUAGE_NAMES = {
    Language.ENGLISH: "English",
    Language.HINDI: "Hindi",
    Language.BENGALI: "Bengali",
    Language.GUJARATI: "Gujarati",
    Language.KANNADA: "Kannada",
    Language.MALAYALAM: "Malayalam",
    Language.MARATHI: "Marathi",
    Language.ODIA: "Odia",
    Language.PUNJABI: "Punjabi",
    Language.TAMIL: "Tamil",
    Language.TELUGU: "Telugu",
}

NATIVE_NAMES = {
    Language.ENGLISH: "English",
    Language.HINDI: "हिन्दी",
    Language.BENGALI: "বাংলা",
    Language.GUJARATI: "ગુજરાતી",
    Language.KANNADA: "ಕನ್ನಡ",
    Language.MALAYALAM: "മലയാളം",
    Language.MARATHI: "मराठी",
    Language.ODIA: "ଓଡ଼ିଆ",
    Language.PUNJABI: "ਪੰਜਾਬੀ",
    Language.TAMIL: "தமிழ்",
    Language.TELUGU: "తెలుగు",
}

SCRIPT_BLOCKS = (
    (0x0900, Language.HINDI),
    (0x0980, Language.BENGALI),
    (0x0A00, Language.PUNJABI),
    (0x0A80, Language.GUJARATI),
    (0x0B00, Language.ODIA),
    (0x0B80, Language.TAMIL),
    (0x0C00, Language.TELUGU),
    (0x0C80, Language.KANNADA),
    (0x0D00, Language.MALAYALAM),
)
BLOCK_SIZE = 0x80
DEVANAGARI = {Language.HINDI, Language.MARATHI}


def _script_of(ch: str) -> Language | None:
    point = ord(ch)
    if ch.isascii():
        return Language.ENGLISH if ch.isalpha() else None
    return next((lang for start, lang in SCRIPT_BLOCKS if start <= point < start + BLOCK_SIZE), None)


def written_in(text: str, usual: str) -> str:
    counts: dict[Language, int] = {}
    for ch in text:
        lang = _script_of(ch)
        if lang:
            counts[lang] = counts.get(lang, 0) + 1
    if not counts:
        return usual
    found = max(counts, key=counts.get)
    if found == Language.HINDI and usual in DEVANAGARI:
        return usual
    return found.value
