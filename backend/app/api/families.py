import secrets
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, member_in_family, member_out
from app.languages import Language
from app.models import (
    ADULT_ROLES,
    Alert,
    Channel,
    Clip,
    ConsentStatus,
    DeviceType,
    DoneRule,
    EventStatus,
    Family,
    FamilySettings,
    MedicalDocument,
    Medicine,
    Member,
    MemberStatus,
    ParentConsent,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
)
from app.reminders import manage, schedule as sched
from app.reminders.engine import ReminderRuleError, reopen_lifted, validate_reminder
from app.services import dashboard, prefs, refills, reminder_admin, users
from app.timeutil import parse_hhmm, to_ist

router = APIRouter(prefix="/v1/families", tags=["families"])


class OwnerIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    language: Language
    phone: str | None = None


PHONE = r"^\+?[0-9][0-9 -]{6,18}$"


class MemberIn(BaseModel):
    role: Role
    name: str = Field(min_length=1, max_length=120)
    language: Language
    phone: str | None = Field(None, pattern=PHONE)
    device_type: DeviceType | None = None
    birth_date: date | None = None
    form_of_address: str | None = Field(None, max_length=40)
    relation: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=400)
    parent_id: int | None = None
    parent_consent: bool = False


class MemberPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    language: Language | None = None
    phone: str | None = Field(None, pattern=PHONE)
    device_type: DeviceType | None = None
    birth_date: date | None = None
    form_of_address: str | None = Field(None, max_length=40)
    relation: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=400)
    max_calls_per_day: int | None = Field(None, ge=1, le=4)
    status: MemberStatus | None = None
    paused_until: date | None = None
    consent_status: ConsentStatus | None = None
    mood_consent: bool | None = None
    call_window_start: str | None = None
    call_window_end: str | None = None


class MedicineIn(BaseModel):
    member_id: int
    name: str = Field(min_length=1, max_length=120)
    instructions: str | None = None
    times: list[str] = Field(min_length=1)
    opening_clip_id: int | None = None
    tablets_left: int | None = Field(default=None, ge=0, le=1000)
    document_id: int | None = None


class ReminderIn(BaseModel):
    for_member_id: int
    reminded_member_id: int
    kind: ReminderKind
    title: str = Field(min_length=1, max_length=200)
    channel: Channel
    schedule: dict
    done_rule: DoneRule = DoneRule.TAP
    amount_paise: int | None = Field(default=None, ge=0)
    opening_clip_id: int | None = None


class ReminderPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    schedule: dict | None = None
    amount_paise: int | None = Field(default=None, ge=0)
    reminded_member_id: int | None = None
    channel: Channel | None = None
    active: bool | None = None


class MedicinePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    instructions: str | None = None
    times: list[str] | None = Field(default=None, min_length=1)
    active: bool | None = None
    tablets_left: int | None = Field(default=None, ge=0, le=1000)


class RefillIn(BaseModel):
    tablets: int = Field(ge=1, le=1000)


MEDICINE_TIME = "medicine_time"


class ClipIn(BaseModel):
    recorded_by_id: int
    purpose: Literal["medicine_time", "good_morning"] = MEDICINE_TIME
    text: str = Field(min_length=1, max_length=200)


def _medicine_clip_id(session: Session, family_id: int) -> int | None:
    return session.scalar(
        select(Clip.id).where(Clip.family_id == family_id, Clip.purpose == MEDICINE_TIME).order_by(Clip.id.desc()).limit(1)
    )


def _today(now: datetime) -> date:
    return to_ist(now).date()


def _save_reminder(session: Session, reminder: Reminder) -> Reminder:
    try:
        validate_reminder(session, reminder)
    except (ReminderRuleError, sched.ScheduleError) as exc:
        raise HTTPException(422, str(exc)) from exc
    session.add(reminder)
    session.commit()
    return reminder


