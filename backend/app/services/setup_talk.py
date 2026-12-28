import calendar
import re
from datetime import date
from typing import Protocol

from app.languages import LANGUAGE_NAMES, Language
from app.models.bills import BillCategory

MAX_TEXT = 1000
MAX_ITEMS = 8
SYSTEM = (
    "You fill in a family care app from what a caregiver says about the parent they look after. "
    "Copy only what was said; never invent a name, medicine, time or amount. "
    "For each medicine, put the timing words exactly as said into 'when' (for example 'after breakfast', '9 pm', 'raat ko'). "
    "Put anything you could not place, or that needs a follow-up question, into 'unclear' as a short question."
)
CATEGORIES = [c.value for c in BillCategory]
LANGUAGE_WORDS = {name.lower(): code.value for code, name in LANGUAGE_NAMES.items()}
LANGUAGE_WORDS.update({"oriya": Language.ODIA.value, "bangla": Language.BENGALI.value, "tamizh": Language.TAMIL.value})
LANGUAGE_WORDS.update({code.value.lower(): code.value for code in Language})
TOOL = {
    "type": "function",
    "function": {
        "name": "fill_setup",
        "description": "The parent, medicines and bills the caregiver described",
        "parameters": {
            "type": "object",
            "properties": {
                "elder": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "called": {"type": "string", "description": "What the family calls her, e.g. Amma, Paati"},
                        "relation": {"type": "string", "description": "e.g. mother, father, grandmother"},
                        "language": {"type": "string", "enum": list(LANGUAGE_NAMES.values())},
                        "city": {"type": "string"},
                        "phone": {"type": "string"},
                        "smartphone": {"type": "boolean"},
                    },
                },
                "medicines": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "when": {"type": "array", "items": {"type": "string"}},
                            "instructions": {"type": "string"},
                        },
                        "required": ["name"],
                    },
                },
                "bills": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "category": {"type": "string", "enum": CATEGORIES},
                            "due_day": {"type": "integer"},
                            "amount_rupees": {"type": "number"},
                        },
                        "required": ["name"],
                    },
                },
                "unclear": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["elder", "medicines", "bills"],
        },
    },
}


class Reader(Protocol):
    def read(self, system: str, text: str, tool: dict) -> dict | None: ...


class NullReader:
    def read(self, system: str, text: str, tool: dict) -> dict | None:
        return None


_reader: Reader = NullReader()


def get_reader() -> Reader:
    return _reader


def set_reader(reader: Reader) -> None:
    global _reader
    _reader = reader


NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
}
PARTS = [
    (r"\b(before breakfast|empty stomach|khali pet|verum vayitril|verum vayiru)\b", "07:30"),
    (r"\b(after breakfast|breakfast|nashte|nashta|tiffin|tiffan|tindi)\b", "09:00"),
    (r"\b(morning|subah|subha|kaalai|kalai|savere|belagge|beligge|udayam|raavile|sakali|podhunna|ponduna)\b", "09:00"),
    (r"\b(before lunch)\b", "12:30"),
    (r"\b(after lunch|lunch|afternoon|dopahar|dopehar|madhyanam|madhiyam|mathiyam|noon|madhyahna|uchakku)\b", "13:30"),
    (r"\b(evening|shaam|sham|maalai|malai|sanje|saayankalam|sayankalam|vaikunneram|sandhya)\b", "18:30"),
    (r"\b(before dinner)\b", "19:30"),
    (r"\b(after dinner|dinner|night|raat|rathri|raathiri|rathiri|ratri|raatri|iravu|irvu|raathri|rathre|raatre)\b", "21:00"),
    (r"\b(bedtime|before bed|sone se pehle|thoonguvatharku munbu)\b", "21:30"),
]
NUM = r"(\d{1,2}|" + "|".join(NUMBER_WORDS) + r")"
CLOCK = re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)", re.I)
TWENTY_FOUR = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
HINDI_FRACTION = re.compile(r"\b(saade|sava|paune)\s+" + NUM + r"\b", re.I)
HINDI_HALF = re.compile(r"\b(dedh|derh|dhai|dhaai|adhai|adhaai|dhayi)\b", re.I)
SAME_SENTENCE = re.compile(r"\s*(?:,|;|&|\band\b|\baur\b|\bthen\b|\bphir\b|\bmattrum\b|\bpinne\b|और|மற்றும்)\s*", re.I)
BARE_HOUR = re.compile(r"\b(?:at\s+|baje\s*)?" + NUM + r"\s*(?:o'?clock|baje|mani(?:kku)?|gante(?:ge)?|vaje|vajta|gantalaku)\b", re.I)
NIGHT_WORDS = re.compile(r"\b(night|raat|rathri|raathiri|ratri|dinner|iravu)\b|இரவு|ராத்திரி|रात", re.I)
EVENING_WORDS = re.compile(r"\b(evening|shaam|sham|maalai|sanje|pm)\b|மாலை|சாயங்காலம்|शाम", re.I)
AFTERNOON_WORDS = re.compile(r"\b(afternoon|dopahar|dopehar|madhyanam|madhiyam|mathiyam|lunch)\b|மதியம்|दोपहर", re.I)
MORNING_WORDS = re.compile(r"\b(am|morning|subah|kaalai|kalai)\b|காலை|सुबह", re.I)
INDIC_HOUR = re.compile(r"(\d{1,2})\s*(?:மணி|बजे|बजकर)")


