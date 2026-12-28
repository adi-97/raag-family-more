import json
import re
import zlib
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.calls.service import address_of, new_call
from app.model_log import record
from app.jobs import new_trace_id
from app.languages import LANGUAGE_NAMES
from app.models import (
    Alert,
    AlertLevel,
    CaptureDecision,
    CaptureVerdict,
    EventStatus,
    Expense,
    JoySession,
    Medicine,
    Member,
    MemberStatus,
    Mood,
    Need,
    NeedStatus,
    Reading,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
)
from app.notifications import rupees
from app.reminders import schedule as sched
from app.services import check_in, closeness, dashboard, medical, refills, safety
from app.services.check_in import EXPENSE_CATEGORIES, spending_kind
from app.services.lines import line
from app.services.needs import create_need, set_status as set_need_status
from app.textmatch import normalise
from app.timeutil import ist_at, ist_date, ist_iso

DEDUPE_WINDOW = timedelta(minutes=15)
HOLDABLE = set(check_in.HOLDABLE)
ACK_KEY = "intake_ack"
MEMBER_SOURCE = "member:{}"
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
ONLY_SHE_CONFIRMS = frozenset({"medicine_taken", "mood"})
PROPOSAL_KINDS = ("reading", "mood", "expense", "need", "medicine_taken", "concern", "story")
EARLY_DOSE = timedelta(hours=2)
SAFETY_KINDS = ("scam", "emergency", "help")
OPEN_EVENT_STATES = (EventStatus.PENDING, EventStatus.PLANNED, EventStatus.LATER, EventStatus.DELIVERED)
STORY_ALLOWED = ("story", "memory", "recipe")

PRIVACY_PHRASES = (
    "don't tell",
    "dont tell",
    "do not tell",
    "keep it private",
    "keep this private",
    "between us",
    "don't share",
    "dont share",
    "mat batana",
    "mat batao",
    "kisi ko mat",
    "मत बताना",
    "मत बताओ",
    "solladha",
    "solladheenga",
    "sollatheenga",
    "சொல்லாத",
    "சொல்லாதே",
    "சொல்லாதீங்க",
    "சொல்ல வேண்டாம்",
    "sollatha",
    "sollathe",
    "sollaadhe",
    "solladhe",
    "sollaadheenga",
    "solla vendam",
    "parayalle",
    "parayaruthu",
    "പറയല്ലേ",
    "പറയരുത്",
    "বলবেন না",
    "কাউকে বলো না",
    "bolben na",
    "કહેતા નહીં",
    "કોઈને ન કહેશો",
    "kehta nahi",
    "ಹೇಳಬೇಡಿ",
    "ಹೇಳಬೇಡ",
    "helabedi",
    "सांगू नका",
    "सांगू नको",
    "sangu naka",
    "କହନ୍ତୁ ନାହିଁ",
    "କହିବ ନାହିଁ",
    "kahantu nahin",
    "ਨਾ ਦੱਸਣਾ",
    "ਨਾ ਦੱਸੋ",
    "na dasso",
    "చెప్పకండి",
    "చెప్పొద్దు",
    "cheppakandi",
)

BP_RE = re.compile(r"(?i)\b(?:bp|blood\s*pressure)\b[^0-9]{0,20}(\d{2,3})\s*(?:/|over|by)\s*(\d{2,3})")
SUGAR_RE = re.compile(r"(?i)\b(?:sugar|glucose|fasting\s*sugar|pp\s*sugar)\b[^0-9]{0,20}(\d{2,3}(?:\.\d+)?)")
TEMP_RE = re.compile(r"(?i)\b(?:temp|temperature|fever)\b[^0-9]{0,20}(\d{2,3}(?:\.\d+)?)\s*(°?\s*[cf])?")
WEIGHT_RE = re.compile(r"(?i)\bweight\b[^0-9]{0,20}(\d{2,3}(?:\.\d+)?)\s*(?:kg|kilos?)?")
EXPENSE_RE = re.compile(
    r"(?i)(?:\b(?:spent|paid|cost|kharch|selavu|chelavu)\b[^0-9₹]{0,16}(?:₹|rs\.?|rupees?)?\s*|(?:\b(?:rs\.?|rupees?)\s*|₹\s*))((?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d{1,2})?)(?!\d|,\d)"
)
AMOUNT_THEN_RUPEES = re.compile(r"(?i)(?<![\d,])((?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d{1,2})?)\s*(?:rupees?|rupaye|rupaiye|rupay|rupai|roopai|rs\.?|ரூபாய்|ரூ|रुपये|रुपए|रुपया)")
SPEND_WORDS = re.compile(r"(?i)\b(?:spent|paid|bought|kharch\w*|kharid\w*|selavu|chelavu|vaangi\w*|vangi\w*|lage|lagaye)\b|खर्च|खरीद|செலவு|வாங்கின|வாங்கி")
NEED_RE = re.compile(
    r"(?i)\b(?:i\s+need|we\s+need|need\s+some|need|ran\s+out\s+of|out\s+of|get\s+me|bring\s+some|buy\s+some|venum|chahiye)\s+([a-zA-Z0-9\u0900-\u0D7F][a-zA-Z0-9\u0900-\u0D7F '\-]{1,60})"
)
NEED_STOP_RE = re.compile(r"(?i)\b(?:and\s+(?:i|my|spent|paid|bp|sugar|took|don'?t)|but\b|don'?t\s+tell|do\s+not\s+tell|please\b)")
MED_VERB_RE = re.compile(r"(?i)\b(?:took|taken|had\s+my|finished\s+my|eduthutten|eduthen|kha\s+li|le\s+li|kazhichu)\b")
MED_NOUN_RE = re.compile(r"(?i)\b(?:tablet|tablets|medicine|medicines|pill|pills|dose|maathirai|goli|dawa|marunnu)\b")
PURCHASE_RE = re.compile(r"(?i)\b(?:bought|buy|got|purchased|picked\s+up|refilled|vaangi\w*|vangi\w*|kharid\w*|le\s+aay\w*|medichu|vaangitten)\b")
TABLET_COUNT_RE = re.compile(r"(?i)\b(\d{1,4})\s*(?:[^\W\d]+\s+){0,2}(?:tablets?|pills?|capsules?|maathirai|mathirai|goli\w*|gulika)\b")
GENERIC_MED_WORDS = {"tablet", "tablets", "medicine", "medicines", "pill", "pills", "capsule", "capsules", "syrup", "the", "of"}
MAX_PURCHASE = 1000

