from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime
from app.timeutil import utcnow


class Role(StrEnum):
    ME = "me"
    ADULT = "adult"
    ELDER = "elder"
    CHILD = "child"
    RELATIVE = "relative"


ADULT_ROLES = (Role.ME, Role.ADULT)


class DeviceType(StrEnum):
    BASIC_PHONE = "basic_phone"
    SMARTPHONE = "smartphone"


class MemberStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    OPTED_OUT = "opted_out"
    DECEASED = "deceased"


class ConsentStatus(StrEnum):
    PENDING = "pending"
    GIVEN = "given"
    DECLINED = "declined"


class AgeBand(StrEnum):
    BABY = "baby"
    LITTLE = "little"
    SCHOOL = "school"
    TEEN = "teen"


class Channel(StrEnum):
    CALL = "call"
    NOTIFICATION = "notification"
    LINK = "link"


class ReminderKind(StrEnum):
    MEDICINE = "medicine"
    CHECK_IN = "check_in"
    VACCINE = "vaccine"
    APPOINTMENT = "appointment"
    FEE = "fee"
    BILL = "bill"
    SCHOOL = "school"
    GREETING = "greeting"
    VIDEO_CALL = "video_call"
    RENEWAL = "renewal"
    HOUSEHOLD = "household"
    HABIT = "habit"
    PET = "pet"
    PLANT = "plant"
    BRIEF = "brief"
    OTHER = "other"


class DoneRule(StrEnum):
    ACK = "ack"
    TAP = "tap"
    NONE = "none"


class EventStatus(StrEnum):
    PENDING = "pending"
    PLANNED = "planned"
    DELIVERED = "delivered"
    DONE = "done"
    LATER = "later"
    DECLINED = "declined"
    MISSED = "missed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class CallStatus(StrEnum):
    PLANNED = "planned"
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    NO_ANSWER = "no_answer"
    FAILED = "failed"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


class AlertLevel(StrEnum):
    URGENT = "urgent"
    ACTION = "action"
    INFO = "info"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


def _age_years(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def age_band_for(born: date, today: date) -> AgeBand | None:
    years = _age_years(born, today)
    if years < 0:
        return None
    if years <= 2:
        return AgeBand.BABY
    if years <= 7:
        return AgeBand.LITTLE
    if years <= 12:
        return AgeBand.SCHOOL
    if years <= 17:
        return AgeBand.TEEN
    return None


class Family(Base):
    __tablename__ = "families"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    members: Mapped[list["Member"]] = relationship(back_populates="family")
    settings: Mapped["FamilySettings | None"] = relationship(back_populates="family", uselist=False)


class FamilySettings(Base):
    __tablename__ = "family_settings"

    family_id: Mapped[int] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), primary_key=True)
    code_word: Mapped[str | None] = mapped_column(String(64))
    inbound_start: Mapped[str] = mapped_column(String(5), default="08:00")
    inbound_end: Mapped[str] = mapped_column(String(5), default="20:00")
    standing_limit_paise: Mapped[int] = mapped_column(Integer, default=0)
    prefs: Mapped[dict | None] = mapped_column(JSON)

    family: Mapped[Family] = relationship(back_populates="settings")


class Member(Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    family_id: Mapped[int] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(16))
    time_zone: Mapped[str | None] = mapped_column(String(64))
    phone: Mapped[str | None] = mapped_column(String(32))
    device_type: Mapped[str | None] = mapped_column(String(16))
    birth_date: Mapped[date | None] = mapped_column(Date)
    consent_status: Mapped[str] = mapped_column(String(16), default=ConsentStatus.PENDING)
    mood_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    call_window_start: Mapped[str] = mapped_column(String(5), default="09:00")
    call_window_end: Mapped[str] = mapped_column(String(5), default="20:00")
    max_calls_per_day: Mapped[int] = mapped_column(Integer, default=4)
    status: Mapped[str] = mapped_column(String(16), default=MemberStatus.ACTIVE)
    paused_until: Mapped[date | None] = mapped_column(Date)
    remembrance_date: Mapped[date | None] = mapped_column(Date)
    form_of_address: Mapped[str | None] = mapped_column(String(40))
    relation: Mapped[str | None] = mapped_column(String(40))
    photo_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    address: Mapped[str | None] = mapped_column(Text)
    link_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    login_id: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    family: Mapped[Family] = relationship(back_populates="members")

    def age_band(self, today: date) -> AgeBand | None:
        if self.role != Role.CHILD or self.birth_date is None:
            return None
        return age_band_for(self.birth_date, today)


