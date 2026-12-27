import json
import re
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.service import caregiver
from app.files import image_kind
from app.languages import Language
from app.models import EventStatus, Medicine, MedicalDocument, Member, Postcard, Reminder, ReminderEvent, Role
from app.services.demo import DemoFamily, register_seeder
from app.services.setup_talk import times_in
from app.services.translation import translate
from app.timeutil import ist_date

KINDS = ("prescription", "lab_report", "discharge", "other")
MAX_BYTES = 6_000_000
READING, READ, UNREAD, FAILED = "reading", "read", "unread", "failed"
DONE_STATES = {"completed", "partially_completed"}
STOP_STATES = DONE_STATES | {"failed", "rejected"}
POLL_EVERY = timedelta(seconds=6)
GIVE_UP_AFTER = timedelta(minutes=6)
UNSURE = 0.6
RESOLVED = (EventStatus.DONE, EventStatus.MISSED, EventStatus.DECLINED)
HEALTH = "health"
SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {"type": "string", "enum": ["prescription", "lab_report", "discharge_summary", "other"]},
        "patient_name": {"type": "string"},
        "doctor_name": {"type": "string"},
        "hospital": {"type": "string"},
        "date": {"type": "string", "description": "Date on the document, YYYY-MM-DD"},
        "medicines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Medicine name with strength, e.g. Amlodipine 5 mg"},
                    "dose": {"type": "string"},
                    "when": {"type": "string", "description": "Timing exactly as written, e.g. 1-0-1 after food, at night"},
                    "duration": {"type": "string"},
                },
            },
        },
        "tests": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "value": {"type": "string"},
                    "unit": {"type": "string"},
                    "reference_range": {"type": "string"},
                },
            },
        },
        "diagnoses": {"type": "array", "items": {"type": "string"}},
        "advice": {"type": "array", "items": {"type": "string"}},
        "follow_up": {"type": "string"},
    },
}
DOSE_PATTERN = re.compile(r"^\s*([01½])\s*-\s*([01½])\s*-\s*([01½])")
DOSE_TIMES = ("09:00", "14:00", "21:00")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
UPPER_ONLY = re.compile(r"^(?:[a-z ]*:\s*)?(?:<|≤|=<|upto|up to|below|less than|under|lower than|not more than|max)")
LOWER_ONLY = re.compile(r"^(?:[a-z ]*:\s*)?(?:>|≥|=>|above|more than|over|greater than|at least|min)")


class DocReader(Protocol):
    def start(self, data: bytes, content_type: str, filename: str, schema: str) -> str | None: ...

    def poll(self, job_id: str) -> tuple[str, dict | None, dict | None]: ...


class NullDocReader:
    def start(self, data: bytes, content_type: str, filename: str, schema: str) -> str | None:
        return None

    def poll(self, job_id: str) -> tuple[str, dict | None, dict | None]:
        return "failed", None, None


_reader: DocReader = NullDocReader()


def set_reader(reader: DocReader) -> None:
    global _reader
    _reader = reader


class DocumentError(ValueError):
    pass