MOOD_PATTERNS = (
    (1, ("feeling terrible", "feeling awful", "very sad", "feeling depressed", "crying")),
    (2, ("feeling low", "feeling sad", "feeling lonely", "feeling down", "not feeling well", "feeling tired", "feeling anxious", "romba kastam", "udasi")),
    (3, ("feeling okay", "feeling fine", "doing okay", "so so", "theek hai", "paravala")),
    (4, ("feeling good", "feeling nice", "feeling better", "nalla irukken", "achha lag")),
    (5, ("feeling great", "feeling wonderful", "very happy", "so happy", "romba santhosham")),
)

CONCERN_PATTERNS = (
    "headache",
    "dizzy",
    "dizziness",
    "knee pain",
    "back pain",
    "joint pain",
    "leg pain",
    "stomach ache",
    "stomach pain",
    "bad cough",
    "couldn't sleep",
    "could not sleep",
    "did not sleep",
    "feeling weak",
    "weakness",
    "it hurts",
    "hurts a lot",
    "வலிக்குது",
    "வலிக்கிறது",
    "valikkudhu",
    "दर्द हो रहा",
    "dard ho raha",
    "ব্যথা করছে",
    "દુખાવો થાય",
    "દુખે છે",
    "ನೋವಾಗುತ್ತಿದೆ",
    "ನೋವು ಆಗುತ್ತಿದೆ",
    "वेदना होत",
    "दुखत आहे",
    "ଯନ୍ତ୍ରଣା ହେଉଛି",
    "ਦਰਦ ਹੋ ਰਿਹਾ",
    "నొప్పిగా ఉంది",
    "വേദനിക്കുന്നു",
)


@dataclass(frozen=True)
class Proposal:
    kind: str
    args: dict


@dataclass(frozen=True)
class ExtractionResult:
    proposals: list[Proposal]
    hold_back: set[str]
    from_rules: bool = False


class Extractor(Protocol):
    def extract(self, system: str, text: str, tools: list[dict]) -> ExtractionResult | None: ...


class NullExtractor:
    def extract(self, system: str, text: str, tools: list[dict]) -> ExtractionResult | None:
        return None


_extractor: Extractor = NullExtractor()


def get_extractor() -> Extractor:
    return _extractor


def set_extractor(extractor: Extractor) -> None:
    global _extractor
    _extractor = extractor


def extractor_tools() -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": "record_care_data",
                "description": "Extract structured care data worth recording from what the elder said. Omit fields or pass empty arrays for small talk, greetings, or call/game requests.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "hold_back": {
                            "type": "array",
                            "items": {"type": "string", "enum": list(check_in.HOLDABLE)},
                        },
                        "readings": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "kind": {"type": "string", "enum": list(check_in.READING_KINDS)},
                                    "systolic": {"type": "integer"},
                                    "diastolic": {"type": "integer"},
                                    "value": {"type": "number"},
                                    "unit": {"type": "string"},
                                    "her_words": {"type": "string", "description": "Her exact words, copied from what she said, that show this."},
                                },
                                "required": ["kind", "her_words"],
                            },
                        },
                        "mood": {
                            "type": "object",
                            "properties": {
                                "score": {"type": "integer"},
                                "words": {"type": "string"},
                                "her_words": {"type": "string", "description": "Her exact words, copied from what she said, that show this."},
                            },
                            "required": ["score", "her_words"],
                        },
                        "expenses": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "amount_paise": {"type": "integer", "description": "Whole paise (rupees * 100)"},
                                    "category": {"type": "string"},
                                    "note": {"type": "string"},
                                    "her_words": {"type": "string", "description": "Her exact words, copied from what she said, that show this."},
                                },
                                "required": ["amount_paise", "her_words"],
                            },
                        },
                        "needs": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "text": {"type": "string"},
                                    "category": {"type": "string"},
                                    "her_words": {"type": "string", "description": "Her exact words, copied from what she said, that show this."},
                                },
                                "required": ["text", "her_words"],
                            },
                        },
                        "medicine_taken": {
                            "type": "array",
                            "items": {"type": "object", "properties": {"medicine": {"type": "string"}, "her_words": {"type": "string", "description": "Her exact words, copied from what she said, that show this."}}, "required": ["medicine", "her_words"]},
                        },
                        "concerns": {
                            "type": "array",
                            "items": {"type": "object", "properties": {"text": {"type": "string"}, "her_words": {"type": "string", "description": "Her exact words, copied from what she said, that show this."}}, "required": ["text", "her_words"]},
                        },
                        "stories": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "kind": {"type": "string", "enum": list(STORY_ALLOWED)},
                                    "text": {"type": "string"},
                                    "question": {"type": "string"},
                                    "her_words": {"type": "string", "description": "Her exact words, copied from what she said, that show this."},
                                },
                                "required": ["kind", "text", "her_words"],
                            },
                        },
                    },
                },
            },
        }
    ]


