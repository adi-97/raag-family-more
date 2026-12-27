from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.calls.service import address_of
from app.models import Alert, AlertLevel, Medicine, MedicalProfile, MedicalRecord, Member, Reading, RecordKind
from app.services.demo import DemoFamily, register_seeder
from app.services.reminder_admin import medicine_out
from app.timeutil import ist_date, to_ist

READINGS_LIMIT = 30
PROFILE_FIELDS = ("blood_group", "allergies", "conditions", "doctor_name", "doctor_phone", "hospital", "emergency_notes", "booking_app", "booking_url")
SCALAR_READINGS = {
    "sugar": ("mg/dL", 20, 600),
    "weight": ("kg", 20, 250),
    "pulse": ("bpm", 30, 220),
    "spo2": ("%", 50, 100),
    "temperature": ("F", 90, 110),
}
READING_KINDS = ("bp", *SCALAR_READINGS)
SYSTOLIC_RANGE = (60, 260)
DIASTOLIC_RANGE = (30, 160)

URGENT, ACTION = AlertLevel.URGENT, AlertLevel.ACTION
VITAL_NAMES = {"bp": "BP", "sugar": "blood sugar", "spo2": "oxygen (SpO₂)", "pulse": "pulse", "temperature": "temperature"}
VITAL_RULES = {
    "bp": ((URGENT, "very high", lambda s, d: s >= 180 or d >= 110), (ACTION, "high", lambda s, d: s >= 160 or d >= 100), (ACTION, "low", lambda s, d: s < 90)),
    "sugar": ((URGENT, "very low", lambda v: v < 70), (URGENT, "very high", lambda v: v >= 250), (ACTION, "high", lambda v: v >= 180)),
    "spo2": ((URGENT, "very low", lambda v: v < 90), (ACTION, "low", lambda v: v < 94)),
    "pulse": ((URGENT, "very low", lambda v: v < 45), (URGENT, "very high", lambda v: v > 130), (ACTION, "low", lambda v: v < 50), (ACTION, "high", lambda v: v > 110)),
    "temperature": ((URGENT, "high fever", lambda f: f >= 103), (URGENT, "very low", lambda f: f < 95), (ACTION, "fever", lambda f: f >= 100.4)),
}
ASK = {URGENT: "Please call {name} now.", ACTION: "Please check on {name}."}
FLAG_BY_LEVEL = {URGENT: "urgent", ACTION: "warn"}


def reading_label(reading: Reading) -> str:
    if reading.kind == "bp":
        return f"BP {reading.systolic}/{reading.diastolic}"
    return f"{reading.kind} {reading.value:g} {reading.unit}"


def _measures(reading: Reading) -> tuple | None:
    if reading.kind == "bp":
        return (reading.systolic, reading.diastolic) if reading.systolic is not None and reading.diastolic is not None else None
    if reading.value is None:
        return None
    return (reading.value * 9 / 5 + 32 if reading.unit == "C" else reading.value,)


def _vital_breach(reading: Reading) -> tuple[AlertLevel, str] | None:
    measures = _measures(reading)
    for level, word, hit in VITAL_RULES.get(reading.kind, ()) if measures else ():
        if hit(*measures):
            return level, f"{{name}}'s {VITAL_NAMES[reading.kind]} is {{value}}, {word}. {ASK[level]}"
    return None


def reading_flag(reading: Reading) -> str | None:
    breach = _vital_breach(reading)
    return FLAG_BY_LEVEL.get(breach[0]) if breach else None


def reading_out(reading: Reading) -> dict:
    return {
        "id": reading.id,
        "kind": reading.kind,
        "label": reading_label(reading),
        "systolic": reading.systolic,
        "diastolic": reading.diastolic,
        "value": reading.value,
        "unit": reading.unit,
        "flag": reading_flag(reading),
        "at_ist": to_ist(reading.at).isoformat(),
    }


def profile_out(profile: MedicalProfile | None) -> dict:
    out = {field: getattr(profile, field) if profile else None for field in PROFILE_FIELDS}
    out["updated_at_ist"] = to_ist(profile.updated_at).isoformat() if profile else None
    return out


def record_out(record: MedicalRecord) -> dict:
    return {"id": record.id, "kind": record.kind, "title": record.title, "on": record.on.isoformat(), "doctor": record.doctor, "notes": record.notes}


def upsert_profile(session: Session, member_id: int, values: dict, now: datetime) -> MedicalProfile:
    profile = session.scalar(select(MedicalProfile).where(MedicalProfile.member_id == member_id))
    if profile is None:
        profile = MedicalProfile(member_id=member_id)
        session.add(profile)
    for field, value in values.items():
        setattr(profile, field, value)
    profile.updated_at = now
    return profile