def _hour(token: str) -> int | None:
    token = token.lower()
    value = int(token) if token.isdigit() else NUMBER_WORDS.get(token)
    return value if value is not None and 0 <= value <= 23 else None


def _with_period(hour: int, minute: int, phrase: str) -> str:
    if hour == 12:
        hour = 0 if NIGHT_WORDS.search(phrase) else 12
    elif NIGHT_WORDS.search(phrase):
        hour += 12 if hour >= 6 else 0
    elif EVENING_WORDS.search(phrase) or (AFTERNOON_WORDS.search(phrase) and hour <= 6):
        hour += 12
    elif hour <= 6 and not MORNING_WORDS.search(phrase):
        hour += 12
    return f"{hour % 24:02d}:{minute:02d}"


def times_in(phrase: str) -> list[str]:
    parts = [part for part in SAME_SENTENCE.split(phrase.lower()) if part]
    if len(parts) < 2:
        return _times_in(phrase.lower())
    found = {at for part in parts for at in _times_in(part)}
    return sorted(found) if found else _times_in(phrase.lower())


def _times_in(text: str) -> list[str]:
    found: list[str] = []
    for m in CLOCK.finditer(text):
        if not 1 <= int(m.group(1)) <= 12:
            continue
        hour, minute = int(m.group(1)) % 12, int(m.group(2) or 0)
        if m.group(3).startswith("p"):
            hour += 12
        if minute < 60:
            found.append(f"{hour:02d}:{minute:02d}")
    if not found:
        found += [f"{int(h):02d}:{m}" for h, m in TWENTY_FOUR.findall(text)]
    for kind, token in HINDI_FRACTION.findall(text):
        hour = _hour(token)
        if hour is None:
            continue
        hour, minute = {"saade": (hour, 30), "sava": (hour, 15), "paune": (hour - 1 or 12, 45)}[kind.lower()]
        found.append(_with_period(hour, minute, text))
    for word in HINDI_HALF.findall(text):
        found.append(_with_period(1 if word.lower() in ("dedh", "derh") else 2, 30, text))
    if not found:
        for token in BARE_HOUR.findall(text) + INDIC_HOUR.findall(text):
            hour = _hour(token)
            if hour is not None:
                found.append(_with_period(hour, 0, text))
    if not found:
        found += [at for pattern, at in PARTS if re.search(pattern, text)][:1]
        for word in ("after dinner", "dinner", "night", "raat", "raathiri", "rathri", "iravu", "evening", "shaam", "maalai"):
            if word in text and "09:00" in found and not any(t >= "18:00" for t in found):
                found.append(next(at for pattern, at in PARTS if re.search(pattern, word)))
                break
    return sorted(set(found))


def next_due(day: int, today: date) -> date:
    def on(year: int, month: int) -> date:
        return date(year, month, min(day, calendar.monthrange(year, month)[1]))

    due = on(today.year, today.month)
    if due < today:
        year, month = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
        due = on(year, month)
    return due


def _clean(value, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())[:limit]
    return value or None


def _language(value) -> str | None:
    return LANGUAGE_WORDS.get(value.strip().lower()) if isinstance(value, str) else None