def parse_extraction(name: str | None, arguments: str | None) -> ExtractionResult | None:
    if name != "record_care_data":
        return None
    try:
        payload = json.loads(arguments or "{}")
    except ValueError:
        return None
    if not isinstance(payload, dict):
        return None
    raw_holds = payload.get("hold_back") or []
    holds = {item for item in raw_holds if isinstance(item, str) and item in HOLDABLE} if isinstance(raw_holds, list) else set()
    proposals: list[Proposal] = []
    for entry in payload.get("readings") or []:
        if isinstance(entry, dict):
            proposals.append(Proposal("reading", entry))
    if isinstance(payload.get("mood"), dict) and payload["mood"].get("score") is not None:
        proposals.append(Proposal("mood", payload["mood"]))
    for entry in payload.get("expenses") or []:
        if isinstance(entry, dict):
            proposals.append(Proposal("expense", entry))
    for entry in payload.get("needs") or []:
        if isinstance(entry, dict):
            proposals.append(Proposal("need", entry))
    for entry in payload.get("medicine_taken") or []:
        if isinstance(entry, str):
            proposals.append(Proposal("medicine_taken", {"medicine": entry or None}))
        elif isinstance(entry, dict):
            proposals.append(Proposal("medicine_taken", entry))
    for entry in payload.get("concerns") or []:
        if isinstance(entry, str):
            proposals.append(Proposal("concern", {"text": entry}))
        elif isinstance(entry, dict):
            proposals.append(Proposal("concern", entry))
    for entry in payload.get("stories") or []:
        if isinstance(entry, dict):
            proposals.append(Proposal("story", entry))
    raw_items = payload.get("items") or []
    if isinstance(raw_items, list):
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            kind, args = entry.get("kind"), entry.get("args")
            if isinstance(kind, str) and kind in PROPOSAL_KINDS and isinstance(args, dict):
                proposals.append(Proposal(kind, args))
    return ExtractionResult(proposals, holds)


def extractor_prompt(elder: Member, medicines: list[Medicine], language: str, by: Member | None = None) -> str:
    med_names = ", ".join(m.name for m in medicines) or "none"
    lang_name = LANGUAGE_NAMES.get(language, "English")
    return (
        f"You extract structured care records from what {address_of(elder)} (speaks {lang_name}) says. "
        f"Active medicines on file: {med_names}. "
        "Call record_care_data using only the exact schema fields: "
        "readings (bp with systolic+diastolic, or sugar/weight/temperature with value+unit), "
        "mood (score 1-5, words), "
        "expenses (only actual money spent, amount_paise = integer rupees*100, category, note — never 0), "
        "needs (items she ran out of, needs, or wants bought, with text and category), "
        "medicine_taken (medicine names taken), "
        "concerns (non-emergency symptoms), "
        "stories (kind story/memory/recipe, text, question): only when she actually tells a story, memory or recipe, never for a question she asks, a request, or a message she wants passed on to someone. "
        "Every item must carry her_words: the exact words she said that show it. Record only what she actually said; never guess. "
        "If she asks not to tell the family, include affected categories in hold_back. "
        "For greetings, chitchat, or call/game requests, pass empty arrays."
        + (f" This update was written by {by.name}, a family member, about {address_of(elder)}; record what {by.name} reports (money {by.name} spent, things bought, tablets given)." if by else "")
    )


_PRIVACY_NORMALISED = tuple(normalise(p) for p in PRIVACY_PHRASES)


def detect_hold_back(text: str) -> set[str]:
    low = normalise(text.replace("’", "'"))
    if any(p in low for p in _PRIVACY_NORMALISED):
        return set(HOLDABLE)
    return set()


def _infer_expense_category(text: str) -> str | None:
    low = text.lower()
    for category, words in EXPENSE_CATEGORIES:
        if any(w in low for w in words):
            return category
    return None


def _medicine_named(text: str, medicines: list[Medicine]) -> Medicine | None:
    low = text.lower()
    words = set(re.findall(r"\w+", low))
    hits = [m for m in medicines if m.name.lower() in low or (set(re.findall(r"\w+", m.name.lower())) - GENERIC_MED_WORDS) & words]
    return hits[0] if len(hits) == 1 else None


def _paise(amount: str) -> int:
    return round(float(amount.replace(",", "")) * 100)


def purchase_proposals(text: str, medicines: list[Medicine]) -> list[Proposal]:
    if not PURCHASE_RE.search(text):
        return []
    count = TABLET_COUNT_RE.search(text)
    medicine = _medicine_named(text, medicines)
    if not count or medicine is None or not 0 < int(count.group(1)) <= MAX_PURCHASE:
        return []
    out = [Proposal("refill", {"medicine_id": medicine.id, "tablets": int(count.group(1)), "from_code": True})]
    paid = EXPENSE_RE.search(text)
    if paid:
        out.append(Proposal("expense", {"amount_paise": _paise(paid.group(1)), "category": "medicines", "note": text[:160], "from_code": True}))
    return out