def medical_view(session: Session, member_id: int) -> dict:
    profile = session.scalar(select(MedicalProfile).where(MedicalProfile.member_id == member_id))
    records = session.scalars(select(MedicalRecord).where(MedicalRecord.member_id == member_id).order_by(MedicalRecord.on.desc(), MedicalRecord.id.desc()))
    medicines = session.scalars(select(Medicine).where(Medicine.member_id == member_id).order_by(Medicine.id))
    readings = session.scalars(
        select(Reading).where(Reading.member_id == member_id, Reading.shared.is_(True)).order_by(Reading.at.desc(), Reading.id.desc()).limit(READINGS_LIMIT)
    )
    return {
        "member_id": member_id,
        "profile": profile_out(profile),
        "records": [record_out(r) for r in records],
        "medicines": [medicine_out(session, m) for m in medicines],
        "readings": [reading_out(r) for r in readings],
    }


def _formatted_value(reading: Reading) -> tuple[str, str]:
    if reading.kind == "bp":
        value = f"{reading.systolic}/{reading.diastolic}"
        return value, value
    unit = reading.unit or SCALAR_READINGS.get(reading.kind, ("",))[0]
    number = f"{reading.value:g}"
    shown = {"%": f"{number}%", "F": f"{number}°F", "C": f"{number}°C"}.get(unit, f"{number} {unit}".strip())
    return shown, f"{number}C" if unit == "C" else number


def check_vital_alert(session: Session, reading: Reading, now: datetime | None = None) -> Alert | None:
    breach = _vital_breach(reading)
    if breach is None:
        return None
    level, template = breach
    member = session.get(Member, reading.member_id)
    name = address_of(member) if member else "Elder"
    value, sig = _formatted_value(reading)
    key = f"vital:{reading.member_id}:{reading.kind}:{sig}:{ist_date(reading.at)}"
    return create_alert(session, reading.family_id, reading.member_id, level, "vital", template.format(name=name, value=value), key, now)


def record_reading(
    session: Session,
    family_id: int,
    member_id: int,
    kind: str,
    fields: dict,
    at: datetime,
    *,
    call_id: int | None = None,
    shared: bool = True,
    now: datetime | None = None,
) -> Reading:
    reading = Reading(family_id=family_id, member_id=member_id, kind=kind, call_id=call_id, shared=shared, at=at, **fields)
    session.add(reading)
    session.flush()
    check_vital_alert(session, reading, now or at)
    return reading


def add_reading(session: Session, family_id: int, member_id: int, kind: str, fields: dict, at: datetime, now: datetime | None = None) -> Reading:
    reading = record_reading(session, family_id, member_id, kind, fields, at, now=now)
    session.commit()
    return reading


def scalar_fields(kind: str, value: float | None) -> dict | None:
    unit, low, high = SCALAR_READINGS[kind]
    if value is None or not low <= value <= high:
        return None
    return {"value": float(value), "unit": unit}


def bp_fields(systolic: int | None, diastolic: int | None) -> dict | None:
    if systolic is None or diastolic is None:
        return None
    if not (SYSTOLIC_RANGE[0] <= systolic <= SYSTOLIC_RANGE[1] and DIASTOLIC_RANGE[0] <= diastolic <= DIASTOLIC_RANGE[1]):
        return None
    return {"systolic": systolic, "diastolic": diastolic, "unit": "mmHg"} if systolic > diastolic else None


DEMO_PROFILE = {
    "blood_group": "B+",
    "allergies": "Penicillin",
    "conditions": "High blood pressure, Type 2 diabetes",
    "doctor_name": "Dr. Meena Raghavan",
    "doctor_phone": "+910000000201",
    "hospital": "City Care Hospital, Mylapore",
    "emergency_notes": "Keeps BP and sugar tablets in the kitchen shelf. Neighbour Mrs. Iyer has a spare key.",
}
DEMO_RECORDS = [
    (20, RecordKind.VISIT, "BP review", "Dr. Meena Raghavan", "BP 142/90. Continue Amlodipine 5 mg. Walk 20 min daily."),
    (18, RecordKind.REPORT, "HbA1c 8.2%", None, "High. Recheck in 3 months."),
    (20, RecordKind.PRESCRIPTION, "Amlodipine 5 mg, Metformin 500 mg", None, None),
]
DEMO_READINGS = [
    (6, {"kind": "bp", "systolic": 136, "diastolic": 86, "unit": "mmHg"}),
    (5, {"kind": "sugar", "value": 132.0, "unit": "mg/dL"}),
    (3, {"kind": "bp", "systolic": 144, "diastolic": 92, "unit": "mmHg"}),
    (2, {"kind": "sugar", "value": 118.0, "unit": "mg/dL"}),
]


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    amma, fid = demo.members["amma"], demo.family.id
    session.add(MedicalProfile(member_id=amma.id, updated_at=now, **DEMO_PROFILE))
    session.add_all(
        MedicalRecord(family_id=fid, member_id=amma.id, kind=kind, title=title, on=demo.today - timedelta(days=days), doctor=doctor, notes=notes)
        for days, kind, title, doctor, notes in DEMO_RECORDS
    )
    session.add_all(Reading(family_id=fid, member_id=amma.id, shared=True, at=now - timedelta(days=days), **fields) for days, fields in DEMO_READINGS)


def register() -> None:
    register_seeder(seed_demo)