class ParentConsent(Base):
    __tablename__ = "parent_consents"

    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"))
    consented_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    scope: Mapped[str] = mapped_column(String(200), default="reminders")


class Clip(Base):
    __tablename__ = "clips"

    id: Mapped[int] = mapped_column(primary_key=True)
    family_id: Mapped[int] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), index=True)
    recorded_by_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(Text)
    audio_path: Mapped[str | None] = mapped_column(String(300))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Medicine(Base):
    __tablename__ = "medicines"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    instructions: Mapped[str | None] = mapped_column(String(200))
    tablets_left: Mapped[int | None] = mapped_column(Integer)
    low_warned_on: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("medical_documents.id", ondelete="SET NULL"), index=True)


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(primary_key=True)
    family_id: Mapped[int] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), index=True)
    for_member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"), index=True)
    reminded_member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(String(200))
    channel: Mapped[str] = mapped_column(String(16))
    schedule: Mapped[dict] = mapped_column(JSON)
    opening_clip_id: Mapped[int | None] = mapped_column(ForeignKey("clips.id", ondelete="SET NULL"))
    done_rule: Mapped[str] = mapped_column(String(8), default=DoneRule.ACK)
    amount_paise: Mapped[int | None] = mapped_column(Integer)
    medicine_id: Mapped[int | None] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    for_member: Mapped[Member] = relationship(foreign_keys=[for_member_id])
    reminded_member: Mapped[Member] = relationship(foreign_keys=[reminded_member_id])
    opening_clip: Mapped[Clip | None] = relationship()


class Call(Base):
    __tablename__ = "calls"
    __table_args__ = (Index("ix_calls_status_provider", "status", "provider"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    family_id: Mapped[int] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(24))
    scheduled_for: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    status: Mapped[str] = mapped_column(String(16), default=CallStatus.PLANNED)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    retry_of_id: Mapped[int | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"))
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    to_phone: Mapped[str | None] = mapped_column(String(32))
    provider: Mapped[str | None] = mapped_column(String(24))
    provider_attempt_id: Mapped[str | None] = mapped_column(String(100))
    script: Mapped[dict | None] = mapped_column(JSON)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    transcript: Mapped[str | None] = mapped_column(Text)
    trace_id: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ReminderEvent(Base):
    __tablename__ = "reminder_events"
    __table_args__ = (UniqueConstraint("reminder_id", "scheduled_for", name="uq_reminder_occurrence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    reminder_id: Mapped[int] = mapped_column(ForeignKey("reminders.id", ondelete="CASCADE"), index=True)
    scheduled_for: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    deliver_at: Mapped[datetime] = mapped_column(UTCDateTime)
    status: Mapped[str] = mapped_column(String(16), default=EventStatus.PENDING)
    call_id: Mapped[int | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"), index=True)
    outcome_text: Mapped[str | None] = mapped_column(Text)
    skip_reason: Mapped[str | None] = mapped_column(String(64))
    later_count: Mapped[int] = mapped_column(Integer, default=0)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    trace_id: Mapped[str] = mapped_column(String(32))

    reminder: Mapped[Reminder] = relationship()


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    family_id: Mapped[int] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), index=True)
    member_id: Mapped[int | None] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"))
    level: Mapped[str] = mapped_column(String(8))
    kind: Mapped[str] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(Text)
    dedupe_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    handled_by_id: Mapped[int | None] = mapped_column(ForeignKey("members.id", ondelete="SET NULL"))
    handled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    assigned_to_id: Mapped[int | None] = mapped_column(ForeignKey("members.id", ondelete="SET NULL"))
    pushed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    family_id: Mapped[int] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("reminder_events.id", ondelete="CASCADE"), unique=True)
    channel: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default=JobStatus.QUEUED, index=True)
    run_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)
    locked_by: Mapped[str | None] = mapped_column(String(64))
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_error: Mapped[str | None] = mapped_column(Text)
    dedupe_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    trace_id: Mapped[str] = mapped_column(String(32))
    family_id: Mapped[int | None] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