def rule_extract(text: str, medicines: list[Medicine]) -> ExtractionResult:
    proposals: list[Proposal] = []
    holds = detect_hold_back(text)
    low = text.lower()

    for match in BP_RE.finditer(text):
        proposals.append(Proposal("reading", {"kind": "bp", "systolic": int(match.group(1)), "diastolic": int(match.group(2))}))

    for match in SUGAR_RE.finditer(text):
        proposals.append(Proposal("reading", {"kind": "sugar", "value": float(match.group(1)), "unit": "mg/dL"}))

    for match in TEMP_RE.finditer(text):
        val = float(match.group(1))
        unit_raw = (match.group(2) or "").strip().lower().replace("°", "")
        unit = "C" if unit_raw == "c" else "F" if unit_raw == "f" else ("F" if val >= 86 else "C")
        proposals.append(Proposal("reading", {"kind": "temperature", "value": val, "unit": unit}))

    for match in WEIGHT_RE.finditer(text):
        proposals.append(Proposal("reading", {"kind": "weight", "value": float(match.group(1)), "unit": "kg"}))

    amounts = [m.group(1) for m in EXPENSE_RE.finditer(text)]
    if not amounts and SPEND_WORDS.search(text):
        amounts = [m.group(1) for m in AMOUNT_THEN_RUPEES.finditer(text)]
    for amount in amounts:
        amount_paise = _paise(amount)
        proposals.append(
            Proposal(
                "expense",
                {"amount_paise": amount_paise, "category": _infer_expense_category(text), "note": text[:160]},
            )
        )

    matched_med = next((m.name for m in medicines if m.name.lower() in low), None)
    if MED_VERB_RE.search(text) and (MED_NOUN_RE.search(text) or matched_med):
        proposals.append(Proposal("medicine_taken", {"medicine": matched_med}))

    need_match = NEED_RE.search(text)
    if need_match:
        raw_need = NEED_STOP_RE.split(need_match.group(1))[0].strip(" .,!?;:")
        if raw_need and not raw_need.lower().startswith(("to call", "to talk", "to speak", "help")):
            proposals.append(Proposal("need", {"text": raw_need[:160], "category": _infer_expense_category(raw_need)}))

    for score, phrases in MOOD_PATTERNS:
        if any(p in low for p in phrases):
            proposals.append(Proposal("mood", {"score": score, "words": text[:160]}))
            break

    for phrase in CONCERN_PATTERNS:
        if phrase in low:
            proposals.append(Proposal("concern", {"text": phrase}))
            break

    return ExtractionResult(proposals, holds, from_rules=True)


def _record_decision(
    session: Session,
    elder: Member,
    source: str,
    trace_id: str,
    utterance: str,
    kind: str,
    verdict: CaptureVerdict,
    reason: str,
    now: datetime,
    target_table: str | None = None,
    target_id: int | None = None,
    summary: str | None = None,
) -> CaptureDecision:
    row = CaptureDecision(
        family_id=elder.family_id,
        elder_id=elder.id,
        source=source,
        trace_id=trace_id,
        utterance=utterance[:500],
        kind=kind,
        verdict=verdict,
        reason=reason[:120],
        target_table=target_table,
        target_id=target_id,
        summary=summary[:300] if summary else None,
        created_at=now,
    )
    session.add(row)
    session.flush()
    return row


def _safety_alert_open(session: Session, elder: Member, now: datetime) -> bool:
    return session.scalar(
        select(Alert.id).where(
            Alert.member_id == elder.id, Alert.kind.in_(SAFETY_KINDS), Alert.handled_at.is_(None), Alert.created_at >= now - DEDUPE_WINDOW
        ).limit(1)
    ) is not None


def _apply_safety(session: Session, elder: Member, raw_text: str, source: str, trace_id: str, utterance: str, now: datetime) -> list[CaptureDecision]:
    return [_escalate(session, elder, signal, source, trace_id, utterance, now) for signal in safety.detect([raw_text])]


def escalate(session: Session, elder: Member, signal: str, text: str, now: datetime) -> CaptureDecision:
    return _escalate(session, elder, signal, "elder_voice", new_trace_id(), safety.mask_secrets(text)[:500], now)


def _escalate(session: Session, elder: Member, signal: str, source: str, trace_id: str, utterance: str, now: datetime) -> CaptureDecision:
    level = AlertLevel.URGENT if signal in ("emergency", "scam") else (AlertLevel.ACTION if signal == "stop" else AlertLevel.INFO)
    info = safety.emergency_info(session, elder) if signal == "emergency" else ""
    alert_text = safety.TEXT["alerts"][signal].format(address=address_of(elder), info=info)
    alert = create_alert(session, elder.family_id, elder.id, level, signal, alert_text, f"intake:{signal}:{elder.id}:{trace_id}", now)
    if signal == "stop":
        elder.status = MemberStatus.OPTED_OUT
    elif signal == "emergency":
        new_call(session, elder, safety.EMERGENCY_CALLBACK, now + safety.CALLBACK_DELAY, context={"alert_key": alert.dedupe_key}, trace_id=trace_id)
    return _record_decision(
        session,
        elder,
        source,
        trace_id,
        utterance,
        "safety",
        CaptureVerdict.ESCALATED,
        signal,
        now,
        target_table="alerts",
        target_id=alert.id,
        summary=alert_text,
    )


