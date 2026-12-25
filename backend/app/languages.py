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