BILL_WORDS = [
    (r"electric|current|light bill|bescom|tneb|kseb|msedcl", BillCategory.ELECTRICITY),
    (r"water", BillCategory.WATER),
    (r"\bgas\b|cylinder|lpg", BillCategory.GAS),
    (r"internet|wifi|wi-fi|broadband", BillCategory.INTERNET),
    (r"phone|mobile|recharge", BillCategory.PHONE),
    (r"\brent\b", BillCategory.RENT),
    (r"maintenance|society", BillCategory.MAINTENANCE),
    (r"property tax", BillCategory.PROPERTY_TAX),
    (r"insurance|premium|policy", BillCategory.INSURANCE),
]
MEDICINE_WORD = re.compile(r"\b(tablets?|medicines?|capsules?|pills?|syrup|insulin|goli|dawai|drops|inhaler|mg)\b", re.I)
BILL_WORD = re.compile(r"\b(bill|rent|recharge|premium|emi|maintenance|tax)\b", re.I)
DUE_DAY = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s*(?:of every month|of the month|every month)?\b")
AMOUNT = re.compile(r"(?:₹|rs\.?|inr)\s*(\d[\d,]*)|(\d[\d,]*)\s*(?:rupees|rs\b)", re.I)
RELATIONS = r"mother|mom|mum|amma|father|dad|appa|grandmother|grandma|paati|ajji|nani|dadi|grandfather|thatha|ajja|nana|dada|mother-in-law|father-in-law"
FAMILY_WORDS = {"amma", "appa", "paati", "ajji", "nani", "dadi", "thatha", "ajja", "nana", "dada"}
WHO = re.compile(r"\b(?i:my\s+)?((?i:" + RELATIONS + r"))\s*,?\s+(?i:is\s+|named\s+|called\s+)?([A-Z][a-zA-Z]+)")
CITY = re.compile(r"\b(?:lives in|stays in|living in|from|in)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)")
TIMING_START = re.compile(r"\b(after|before|at|in the|every|morning|night|daily|twice|once|subah|raat|shaam|empty|khali|dopahar|kaalai|kalai|maalai|raathiri|rathri|iravu|tiffin|madhiyam|belagge|sanje|ratri|udayam)\b", re.I)


def _sentences(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"[.;\n!?]+|,\s*(?=(?:and\s+)?[A-Z])", text) if p.strip()]


def _pieces(text: str) -> list[str]:
    pieces: list[str] = []
    for part in _sentences(text):
        for bit in re.split(r",(?!\d)|\band\b", part):
            bit = bit.strip(" ,")
            if not bit:
                continue
            if pieces and MEDICINE_WORD.search(pieces[-1]) and not MEDICINE_WORD.search(bit) and not BILL_WORD.search(bit) and TIMING_START.match(bit):
                pieces[-1] = f"{pieces[-1]} and {bit}"
            elif pieces and BILL_WORD.search(pieces[-1]) and AMOUNT.search(bit) and not BILL_WORD.search(bit):
                pieces[-1] = f"{pieces[-1]}, {bit}"
            else:
                pieces.append(bit)
    return pieces


def from_rules(text: str) -> dict:
    elder: dict = {}
    who = WHO.search(text)
    if who:
        elder["relation"], elder["name"] = who.group(1).lower(), who.group(2)
        if elder["relation"] in FAMILY_WORDS:
            elder["called"] = who.group(1).title()
    for city in CITY.finditer(text):
        place = city.group(1)
        if place != elder.get("name") and place.split()[0].lower() not in LANGUAGE_WORDS:
            elder["city"] = place
            break
    if "city" not in elder and elder.get("name"):
        after = re.search(re.escape(elder["name"]) + r"\s*,\s*([A-Z][a-zA-Z]+)\s*,", text)
        if after and after.group(1).lower() not in LANGUAGE_WORDS:
            elder["city"] = after.group(1)
    medicines, bills = [], []
    for piece in _pieces(text):
        if BILL_WORD.search(piece):
            category = next((c for pattern, c in BILL_WORDS if re.search(pattern, piece, re.I)), BillCategory.OTHER)
            day = next((int(d) for d in DUE_DAY.findall(re.sub(AMOUNT, "", piece)) if 1 <= int(d) <= 31), None)
            amount = AMOUNT.search(piece)
            name = re.split(r"\b(?:bill|on|due|is)\b", piece, maxsplit=1, flags=re.I)[0].strip() or category.value
            bills.append({"name": f"{name.title()} bill" if "bill" in piece.lower() else name.title(), "category": category.value, "due_day": day, "amount_rupees": float((amount.group(1) or amount.group(2)).replace(",", "")) if amount else None})
        elif MEDICINE_WORD.search(piece):
            cut = TIMING_START.search(piece)
            name = (piece[: cut.start()] if cut and cut.start() > 0 else piece).strip(" ,")
            name = re.sub(r"^(?:she takes|he takes|takes|and|a|an|the|her|his)\s+", "", name, flags=re.I)
            when = piece[cut.start():].strip(" ,") if cut else ""
            medicines.append({"name": name[:1].upper() + name[1:], "when": [when] if when else [], "instructions": when or None})
    return {"elder": elder, "medicines": medicines, "bills": bills, "unclear": []}