def _is_duplicate_reading(session: Session, elder_id: int, kind: str, fields: dict, now: datetime) -> bool:
    cutoff = now - DEDUPE_WINDOW
    rows = session.scalars(select(Reading).where(Reading.member_id == elder_id, Reading.kind == kind, Reading.at >= cutoff)).all()
    if kind == "bp":
        return any(r.systolic == fields["systolic"] and r.diastolic == fields["diastolic"] for r in rows)
    return any(r.value == fields["value"] and r.unit == fields["unit"] for r in rows)


def _is_duplicate_expense(session: Session, elder_id: int, amount_paise: int, category: str | None, now: datetime) -> bool:
    cutoff = now - DEDUPE_WINDOW
    row = session.scalar(
        select(Expense).where(
            Expense.member_id == elder_id,
            Expense.amount_paise == amount_paise,
            Expense.category == category,
            Expense.at >= cutoff,
        ).limit(1)
    )
    return row is not None


def _is_duplicate_need(session: Session, elder_id: int, text: str) -> bool:
    target = text.strip().lower()
    rows = session.scalars(select(Need).where(Need.member_id == elder_id, Need.status == NeedStatus.OPEN)).all()
    return any(r.text.strip().lower() == target for r in rows)


def _settle_need(session: Session, elder: Member, by: Member, text: str, now: datetime) -> Need | None:
    stems = {w[:5] for w in re.findall(r"[^\W\d_]{5,}", text.lower())}
    needs = session.scalars(
        select(Need).where(Need.member_id == elder.id, Need.status == NeedStatus.OPEN, or_(Need.claimed_by_id == by.id, Need.claimed_by_id.is_(None))).order_by(Need.id)
    )
    for need in needs:
        if stems & {w[:5] for w in re.findall(r"[^\W\d_]{5,}", need.text.lower())}:
            need.claimed_by_id = by.id
            set_need_status(session, need, NeedStatus.HANDLED, now, by.id)
            return need
    return None


def _resolve_medicine_taken(
    session: Session,
    elder: Member,
    medicine_name: str | None,
    masked: str,
    now: datetime,
    trace_id: str,
) -> tuple[ReminderEvent | None, str]:
    reminders = session.scalars(
        select(Reminder).where(
            Reminder.family_id == elder.family_id,
            Reminder.for_member_id == elder.id,
            Reminder.kind == ReminderKind.MEDICINE,
            Reminder.active.is_(True),
        ).order_by(Reminder.id)
    ).all()
    if not reminders:
        return None, "no_active_medicine_reminder"

    matched = reminders
    if medicine_name:
        needle = medicine_name.strip().lower()
        meds_by_id = {
            m.id: m
            for m in session.scalars(select(Medicine).where(Medicine.member_id == elder.id, Medicine.active.is_(True))).all()
        }
        filtered = [
            r
            for r in reminders
            if needle in r.title.lower() or (r.medicine_id in meds_by_id and needle in meds_by_id[r.medicine_id].name.lower())
        ]
        if not filtered:
            return None, "medicine_not_found"
        matched = filtered

    day = ist_date(now)
    day_start = ist_at(day, time(0, 0))
    day_end = day_start + timedelta(days=1)
    reminder_ids = [r.id for r in matched]
    open_events = session.scalars(
        select(ReminderEvent).where(
            ReminderEvent.reminder_id.in_(reminder_ids),
            ReminderEvent.scheduled_for >= day_start,
            ReminderEvent.scheduled_for < min(day_end, now + EARLY_DOSE),
            ReminderEvent.status.in_(OPEN_EVENT_STATES),
        )
    ).all()

    event = min(open_events, key=lambda e: abs((e.scheduled_for - now).total_seconds())) if open_events else None
    if event is None:
        candidates: list[tuple[datetime, Reminder]] = []
        for reminder in matched:
            for at in sched.occurrences(reminder.schedule, day_start, day_end):
                candidates.append((at, reminder))
        if not candidates:
            return None, "no_dose_scheduled_today"
        candidates = [pair for pair in candidates if pair[0] < now + EARLY_DOSE]
        if not candidates:
            return None, "no_dose_due_yet"
        at, reminder = min(candidates, key=lambda pair: abs((pair[0] - now).total_seconds()))
        existing = session.scalar(
            select(ReminderEvent).where(ReminderEvent.reminder_id == reminder.id, ReminderEvent.scheduled_for == at)
        )
        if existing is not None:
            if existing.status == EventStatus.DONE:
                return None, "already_recorded"
            event = existing
        else:
            event = ReminderEvent(reminder_id=reminder.id, scheduled_for=at, deliver_at=at, trace_id=trace_id)
            session.add(event)
            session.flush()

    event.status = EventStatus.DONE
    event.resolved_at = now
    event.outcome_text = masked[:300]
    med = session.get(Medicine, event.reminder.medicine_id) if event.reminder.medicine_id else None
    if med is not None and med.tablets_left is not None and med.tablets_left > 0:
        med.tablets_left -= 1
    session.flush()
    return event, med.name if med else event.reminder.title