def _check_child(session: Session, family_id: int, body: MemberIn) -> None:
    if not body.parent_consent or body.parent_id is None:
        raise HTTPException(422, "a parent's consent is needed before saving a child's details")
    parent = member_in_family(session, family_id, body.parent_id)
    if parent.role not in ADULT_ROLES:
        raise HTTPException(422, "the consenting parent must be an adult in the family")
    if body.birth_date is None:
        raise HTTPException(422, "a child needs a birth date")
    if body.phone:
        raise HTTPException(422, "children are never contacted, so no phone number is kept")


@router.post("", status_code=201)
def create_family(owner: OwnerIn, session: Session = Depends(get_session)):
    family = Family()
    session.add(family)
    session.flush()
    session.add(FamilySettings(family_id=family.id))
    session.add(Member(family_id=family.id, role=Role.ME, name=owner.name, language=owner.language, phone=owner.phone))
    session.commit()
    return {"id": family.id}


@router.delete("/{family_id}", status_code=204)
def delete_family(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    users.purge_family(session, family_id)
    session.commit()


@router.get("/{family_id}/settings")
def get_settings(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    return prefs.merged(session, family_id)


@router.put("/{family_id}/settings")
def put_settings(family_id: int, body: prefs.PrefsIn, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    for elder_id in body.elders:
        if member_in_family(session, family_id, elder_id).role != Role.ELDER:
            raise HTTPException(422, "nicknames for grandkids are set on elders only")
    result = prefs.update(session, family_id, body)
    session.commit()
    return result


@router.get("/{family_id}/dashboard")
def get_dashboard(family_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    return dashboard.build(session, family_id, now)


@router.post("/{family_id}/members", status_code=201)
def add_member(family_id: int, body: MemberIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    if body.role == Role.ME:
        raise HTTPException(422, "a family has one caregiver; add others as adult")
    is_child = body.role == Role.CHILD
    is_elder = body.role == Role.ELDER
    if is_child:
        _check_child(session, family_id, body)
    member = Member(
        family_id=family_id,
        role=body.role,
        name=body.name,
        language=body.language,
        phone=None if is_child else body.phone,
        device_type=body.device_type if is_elder else None,
        birth_date=body.birth_date,
        form_of_address=body.form_of_address,
        relation=body.relation,
        address=body.address if is_elder else None,
        link_token=secrets.token_urlsafe(16) if is_elder else None,
    )
    session.add(member)
    session.flush()
    if is_child:
        session.add(ParentConsent(child_id=member.id, parent_id=body.parent_id, consented_at=now))
    session.commit()
    return member_out(member, _today(now))


@router.patch("/{family_id}/members/{member_id}")
def patch_member(family_id: int, member_id: int, body: MemberPatch, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    member = member_in_family(session, family_id, member_id)
    changes = body.model_dump(exclude_unset=True)
    _check_patch(member, changes)
    for key, value in changes.items():
        setattr(member, key, value)
    if changes.keys() & {"paused_until", "status"}:
        reopen_lifted(session, member, now)
    session.commit()
    return member_out(member, _today(now))


REQUIRED = ("name", "language")
ELDER_ONLY = ("device_type", "address")


def _check_patch(member: Member, changes: dict) -> None:
    for key in REQUIRED:
        if key in changes and changes[key] is None:
            raise HTTPException(422, f"{key} cannot be blank")
    for key in ("call_window_start", "call_window_end"):
        if changes.get(key) is not None:
            try:
                parse_hhmm(changes[key])
            except ValueError as exc:
                raise HTTPException(422, "call window times look like 09:00") from exc
    if member.role == Role.CHILD:
        if changes.get("phone"):
            raise HTTPException(422, "children are never contacted, so no phone number is kept")
        if "birth_date" in changes and changes["birth_date"] is None:
            raise HTTPException(422, "a child needs a birth date")
    if member.role != Role.ELDER and any(changes.get(key) for key in ELDER_ONLY):
        raise HTTPException(422, "device and address are kept only for parents Raag calls")


@router.delete("/{family_id}/members/{member_id}", status_code=204)
def remove_member(family_id: int, member_id: int, session: Session = Depends(get_session)):
    member = member_in_family(session, family_id, member_id)
    if member.role == Role.ME:
        raise HTTPException(422, "the caregiver cannot be removed; delete the family instead")
    session.execute(delete(Member).where(Member.id == member.id))
    session.commit()


@router.post("/{family_id}/clips", status_code=201)
def add_clip(family_id: int, body: ClipIn, session: Session = Depends(get_session)):
    member_in_family(session, family_id, body.recorded_by_id)
    clip = Clip(family_id=family_id, **body.model_dump())
    session.add(clip)
    session.flush()
    if clip.purpose == MEDICINE_TIME:
        session.execute(
            update(Reminder)
            .where(Reminder.family_id == family_id, Reminder.kind == ReminderKind.MEDICINE, Reminder.channel == Channel.CALL, Reminder.opening_clip_id.is_(None))
            .values(opening_clip_id=clip.id)
        )
    session.commit()
    return {"id": clip.id}


@router.post("/{family_id}/medicines", status_code=201)
def add_medicine(family_id: int, body: MedicineIn, session: Session = Depends(get_session)):
    member = member_in_family(session, family_id, body.member_id)
    if member.role == Role.CHILD:
        raise HTTPException(422, "a child's medicine course is reminded to a parent")
    if body.document_id is not None:
        doc = session.get(MedicalDocument, body.document_id)
        if doc is None or doc.family_id != family_id or doc.member_id != member.id:
            raise HTTPException(422, "that document is not this person's")
    medicine = Medicine(member_id=member.id, name=body.name, instructions=body.instructions, tablets_left=body.tablets_left, document_id=body.document_id)
    session.add(medicine)
    session.flush()
    clip_id = body.opening_clip_id or _medicine_clip_id(session, family_id)
    reminder = _save_reminder(session, reminder_admin.new_medicine_reminder(family_id, member, medicine, body.times, clip_id))
    return {"medicine_id": medicine.id, "reminder_id": reminder.id}


@router.post("/{family_id}/reminders", status_code=201)
def add_reminder(family_id: int, body: ReminderIn, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    reminder = _save_reminder(session, Reminder(family_id=family_id, **body.model_dump()))
    return {"id": reminder.id}


def _live_reminder(session: Session, family_id: int, reminder_id: int) -> Reminder:
    reminder = session.get(Reminder, reminder_id)
    if reminder is None or reminder.family_id != family_id or reminder.archived:
        raise HTTPException(404, "reminder not found")
    return reminder


def _live_medicine(session: Session, family_id: int, medicine_id: int) -> Medicine:
    medicine = session.get(Medicine, medicine_id)
    if medicine is None or session.get(Member, medicine.member_id).family_id != family_id:
        raise HTTPException(404, "medicine not found")
    return medicine


def _apply_changes(session: Session, reminder: Reminder, changes: dict, now: datetime) -> None:
    try:
        manage.update(session, reminder, changes, now)
    except (ReminderRuleError, sched.ScheduleError) as exc:
        session.rollback()
        raise HTTPException(422, str(exc)) from exc


@router.get("/{family_id}/reminders")
def list_reminders(family_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    reminders = session.scalars(select(Reminder).where(Reminder.family_id == family_id, Reminder.archived.is_(False))).all()
    rows = [reminder_admin.reminder_out(session, r, now) for r in reminders]
    return sorted(rows, key=lambda row: (row["category"], row["title"]))


@router.patch("/{family_id}/reminders/{reminder_id}")
def patch_reminder(family_id: int, reminder_id: int, body: ReminderPatch, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    reminder = _live_reminder(session, family_id, reminder_id)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("reminded_member_id") is not None:
        member_in_family(session, family_id, changes["reminded_member_id"])
    for key in ("title", "schedule", "reminded_member_id", "channel", "active"):
        if key in changes and changes[key] is None:
            raise HTTPException(422, f"{key} cannot be empty")
    _apply_changes(session, reminder, changes, now)
    session.commit()
    return reminder_admin.reminder_out(session, reminder, now)


@router.delete("/{family_id}/reminders/{reminder_id}", status_code=204)
def delete_reminder(family_id: int, reminder_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    reminder = _live_reminder(session, family_id, reminder_id)
    manage.archive(session, reminder, now)
    if reminder.medicine_id:
        session.get(Medicine, reminder.medicine_id).active = False
    session.commit()


@router.get("/{family_id}/medicines")
def list_medicines(family_id: int, member_id: int | None = None, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    query = select(Medicine).join(Member).where(Member.family_id == family_id).order_by(Medicine.name)
    if member_id is not None:
        query = query.where(Medicine.member_id == member_id)
    return [reminder_admin.medicine_out(session, m) for m in session.scalars(query)]


def _restart_medicine(session: Session, family_id: int, medicine: Medicine, now: datetime) -> Reminder:
    try:
        return reminder_admin.restart_medicine(session, family_id, medicine, now, _medicine_clip_id(session, family_id))
    except (ReminderRuleError, sched.ScheduleError) as exc:
        session.rollback()
        raise HTTPException(422, str(exc)) from exc


@router.patch("/{family_id}/medicines/{medicine_id}")
def patch_medicine(family_id: int, medicine_id: int, body: MedicinePatch, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    medicine = _live_medicine(session, family_id, medicine_id)
    changes = body.model_dump(exclude_unset=True)
    if "instructions" in changes:
        medicine.instructions = changes["instructions"]
    if "tablets_left" in changes:
        medicine.tablets_left = changes["tablets_left"]
        medicine.low_warned_on = None
    reminder = reminder_admin.medicine_reminder(session, medicine.id)
    reminder_changes = {}
    if changes.get("name"):
        medicine.name = changes["name"]
        reminder_changes["title"] = changes["name"]
    if changes.get("active") is True:
        reminder = _restart_medicine(session, family_id, medicine, now)
    elif changes.get("active") is False:
        medicine.active = False
        reminder_changes["active"] = False
    if changes.get("times"):
        reminder_changes["schedule"] = {**(reminder.schedule if reminder else {}), "type": "daily", "times": changes["times"]}
    if reminder and reminder_changes:
        _apply_changes(session, reminder, reminder_changes, now)
    session.commit()
    return reminder_admin.medicine_out(session, medicine)


@router.post("/{family_id}/medicines/{medicine_id}/refill")
def refill_medicine(family_id: int, medicine_id: int, body: RefillIn, session: Session = Depends(get_session)):
    medicine = _live_medicine(session, family_id, medicine_id)
    refills.refill(medicine, body.tablets)
    session.commit()
    return reminder_admin.medicine_out(session, medicine)


@router.delete("/{family_id}/medicines/{medicine_id}/purge", status_code=204)
def purge_medicine(family_id: int, medicine_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    medicine = _live_medicine(session, family_id, medicine_id)
    reminder_admin.purge_medicine(session, medicine, now)
    session.commit()


@router.delete("/{family_id}/medicines/{medicine_id}", status_code=204)
def delete_medicine(family_id: int, medicine_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    medicine = _live_medicine(session, family_id, medicine_id)
    medicine.active = False
    reminder = reminder_admin.medicine_reminder(session, medicine.id)
    if reminder:
        manage.archive(session, reminder, now)
    session.commit()


@router.post("/{family_id}/events/{event_id}/done")
def mark_done(family_id: int, event_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    event = session.get(ReminderEvent, event_id)
    if event is None or event.reminder.family_id != family_id:
        raise HTTPException(404, "reminder not found")
    if event.status in (EventStatus.DELIVERED, EventStatus.PENDING, EventStatus.LATER):
        event.status = EventStatus.DONE
        event.resolved_at = now
        session.commit()
    return {"status": event.status}


@router.post("/{family_id}/alerts/{alert_id}/handle")
def handle_alert(family_id: int, alert_id: int, member_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    alert = session.get(Alert, alert_id)
    if alert is None or alert.family_id != family_id:
        raise HTTPException(404, "alert not found")
    member_in_family(session, family_id, member_id)
    if alert.handled_at is None:
        alert.handled_at = now
        alert.handled_by_id = member_id
        session.commit()
    return {"ok": True}