def _questions(draft: dict, known: dict | None) -> list[str]:
    elder = {**draft["elder"], **{k: v for k, v in (known or {}).items() if v}}
    asks = []
    if not elder.get("name"):
        asks.append("What is her name?")
    if not elder.get("language"):
        asks.append("Which language does she speak?")
    if not elder.get("phone") and draft["medicines"]:
        asks.append("What is her phone number? Reminder calls need it.")
    asks += [f"When should she take the {m['name']}?" for m in draft["medicines"] if not m["times"]]
    asks += [f"Which day of the month is the {b['name']} due?" for b in draft["bills"] if not b["next_due"]]
    return asks


def _language_in(text: str) -> str | None:
    return next((LANGUAGE_WORDS[w.lower()] for w in re.findall(r"[A-Za-z]+", text) if w.lower() in LANGUAGE_WORDS), None)


def _times_near(name: str, text: str) -> list[str]:
    head = name.split()[0].lower() if name.split() else ""
    for part in _sentences(text):
        for bit in re.split(r",(?!\d)", part):
            if head and head in bit.lower():
                return times_in(bit)
    return []


def normalise(raw: dict, today: date, said: str = "", known: dict | None = None) -> dict:
    elder_in = raw.get("elder") if isinstance(raw.get("elder"), dict) else {}
    elder = {
        "name": _clean(elder_in.get("name"), 120),
        "form_of_address": _clean(elder_in.get("called"), 40),
        "relation": _clean(elder_in.get("relation"), 40),
        "language": _language(elder_in.get("language")) or _language_in(said),
        "city": _clean(elder_in.get("city"), 60),
        "phone": _clean(elder_in.get("phone"), 32),
        "device_type": "smartphone" if elder_in.get("smartphone") is True else None,
    }
    medicines = []
    for item in (raw.get("medicines") or [])[:MAX_ITEMS]:
        name = _clean(item.get("name") if isinstance(item, dict) else None, 120)
        if not name:
            continue
        when = [w for w in item.get("when") or [] if isinstance(w, str)]
        times = sorted({t for w in when for t in times_in(w)}) or _times_near(name, said)
        medicines.append({"name": name, "times": times, "instructions": _clean(item.get("instructions"), 200) or (_clean(" ".join(when), 200) if when else None)})
    bills = []
    for item in (raw.get("bills") or [])[:MAX_ITEMS]:
        name = _clean(item.get("name") if isinstance(item, dict) else None, 120)
        if not name:
            continue
        category = item.get("category") if item.get("category") in CATEGORIES else BillCategory.OTHER.value
        day = item.get("due_day")
        amount = item.get("amount_rupees")
        bills.append({
            "name": name[:1].upper() + name[1:],
            "category": category,
            "next_due": next_due(int(day), today).isoformat() if isinstance(day, (int, float)) and 1 <= day <= 31 else None,
            "frequency": "monthly",
            "amount_paise": round(amount * 100) if isinstance(amount, (int, float)) and 0 < amount < 10_000_000 else None,
        })
    draft = {"elder": elder, "medicines": medicines, "bills": bills}
    unclear = [q for q in (raw.get("unclear") or []) if isinstance(q, str)][:3]
    draft["questions"] = _questions(draft, known) + [q[:200] for q in unclear]
    return draft


def draft(text: str, today: date, known: dict | None = None) -> dict:
    text = " ".join(text.split())[:MAX_TEXT]
    try:
        raw = get_reader().read(SYSTEM, text, TOOL)
    except Exception:
        raw = None
    source = "sarvam" if isinstance(raw, dict) else "rules"
    result = normalise(raw if isinstance(raw, dict) else from_rules(text), today, text, known)
    return {**result, "source": source}