def _apply_proposal(
    session: Session,
    elder: Member,
    proposal: Proposal,
    held_back: set[str],
    masked: str,
    ledger_utterance: str,
    source: str,
    trace_id: str,
    call_id: int | None,
    now: datetime,
    by: Member | None = None,
) -> CaptureDecision:
    kind = proposal.kind
    args = proposal.args
    shared = kind not in held_back
    verdict = CaptureVerdict.SAVED_SHARED if shared else CaptureVerdict.SAVED_PRIVATE
    reason = "recorded" if shared else "held_back_by_elder"
    private_summary = f"{kind} held back at {address_of(elder)}'s request"

    if kind == "reading":
        reading_kind = args.get("kind")
        if reading_kind not in check_in.READING_KINDS:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "unknown_reading_kind", now)
        fields = check_in._reading_fields(reading_kind, args)
        if fields is None:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "out_of_range_or_invalid", now)
        if _is_duplicate_reading(session, elder.id, reading_kind, fields, now):
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "duplicate", now)
        row = medical.record_reading(session, elder.family_id, elder.id, reading_kind, fields, now, call_id=call_id, shared=shared)
        summary = medical.reading_label(row) if shared else private_summary
        return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, verdict, reason, now, "readings", row.id, summary)

    if kind == "mood":
        if not elder.mood_consent:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "no_mood_consent", now)
        score = check_in._whole(args.get("score"), 1, 5)
        if score is None:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "invalid_mood_score", now)
        words = check_in._text(args.get("words"), 300)
        words = safety.mask_secrets(words) if words else None
        row = Mood(family_id=elder.family_id, member_id=elder.id, score=score, words=words, call_id=call_id, shared=shared, at=now)
        session.add(row)
        session.flush()
        if shared:
            check_in.check_low_mood(session, elder, now)
        summary = f"Mood {score}/5" if shared else private_summary
        return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, verdict, reason, now, "moods", row.id, summary)

    if kind == "refill":
        medicine = session.get(Medicine, args["medicine_id"])
        if medicine is None or medicine.member_id != elder.id:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "unknown_medicine", now)
        refills.refill(medicine, args["tablets"])
        session.flush()
        summary = f"{args['tablets']} {medicine.name} added, {medicine.tablets_left} left"
        return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, verdict, reason, now, "medicines", medicine.id, summary if shared else private_summary)

    if kind == "expense":
        amount = check_in._whole(args.get("amount_paise"), 1, check_in.MAX_PAISE)
        if amount is None:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "invalid_amount", now)
        note = check_in._text(args.get("note"), 300)
        category = spending_kind(check_in._text(args.get("category"), 40), note or "")
        note = safety.mask_secrets(note) if note else None
        payer = by or elder
        if _is_duplicate_expense(session, payer.id, amount, category, now):
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "duplicate", now)
        row = Expense(
            family_id=elder.family_id,
            member_id=payer.id,
            amount_paise=amount,
            category=category,
            note=note,
            call_id=call_id,
            shared=shared,
            at=now,
        )
        session.add(row)
        session.flush()
        label = f"Spent {rupees(amount)} ({category})" if category else f"Spent {rupees(amount)}"
        bought = _settle_need(session, elder, by, masked, now) if by else None
        if bought:
            label = f"{label}, {bought.text} bought"
        summary = label if shared else private_summary
        return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, verdict, reason, now, "expenses", row.id, summary)

    if kind == "need":
        text_val = check_in._text(args.get("text"), 500)
        if text_val is None:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "empty_need", now)
        text_val = safety.mask_secrets(text_val)
        if _is_duplicate_need(session, elder.id, text_val):
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "duplicate_open_need", now)
        category = check_in._text(args.get("category"), 40)
        row = create_need(session, elder, text_val, now, category, call_id=call_id, shared=shared)
        summary = f"Needs: {row.text}" if shared else private_summary
        return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, verdict, reason, now, "needs", row.id, summary)

    if kind == "medicine_taken":
        med_name = check_in._text(args.get("medicine"), 120)
        event, info = _resolve_medicine_taken(session, elder, med_name, masked, now, trace_id)
        if event is None:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, info, now)
        return _record_decision(
            session,
            elder,
            source,
            trace_id,
            ledger_utterance,
            kind,
            CaptureVerdict.SAVED_SHARED,
            "dose_confirmed",
            now,
            "reminder_events",
            event.id,
            f"Taken: {info}",
        )

    if kind == "concern":
        concern_text = check_in._text(args.get("text"), 300)
        if concern_text is None:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "empty_concern", now)
        concern_text = safety.mask_secrets(concern_text)
        if _safety_alert_open(session, elder, now):
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "safety_alert_open", now)
        key = f"intake_concern:{elder.id}:{trace_id}:{zlib.crc32(concern_text.encode()):08x}"
        alert_text = check_in.TEXT["alerts"]["concern"].format(address=address_of(elder), text=concern_text)
        alert = create_alert(session, elder.family_id, elder.id, AlertLevel.ACTION, "concern", alert_text, key, now)
        return _record_decision(
            session,
            elder,
            source,
            trace_id,
            ledger_utterance,
            kind,
            CaptureVerdict.ESCALATED,
            "health_concern",
            now,
            "alerts",
            alert.id,
            alert_text,
        )

    if kind == "story":
        story_text = check_in._text(args.get("text"), 2000)
        story_kind = args.get("kind", "story")
        if story_text is None or story_kind not in STORY_ALLOWED:
            return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "invalid_story", now)
        story_text = safety.mask_secrets(story_text)
        question = check_in._text(args.get("question"), 200)
        row = closeness.save_story(session, elder, story_text, story_kind, now, question=question, call_id=call_id)
        return _record_decision(
            session,
            elder,
            source,
            trace_id,
            ledger_utterance,
            kind,
            CaptureVerdict.SAVED_SHARED,
            "recorded",
            now,
            "stories",
            row.id,
            f"Saved {story_kind}",
        )

    return _record_decision(session, elder, source, trace_id, ledger_utterance, kind, CaptureVerdict.DROPPED, "unsupported_kind", now)


