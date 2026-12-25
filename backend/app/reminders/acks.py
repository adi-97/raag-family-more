import re
import unicodedata
from enum import StrEnum


class Ack(StrEnum):
    DONE = "done"
    LATER = "later"
    NO = "no"
    UNCLEAR = "unclear"


DONE_PHRASES = [
    "yes", "yeah", "yep", "done", "taken", "took it", "i took", "i have taken", "already took",
    "already taken", "thank you", "thanks", "ok", "okay", "got it", "alright", "all right", "fine",
    "haan", "han", "haa", "ha ji", "haan ji", "ji", "ji haan", "le liya", "le li", "kha liya", "kha li",
    "ho gaya", "theek hai", "thik hai", "dhanyavaad", "shukriya", "accha", "achha",
    "हाँ", "हां", "जी", "जी हाँ", "ले लिया", "ले ली", "खा लिया", "खा ली", "हो गया", "ठीक है", "धन्यवाद", "शुक्रिया",
    "aama", "aamaam", "seri", "sari", "eduthutten", "saapten", "nandri", "mudinjathu",
    "ஆமா", "ஆமாம்", "சரி", "எடுத்துட்டேன்", "சாப்பிட்டேன்", "நன்றி", "முடிஞ்சது",
    "athe", "aanu", "sheri", "shari", "kazhichu", "eduthu", "nanni", "mathi",
    "അതെ", "ആണ്", "ശരി", "കഴിച്ചു", "എടുത്തു", "നന്ദി", "ഓക്കെ",
    "hyan", "kheyechi", "niyechi", "thik ache", "dhonnobad", "হ্যাঁ", "খেয়েছি", "নিয়েছি", "ঠিক আছে", "ধন্যবাদ",
    "ha", "lidhi", "lidhu", "khadhi", "saru", "barabar", "aabhar", "હા", "લીધી", "લીધું", "ખાધી", "સારું", "બરાબર", "આભાર",
    "houdu", "haudu", "thogonde", "tegedukonde", "dhanyavada", "ಹೌದು", "ಸರಿ", "ತಗೊಂಡೆ", "ತೆಗೆದುಕೊಂಡೆ", "ಧನ್ಯವಾದ",
    "hoy", "ghetli", "ghetla", "khalli", "theek aahe", "होय", "घेतली", "घेतले", "खाल्ली", "ठीक आहे",
    "khaili", "neli", "thik achhi", "dhanyabad", "ହଁ", "ଖାଇଲି", "ନେଲି", "ଠିକ୍ ଅଛି", "ଧନ୍ୟବାଦ",
    "haanji", "kha lai", "lai lai", "theek aa", "ਹਾਂ", "ਹਾਂ ਜੀ", "ਲੈ ਲਈ", "ਖਾ ਲਈ", "ਠੀਕ ਹੈ", "ਧੰਨਵਾਦ",
    "avunu", "sare", "teesukunna", "vesukunna", "dhanyavadalu", "అవును", "సరే", "తీసుకున్నా", "వేసుకున్నా", "ధన్యవాదాలు",
]

LATER_PHRASES = [
    "later", "after some time", "in a while", "not now", "remind me", "call later", "not yet",
    "baad mein", "baad me", "thodi der", "abhi nahi", "बाद में", "थोड़ी देर", "अभी नहीं",
    "apram", "aprom", "konja neram", "அப்புறம்", "கொஞ்சம் நேரம்",
    "pinne", "kurachu kazhinju", "പിന്നെ", "കുറച്ചു കഴിഞ്ഞ്",
    "pore", "ektu pore", "পরে", "একটু পরে",
    "pachhi", "thodi var pachhi", "પછી", "થોડી વાર પછી",
    "amele", "aamele", "swalpa hottu", "ಆಮೇಲೆ", "ಸ್ವಲ್ಪ ಹೊತ್ತು",
    "nantar", "thodya velane", "नंतर", "थोड्या वेळाने",
    "tike pare", "ପରେ", "ଟିକେ ପରେ",
    "baad vich", "ਬਾਅਦ ਵਿੱਚ", "ਥੋੜ੍ਹੀ ਦੇਰ",
    "tarvata", "taruvata", "konchem sepu", "తర్వాత", "కొంచెం సేపు",
]

NO_PHRASES = [
    "no", "nope", "not taken", "didn't take", "did not take", "haven't taken", "forgot", "won't",
    "nahi", "nahin", "nahi liya", "nahin liya", "नहीं", "नही", "नहीं लिया",
    "illai", "illa", "venda", "vendaam", "edukkala", "இல்லை", "இல்ல", "வேண்டாம்", "எடுக்கல",
    "kazhichilla", "edutthilla", "ഇല്ല", "വേണ്ട", "കഴിച്ചില്ല",
    "khaini", "nini", "না", "খাইনি", "নিইনি",
    "nathi", "નથી", "ના",
    "beda", "thogondilla", "ಇಲ್ಲ", "ಬೇಡ", "ತಗೊಂಡಿಲ್ಲ",
    "nako", "ghetli nahi", "नाही", "नको",
    "nahin", "ନାହିଁ", "ନା", "ଖାଇନି",
    "ਨਹੀਂ", "ਨਹੀਂ ਲਈ",
    "ledu", "vaddu", "teesukoledu", "లేదు", "వద్దు", "తీసుకోలేదు",
]

POLITE_PHRASES = [
    "no problem", "no worries", "koi baat nahi", "koi baat nahin", "कोई बात नहीं",
    "paravaillai", "பரவாயில்லை", "saramilla", "സാരമില്ല",
]


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text).casefold()
    text = "".join(c if c in "' " or unicodedata.category(c)[0] in "LMN" else " " for c in text)
    text = re.sub(r"\s+", " ", text).strip()
    return f" {text} "


def _contains(text: str, phrases: list[str]) -> bool:
    return any(_normalise(p) in text for p in phrases)


def _strip_polite(norm: str) -> tuple[str, bool]:
    polite = False
    for phrase in POLITE_PHRASES:
        key = _normalise(phrase)
        if key in norm:
            norm = norm.replace(key, " ")
            polite = True
    return _normalise(norm), polite


def classify(text: str | None) -> Ack:
    if not text or not text.strip():
        return Ack.UNCLEAR
    norm, polite = _strip_polite(_normalise(text))
    if not norm.strip():
        return Ack.DONE if polite else Ack.UNCLEAR
    if _contains(norm, LATER_PHRASES):
        return Ack.LATER
    if _contains(norm, NO_PHRASES):
        return Ack.NO
    if _contains(norm, DONE_PHRASES) or polite:
        return Ack.DONE
    return Ack.UNCLEAR