def sniff(data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise DocumentError("the file is too large; keep it under 6 MB")
    kind = "application/pdf" if data.startswith(b"%PDF") else image_kind(data)
    if kind:
        return kind
    raise DocumentError("use a PDF or a photo (JPEG, PNG or WebP)")


def upload(session: Session, member: Member, kind: str, filename: str, data: bytes, now: datetime) -> MedicalDocument:
    if kind not in KINDS:
        raise DocumentError("choose prescription, lab report, discharge summary or other")
    content_type = sniff(data)
    doc = MedicalDocument(
        family_id=member.family_id, member_id=member.id, kind=kind, filename=filename[:200] or "document",
        content_type=content_type, data=data, status=UNREAD, created_at=now,
    )
    session.add(doc)
    session.flush()
    try:
        doc.job_id = _reader.start(data, content_type, doc.filename, json.dumps(SCHEMA))
    except Exception:
        doc.job_id = None
    doc.status = READING if doc.job_id else UNREAD
    doc.checked_at = now
    return doc


def refresh(doc: MedicalDocument, now: datetime) -> None:
    if doc.status != READING or (doc.checked_at and now - doc.checked_at < POLL_EVERY):
        return
    doc.checked_at = now
    try:
        status, result, confidence = _reader.poll(doc.job_id)
    except Exception:
        status, result, confidence = "running", None, None
    if status in DONE_STATES and isinstance(result, dict):
        doc.status, doc.result, doc.confidence = READ, result, confidence if isinstance(confidence, dict) else None
    elif status in STOP_STATES or now - doc.created_at > GIVE_UP_AFTER:
        doc.status = FAILED


def _number(text) -> float | None:
    found = NUMBER.search(str(text or "").replace(",", ""))
    return float(found.group()) if found else None


def flag_of(value, reference: str | None) -> str | None:
    number = _number(value)
    if number is None or not reference:
        return None
    ref = reference.replace(",", "").replace("–", "-").strip().lower()
    bounds = NUMBER.findall(ref)
    if UPPER_ONLY.match(ref) and bounds:
        return "high" if number > float(bounds[0]) else "normal"
    if LOWER_ONLY.match(ref) and bounds:
        return "low" if number < float(bounds[0]) else "normal"
    if len(bounds) >= 2:
        low, high = float(bounds[0]), float(bounds[1])
        return "low" if number < low else "high" if number > high else "normal"
    return None


def _key(name: str) -> str:
    words = re.findall(r"[a-z]+", name.lower())
    return words[0] if words else ""


def suggested_times(*parts: str | None) -> list[str]:
    said = " ".join(p for p in parts if p).strip()
    for piece in (p for p in parts if p):
        dose = DOSE_PATTERN.match(piece)
        if dose:
            return [at for at, mark in zip(DOSE_TIMES, dose.groups()) if mark != "0"]
    return times_in(said)


def _unsure(confidence: dict | None) -> list[str]:
    found: list[str] = []

    def walk(node, path):
        if isinstance(node, dict):
            if isinstance(node.get("confidence"), (int, float)) and set(node) <= {"confidence", "sources"}:
                if node["confidence"] < UNSURE:
                    found.append(path)
                return
            for key, value in node.items():
                walk(value, f"{path}.{key}" if path else key)
        elif isinstance(node, list):
            for i, value in enumerate(node):
                walk(value, f"{path}[{i}]")

    walk(confidence or {}, "")
    return found


def adherence(session: Session, medicine_id: int) -> dict:
    statuses = session.scalars(
        select(ReminderEvent.status).join(Reminder, ReminderEvent.reminder_id == Reminder.id).where(Reminder.medicine_id == medicine_id, ReminderEvent.status.in_(RESOLVED))
    ).all()
    return {"taken": sum(1 for s in statuses if s == EventStatus.DONE), "due": len(statuses)}


def _reminder_of(session: Session, medicine: Medicine) -> dict:
    reminder = session.scalar(select(Reminder).where(Reminder.medicine_id == medicine.id).limit(1))
    times = (reminder.schedule or {}).get("times", []) if reminder else []
    return {"times": times, **adherence(session, medicine.id)}


def insights(session: Session, doc: MedicalDocument) -> dict:
    result = doc.result or {}
    current = session.scalars(select(Medicine).where(Medicine.member_id == doc.member_id, Medicine.active.is_(True))).all()
    have = {_key(m.name): m for m in current}
    from_here = {_key(m.name): m for m in current if m.document_id == doc.id}
    tests = []
    for test in result.get("tests") or []:
        if isinstance(test, dict) and test.get("name"):
            tests.append({**test, "flag": flag_of(test.get("value"), test.get("reference_range"))})
    medicines = []
    for item in result.get("medicines") or []:
        if isinstance(item, dict) and item.get("name"):
            match = have.get(_key(item["name"]))
            linked = from_here.get(_key(item["name"]))
            medicines.append({
                **item,
                "on_list": match is not None,
                "medicine_id": match.id if match else None,
                "times": suggested_times(item.get("dose"), item.get("when")),
                "reminder": _reminder_of(session, linked) if linked else None,
            })
    listed = {_key(m["name"]) for m in medicines}
    not_listed = [m.name for m in current if _key(m.name) not in listed] if doc.kind == "prescription" and medicines else []
    return {
        "tests": tests,
        "out_of_range": [t for t in tests if t["flag"] in ("high", "low")],
        "medicines": medicines,
        "not_on_prescription": not_listed,
        "unsure": _unsure(doc.confidence),
    }


def doc_out(session: Session, doc: MedicalDocument) -> dict:
    result = doc.result or {}
    return {
        "id": doc.id,
        "member_id": doc.member_id,
        "kind": doc.kind,
        "filename": doc.filename,
        "content_type": doc.content_type,
        "has_file": bool(doc.data),
        "status": doc.status,
        "created_at": doc.created_at.isoformat(),
        "doctor": result.get("doctor_name"),
        "hospital": result.get("hospital"),
        "date": result.get("date"),
        "diagnoses": result.get("diagnoses") or [],
        "advice": result.get("advice") or [],
        "follow_up": result.get("follow_up"),
        "insights": insights(session, doc) if doc.status == READ else None,
        "explained_at": doc.explained_at.isoformat() if doc.explained_at else None,
    }


def _medicine_words(m: dict) -> str:
    when = ", ".join(p for p in (m.get("dose"), m.get("when")) if p)
    return f"{m['name']} ({when})" if when else m["name"]


def _test_words(t: dict) -> str:
    side = "higher" if t["flag"] == "high" else "lower"
    return f"{t['name']} is {t.get('value', '')} {t.get('unit') or ''}".rstrip() + f", {side} than normal"


def plain_summary(session: Session, doc: MedicalDocument) -> str:
    result = doc.result or {}
    found = insights(session, doc)
    doctor = result.get("doctor_name") or "The doctor"
    parts = []
    if found["medicines"]:
        parts.append(f"{doctor} gave you {len(found['medicines'])} medicines: " + "; ".join(_medicine_words(m) for m in found["medicines"]) + ".")
        if any(m["reminder"] for m in found["medicines"]):
            parts.append("I will remind you when it is time to take them.")
    if found["out_of_range"]:
        parts.append(f"{doctor} checked your tests. These need care: " + "; ".join(_test_words(t) for t in found["out_of_range"]) + ".")
    elif found["tests"]:
        parts.append("All your test results are normal.")
    if result.get("advice"):
        parts.append("Doctor's advice: " + "; ".join(result["advice"]) + ".")
    if result.get("follow_up"):
        parts.append(f"Next visit: {result['follow_up']}.")
    return " ".join(parts) or f"{doctor} sent a {doc.kind.replace('_', ' ')}."


def explain(session: Session, doc: MedicalDocument, now: datetime) -> Postcard:
    elder = session.get(Member, doc.member_id)
    if doc.status != READ:
        raise DocumentError("the document has not been read yet")
    if elder.role != Role.ELDER:
        raise DocumentError("explaining is for the elder's own documents")
    if doc.explained_at and ist_date(doc.explained_at) == ist_date(now):
        raise DocumentError("already explained today")
    sender = caregiver(session, doc.family_id)
    if sender is None:
        raise DocumentError("add a family member to send it from")
    text = plain_summary(session, doc)
    translation = translate(text, Language.ENGLISH, elder.language)
    card = Postcard(
        family_id=doc.family_id, from_member_id=sender.id, to_member_id=elder.id, original_text=text, original_language=Language.ENGLISH,
        target_language=elder.language, translated_text=translation.text, translation_status=translation.status, kind=HEALTH, created_at=now,
    )
    session.add(card)
    doc.explained_at = now
    session.flush()
    return card


def listed(session: Session, family_id: int, now: datetime) -> list[dict]:
    docs = session.scalars(select(MedicalDocument).where(MedicalDocument.family_id == family_id).order_by(MedicalDocument.created_at.desc())).all()
    for doc in docs:
        refresh(doc, now)
    return [doc_out(session, d) for d in docs]


SAMPLE = {
    "document_type": "lab_report",
    "doctor_name": "Dr. Meena Raghavan",
    "hospital": "Kauvery Diagnostics",
    "tests": [
        {"name": "HbA1c", "value": "8.2", "unit": "%", "reference_range": "4.0 - 5.6"},
        {"name": "Fasting blood sugar", "value": "156", "unit": "mg/dL", "reference_range": "70 - 100"},
        {"name": "LDL cholesterol", "value": "142", "unit": "mg/dL", "reference_range": "< 100"},
        {"name": "Creatinine", "value": "1.0", "unit": "mg/dL", "reference_range": "0.6 - 1.2"},
        {"name": "Haemoglobin", "value": "11.2", "unit": "g/dL", "reference_range": "12.0 - 15.5"},
    ],
    "diagnoses": ["Type 2 diabetes, not well controlled"],
    "advice": ["Repeat HbA1c in 3 months", "Walk 30 minutes daily"],
    "follow_up": "Review with diabetologist in 2 weeks",
}


PRESCRIPTION = {
    "document_type": "prescription",
    "doctor_name": "Dr. Meena Raghavan",
    "hospital": "Kauvery Hospital",
    "medicines": [
        {"name": "Metformin 500 mg", "dose": "1-0-1", "when": "after food", "duration": "3 months"},
        {"name": "Atorvastatin 10 mg", "dose": "0-0-1", "when": "after dinner", "duration": "3 months"},
    ],
    "diagnoses": ["Type 2 diabetes", "High cholesterol"],
    "advice": ["Walk 30 minutes daily", "Less rice and sweets"],
    "follow_up": "Review in 2 weeks",
}


def seed_document(session: Session, seeded: DemoFamily, now: datetime) -> None:
    amma = seeded.members["amma"]
    for kind, filename, result, age in (
        ("lab_report", "blood-test-december.pdf", SAMPLE, timedelta(days=2)),
        ("prescription", "prescription-dr-meena.pdf", PRESCRIPTION, timedelta(hours=20)),
    ):
        session.add(
            MedicalDocument(
                family_id=seeded.family.id, member_id=amma.id, kind=kind, filename=filename,
                content_type="application/pdf", data=b"", status=READ, result=result, created_at=now - age,
            )
        )


def register() -> None:
    register_seeder(seed_document)
