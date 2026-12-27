from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import adult_member, family_or_404, get_now, get_session, owned_or_404
from app.models import MedicalRecord, RecordKind
from app.schemas import trimmed
from app.services import medical
from app.services.medical import reading_out

router = APIRouter(prefix="/v1/families", tags=["medical"])

FUTURE_SLACK = timedelta(minutes=10)


class ProfileIn(BaseModel):
    blood_group: str | None = Field(default=None, max_length=8)
    allergies: str | None = Field(default=None, max_length=2000)
    conditions: str | None = Field(default=None, max_length=2000)
    doctor_name: str | None = Field(default=None, max_length=120)
    doctor_phone: str | None = Field(default=None, max_length=32)
    hospital: str | None = Field(default=None, max_length=160)
    emergency_notes: str | None = Field(default=None, max_length=2000)
    booking_app: str | None = Field(default=None, max_length=24, pattern=r"^[a-z0-9_]+$")
    booking_url: str | None = Field(default=None, max_length=500, pattern=r"^https://[^\s<>\"]+$")


class RecordIn(BaseModel):
    member_id: int
    kind: RecordKind
    title: trimmed(200)
    on: date
    doctor: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=4000)


class RecordPatch(BaseModel):
    kind: RecordKind | None = None
    title: trimmed(200) | None = None
    on: date | None = None
    doctor: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=4000)


class ReadingIn(BaseModel):
    member_id: int
    kind: Literal["bp", "sugar", "weight", "pulse", "spo2", "temperature"]
    systolic: int | None = None
    diastolic: int | None = None
    value: float | None = None
    at: AwareDatetime | None = None


def _record_or_404(session: Session, family_id: int, record_id: int) -> MedicalRecord:
    return owned_or_404(session, MedicalRecord, record_id, family_id, "record not found")


@router.get("/{family_id}/members/{member_id}/medical")
def get_medical(family_id: int, member_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    member = adult_member(session, family_id, member_id)
    return medical.medical_view(session, member.id)


@router.put("/{family_id}/members/{member_id}/medical/profile")
def put_profile(family_id: int, member_id: int, body: ProfileIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    member = adult_member(session, family_id, member_id)
    profile = medical.upsert_profile(session, member.id, body.model_dump(), now)
    session.commit()
    return medical.profile_out(profile)


@router.post("/{family_id}/medical/records", status_code=201)
def add_record(family_id: int, body: RecordIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    member = adult_member(session, family_id, body.member_id)
    record = MedicalRecord(family_id=family_id, **body.model_dump(exclude={"member_id"}), member_id=member.id, created_at=now)
    session.add(record)
    session.commit()
    return medical.record_out(record)


@router.patch("/{family_id}/medical/records/{record_id}")
def patch_record(family_id: int, record_id: int, body: RecordPatch, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    record = _record_or_404(session, family_id, record_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is None and field in ("kind", "title", "on"):
            raise HTTPException(422, f"{field} cannot be empty")
        setattr(record, field, value)
    session.commit()
    return medical.record_out(record)


@router.delete("/{family_id}/medical/records/{record_id}", status_code=204)
def delete_record(family_id: int, record_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    session.delete(_record_or_404(session, family_id, record_id))
    session.commit()


@router.post("/{family_id}/readings", status_code=201)
def add_reading(family_id: int, body: ReadingIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    member = adult_member(session, family_id, body.member_id)
    if body.at is not None and body.at > now + FUTURE_SLACK:
        raise HTTPException(422, "a reading cannot be from the future")
    if body.kind == "bp":
        fields = medical.bp_fields(body.systolic, body.diastolic)
    else:
        fields = medical.scalar_fields(body.kind, body.value)
    if fields is None:
        raise HTTPException(422, f"invalid {body.kind} reading")
    reading = medical.add_reading(session, family_id, member.id, body.kind, fields, body.at or now, now)
    return reading_out(reading)