def decision_out(row: CaptureDecision, names: dict[int, str]) -> dict:
    return {
        "id": row.id,
        "elder_id": row.elder_id,
        "elder": names.get(row.elder_id),
        "source": row.source,
        "trace_id": row.trace_id,
        "utterance": row.utterance,
        "kind": row.kind,
        "verdict": row.verdict,
        "reason": row.reason,
        "target_table": row.target_table,
        "target_id": row.target_id,
        "summary": row.summary,
        "created_at_ist": ist_iso(row.created_at),
    }


def _readable(args: dict) -> bool:
    kind = args.get("kind")
    return kind in check_in.READING_KINDS and check_in._reading_fields(kind, args) is not None


def _extract(elder: Member, masked: str, language: str, medicines: list[Medicine], by: Member | None = None) -> ExtractionResult:
    try:
        extracted = get_extractor().extract(extractor_prompt(elder, medicines, language, by), masked, extractor_tools())
    except Exception:
        extracted = None
    if extracted is not None:
        said = detect_hold_back(masked)
        guessed = extracted.hold_back - {"need"}
        readings = [p for p in extracted.proposals if p.kind == "reading"]
        garbled = any(not _readable(p.args) for p in readings)
        if garbled:
            record("sarvam-105b", "extract", "invalid_reading", said=masked)
        measured = [
            Proposal(p.kind, {**p.args, "from_code": True})
            for p in rule_extract(masked, medicines).proposals
            if p.kind == "reading" and _readable(p.args) and (not readings or garbled)
        ]
        return ExtractionResult(extracted.proposals + measured, said | guessed, extracted.from_rules)
    return rule_extract(masked, medicines)


def _reply_for(decisions: list[CaptureDecision], elder: Member, language: str, to: Member | None = None) -> str | None:
    if any(d.kind == "safety" and d.reason == "emergency" for d in decisions):
        return line("emergency", language)
    if any(d.kind == "safety" and d.reason == "scam" for d in decisions):
        return line("scam", language)
    if any(d.kind == "safety" and d.reason == "stop" for d in decisions):
        return line("stop", language)
    if any(d.kind == "safety" and d.reason == "medical_advice" for d in decisions):
        return line("medical", language)
    saved = [d for d in decisions if d.verdict in (CaptureVerdict.SAVED_SHARED, CaptureVerdict.SAVED_PRIVATE, CaptureVerdict.ESCALATED)]
    if not saved:
        repeated = any(d.reason in ("duplicate", "already_recorded") and d.kind in ("expense", "reading", "medicine_taken") for d in decisions)
        return line("noted", language, name=address_of(to or elder)) if repeated else None
    english = (language or "").startswith("en")
    parts = [d.summary for d in saved if english and d.verdict == CaptureVerdict.SAVED_SHARED and d.summary]
    if any(d.verdict == CaptureVerdict.SAVED_PRIVATE for d in saved):
        parts.append(line("kept_private", language))
    if any(d.verdict == CaptureVerdict.ESCALATED and d.kind == "concern" for d in saved):
        parts.append(line("told_family", language))
    name = address_of(to or elder)
    return line("noted_with", language, name=name, parts=", ".join(parts)) if parts else line("noted", language, name=name)


def _spoken_forms(value) -> set[str]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return set()
    forms = {f"{number:g}"}
    if number.is_integer():
        forms.add(str(int(number)))
    return forms


def _grounded(proposal: Proposal, said: set[str], text: str, from_rules: bool) -> bool:
    if proposal.args.get("from_code"):
        return True
    if not from_rules and not closeness.said_in(proposal.args.get("her_words"), text):
        return False
    if proposal.kind == "reading":
        values = [proposal.args.get(k) for k in ("systolic", "diastolic", "value") if proposal.args.get(k) is not None]
    elif proposal.kind == "expense":
        amount = proposal.args.get("amount_paise")
        values = [amount / 100] if isinstance(amount, (int, float)) else [None]
    else:
        return True
    plausible = [v for v in values if isinstance(v, (int, float)) and v > 0]
    return len(plausible) < len(values) or all(_spoken_forms(v) & said for v in plausible)


STORY_ACTIVITIES = ("memory", "recipe", "story")
STORY_MIN_WORDS = 10


def _collecting_story(session: Session, elder: Member) -> bool:
    row = session.get(JoySession, elder.id)
    return row is not None and row.activity in STORY_ACTIVITIES


def orchestrate(
    session: Session,
    elder: Member,
    text: str,
    now: datetime,
    language: str | None = None,
    source: str = "elder_voice",
    call_id: int | None = None,
    trace_id: str | None = None,
    actor: Member | None = None,
) -> dict:
    if elder.role != Role.ELDER:
        raise ValueError("intake orchestration applies to elders only")
    by = actor if actor is not None and actor.id != elder.id else None
    if by is not None:
        if by.family_id != elder.family_id or by.role == Role.CHILD:
            raise ValueError("updates come from an adult in the family")
        source = MEMBER_SOURCE.format(by.id)
    trace = trace_id or new_trace_id()
    lang = language or elder.language
    masked = safety.mask_secrets(text or "").strip()
    if not masked:
        return {"trace_id": trace, "masked_text": "", "reply": None, "decisions": []}

    medicines = list(session.scalars(select(Medicine).where(Medicine.member_id == elder.id, Medicine.active.is_(True)).order_by(Medicine.id)))
    extraction = _extract(elder, masked, lang, medicines, by)
    bought = purchase_proposals(masked, medicines)
    if bought:
        kinds = {p.kind for p in bought}
        kept = [p for p in extraction.proposals if p.kind != "medicine_taken" and p.kind not in kinds]
        extraction = ExtractionResult(kept + bought, extraction.hold_back, extraction.from_rules)
    has_private = bool(extraction.hold_back) and any(p.kind in extraction.hold_back for p in extraction.proposals)
    ledger_utterance = "[held back at elder's request]" if has_private else masked

    decisions = [] if by else _apply_safety(session, elder, text, source, trace, ledger_utterance, now)
    said = set(NUMBER_RE.findall(masked))
    collecting = _collecting_story(session, elder)
    for proposal in extraction.proposals:
        if proposal.kind == "story" and masked.rstrip().endswith("?"):
            decisions.append(_record_decision(session, elder, source, trace, ledger_utterance, proposal.kind, CaptureVerdict.DROPPED, "a_question", now))
            continue
        if proposal.kind == "story" and len(masked.split()) < STORY_MIN_WORDS:
            decisions.append(_record_decision(session, elder, source, trace, ledger_utterance, proposal.kind, CaptureVerdict.DROPPED, "too_short_for_a_story", now))
            continue
        if proposal.kind == "story" and collecting:
            decisions.append(_record_decision(session, elder, source, trace, ledger_utterance, proposal.kind, CaptureVerdict.DROPPED, "activity_saves_it", now))
            continue
        if by is not None and proposal.kind in ONLY_SHE_CONFIRMS:
            decisions.append(_record_decision(session, elder, source, trace, ledger_utterance, proposal.kind, CaptureVerdict.DROPPED, "only_she_confirms", now))
            continue
        if not _grounded(proposal, said, masked, extraction.from_rules):
            record("sarvam-105b", "extract", "not_in_her_words", said=masked, kind=proposal.kind, args=proposal.args)
            decisions.append(_record_decision(session, elder, source, trace, ledger_utterance, proposal.kind, CaptureVerdict.DROPPED, "not_in_her_words", now))
            continue
        decisions.append(
            _apply_proposal(session, elder, proposal, extraction.hold_back, masked, ledger_utterance, source, trace, call_id, now, by)
        )

    if not decisions:
        decisions.append(
            _record_decision(session, elder, source, trace, masked, "chitchat", CaptureVerdict.DROPPED, "ephemeral_conversation", now)
        )

    names = closeness.names_of(session, elder.family_id)
    return {
        "trace_id": trace,
        "masked_text": masked,
        "reply": _reply_for(decisions, elder, lang, by),
        "decisions": [decision_out(d, names) for d in decisions],
    }


def chat_intake(session: Session, elder: Member, text: str, now: datetime, language: str) -> dict | None:
    if elder.role != Role.ELDER or not text.strip():
        return None
    result = orchestrate(session, elder, text, now, language=language, source="elder_voice")
    if result["reply"] is None:
        return None
    answer = {"reply": result["reply"], "trace_id": result["trace_id"], "captured": result["decisions"]}
    if any(d["kind"] == "safety" or (d["kind"] == "concern" and d["verdict"] == CaptureVerdict.ESCALATED) for d in result["decisions"]):
        from app.services import joys

        joys.end_activity(session, elder)
        return answer
    session.info[ACK_KEY] = answer
    return None


def chat_acknowledgement(session: Session, elder: Member, text: str, now: datetime, language: str) -> dict | None:
    return session.info.pop(ACK_KEY, None)


def family_ledger(
    session: Session,
    family_id: int,
    limit: int = 30,
    verdict: str | None = None,
    elder_id: int | None = None,
) -> list[dict]:
    query = select(CaptureDecision).where(CaptureDecision.family_id == family_id)
    if verdict:
        query = query.where(CaptureDecision.verdict == verdict)
    if elder_id is not None:
        query = query.where(CaptureDecision.elder_id == elder_id)
    rows = session.scalars(query.order_by(CaptureDecision.created_at.desc(), CaptureDecision.id.desc()).limit(limit)).all()
    names = closeness.names_of(session, family_id)
    return [decision_out(r, names) for r in rows]


def intake_section(session: Session, family_id: int, now: datetime) -> list[dict]:
    return family_ledger(session, family_id, limit=20)


def register() -> None:
    closeness.register_chat_fallback(chat_intake)
    closeness.register_chat_final(chat_acknowledgement)
    dashboard.register_section("intake", intake_section)
