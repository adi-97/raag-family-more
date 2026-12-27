import secrets
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, member_in_family, member_out, owned_or_404, refused
from app.languages import Language
from app.models import (
    ADULT_ROLES,
    AccountRole,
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
from app.schemas import trimmed
from app.reminders import manage, schedule as sched
from app.reminders.engine import ReminderRuleError, reopen_lifted, validate_reminder
from app.services import bills as bills_service, dashboard, prefs, refills, reminder_admin, users
from app.timeutil import known_zones, parse_hhmm, to_ist

OLDEST = 120
CHILD_UNDER = 25
ELDER_FROM = 40
NOT_NULL = ("name", "language", "max_calls_per_day", "status", "consent_status", "mood_consent", "call_window_start", "call_window_end")

router = APIRouter(prefix="/v1/families", tags=["families"])


class OwnerIn(BaseModel):
    name: trimmed(120)
    language: Language
    phone: str | None = Field(None, max_length=20)


PHONE = r"^\+?[0-9][0-9 -]{6,18}$"


class MemberIn(BaseModel):
    role: Role
    name: trimmed(120)
    language: Language
    phone: str | None = Field(None, pattern=PHONE)
    device_type: DeviceType | None = None
    birth_date: date | None = None
    form_of_address: str | None = Field(None, max_length=40)
    relation: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=400)
    time_zone: str | None = Field(None, max_length=64)
    parent_id: int | None = None
    parent_consent: bool = False


class MemberPatch(BaseModel):
    name: trimmed(120) | None = None
    language: Language | None = None
    phone: str | None = Field(None, pattern=PHONE)
    device_type: DeviceType | None = None
    birth_date: date | None = None
    form_of_address: str | None = Field(None, max_length=40)
    relation: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=400)
    time_zone: str | None = Field(None, max_length=64)
    max_calls_per_day: int | None = Field(None, ge=1, le=4)
    status: MemberStatus | None = None
    paused_until: date | None = None
    consent_status: ConsentStatus | None = None
    mood_consent: bool | None = None
    call_window_start: str | None = None
    call_window_end: str | None = None


class MedicineIn(BaseModel):
    member_id: int
    name: trimmed(120)
    instructions: str | None = Field(None, max_length=200)
    times: list[str] = Field(min_length=1)
    opening_clip_id: int | None = None
    tablets_left: int | None = Field(default=None, ge=0, le=1000)
    document_id: int | None = None


class ReminderIn(BaseModel):
    for_member_id: int
    reminded_member_id: int
    kind: ReminderKind
    title: trimmed(200)
    channel: Channel
    schedule: dict
    done_rule: DoneRule = DoneRule.TAP
    amount_paise: int | None = Field(default=None, ge=0)
    opening_clip_id: int | None = None


class ReminderPatch(BaseModel):
    title: trimmed(200) | None = None
    schedule: dict | None = None
    amount_paise: int | None = Field(default=None, ge=0)
    reminded_member_id: int | None = None
    channel: Channel | None = None
    active: bool | None = None


class MedicinePatch(BaseModel):
    name: trimmed(120) | None = None
    instructions: str | None = Field(None, max_length=200)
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


def _years_before(today: date, years: int) -> date:
    try:
        return today.replace(year=today.year - years)
    except ValueError:
        return today.replace(year=today.year - years, day=28)


def _check_birth(role: Role, born: date | None, today: date) -> None:
    if born is None:
        return
    if born > today:
        raise HTTPException(422, "the birth date cannot be in the future")
    if role == Role.CHILD and born < _years_before(today, CHILD_UNDER):
        raise HTTPException(422, f"a child must be under {CHILD_UNDER} years old")
    if role == Role.ELDER and born > _years_before(today, ELDER_FROM):
        raise HTTPException(422, f"a parent must be at least {ELDER_FROM} years old")
    if born < _years_before(today, OLDEST):
        raise HTTPException(422, f"the birth date cannot be more than {OLDEST} years ago")


def _check_window(start: str, end: str) -> None:
    try:
        reversed_window = parse_hhmm(start) >= parse_hhmm(end)
    except ValueError as exc:
        raise HTTPException(422, "call window times look like 09:00") from exc
    if reversed_window:
        raise HTTPException(422, "the call window must end after it starts")


def _check_clip(session: Session, family_id: int, clip_id: int | None) -> None:
    if clip_id is None:
        return
    clip = session.get(Clip, clip_id)
    if clip is None or clip.family_id != family_id:
        raise HTTPException(422, "that recording is not in this family")


def _same_name(a: str, b: str) -> bool:
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def _clock_set(times: list[str]) -> set:
    found = set()
    for text in times:
        try:
            found.add(parse_hhmm(text))
        except ValueError:
            found.add(text)
    return found


def _check_duplicate_medicine(session: Session, member_id: int, name: str, times: list[str], skip_id: int | None = None) -> None:
    wanted = _clock_set(times)
    for other in session.scalars(select(Medicine).where(Medicine.member_id == member_id, Medicine.active.is_(True))):
        if other.id == skip_id or not _same_name(other.name, name):
            continue
        reminder = reminder_admin.medicine_reminder(session, other.id)
        if reminder and wanted & _clock_set(reminder.schedule.get("times", [])):
            raise HTTPException(409, "That medicine is already set at this time.")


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
def create_family(owner: OwnerIn, request: Request, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    raw = (request.headers.get("authorization") or "").split(" ", 1)[-1].strip()
    resolved = users.resolve_session(session, raw, now) if raw else None
    if resolved is None and not request.app.state.demo:
        raise HTTPException(401, "sign in to create a family")
    family = Family()
    session.add(family)
    session.flush()
    session.add(FamilySettings(family_id=family.id))
    session.add(Member(family_id=family.id, role=Role.ME, name=owner.name, language=owner.language, phone=owner.phone))
    session.flush()
    if resolved:
        users.claim(session, family.id, resolved[0], now)
    session.commit()
    return {"id": family.id}


@router.delete("/{family_id}", status_code=204)
def delete_family(family_id: int, request: Request, confirm: str = "", session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    if users.is_claimed(session, family_id):
        raw = (request.headers.get("authorization") or "").split(" ", 1)[-1].strip()
        resolved = users.resolve_session(session, raw, now)
        mine = users.membership_for(session, family_id, resolved[0].id) if resolved else None
        if mine is None or mine.role != AccountRole.OWNER:
            raise HTTPException(403, "only the family owner can delete the family")
    if confirm.strip().lower() != users.family_label(session, family_id).lower():
        raise HTTPException(422, "Type the family name to confirm.")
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
    _check_birth(body.role, body.birth_date, _today(now))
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
        time_zone=_zone(body.time_zone),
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
    _check_patch(member, changes, _today(now))
    for key, value in changes.items():
        setattr(member, key, value)
    if changes.keys() & {"paused_until", "status"}:
        reopen_lifted(session, member, now)
    session.commit()
    return member_out(member, _today(now))


ELDER_ONLY = ("device_type", "address")


HOME_ZONES = ("Asia/Kolkata", "Asia/Calcutta")


def _zone(name: str | None) -> str | None:
    name = (name or "").strip()
    if not name or name in HOME_ZONES:
        return None
    if name not in known_zones():
        raise HTTPException(422, "Pick a time zone from the list, such as Asia/Dubai.")
    return name


def _check_patch(member: Member, changes: dict, today: date) -> None:
    if "time_zone" in changes:
        changes["time_zone"] = _zone(changes["time_zone"])
    for key in NOT_NULL:
        if key in changes and changes[key] is None:
            raise HTTPException(422, f"{key} cannot be blank")
    granting = (changes.get("consent_status") == ConsentStatus.GIVEN and member.consent_status != ConsentStatus.GIVEN) or (changes.get("mood_consent") is True and not member.mood_consent)
    if granting:
        raise HTTPException(403, "Only her consent call can record that she agreed. The family can withdraw it here.")
    if changes.keys() & {"call_window_start", "call_window_end"}:
        _check_window(changes.get("call_window_start", member.call_window_start), changes.get("call_window_end", member.call_window_end))
    if changes.get("birth_date") is not None:
        _check_birth(member.role, changes["birth_date"], today)
    if member.role == Role.CHILD:
        if changes.get("phone"):
            raise HTTPException(422, "children are never contacted, so no phone number is kept")
        if "birth_date" in changes and changes["birth_date"] is None:
            raise HTTPException(422, "a child needs a birth date")
    if member.role != Role.ELDER and any(changes.get(key) for key in ELDER_ONLY):
        raise HTTPException(422, "device and address are kept only for parents Raag calls")


@router.delete("/{family_id}/members/{member_id}", status_code=204)
def remove_member(family_id: int, member_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    member = member_in_family(session, family_id, member_id)
    if member.role == Role.ME:
        raise HTTPException(422, "the caregiver cannot be removed; delete the family instead")
    bills_service.reassign_payer(session, family_id, member.id, now)
    session.execute(delete(Member).where(Member.id == member.id))
    session.commit()


@router.post("/{family_id}/clips", status_code=201)
def add_clip(family_id: int, body: ClipIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    member_in_family(session, family_id, body.recorded_by_id)
    clip = Clip(family_id=family_id, created_at=now, **body.model_dump())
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
    _check_clip(session, family_id, body.opening_clip_id)
    _check_duplicate_medicine(session, member.id, body.name, body.times)
    medicine = Medicine(member_id=member.id, name=body.name, instructions=body.instructions, tablets_left=body.tablets_left, document_id=body.document_id)
    session.add(medicine)
    session.flush()
    clip_id = body.opening_clip_id or _medicine_clip_id(session, family_id)
    reminder = _save_reminder(session, reminder_admin.new_medicine_reminder(family_id, member, medicine, body.times, clip_id))
    return {"medicine_id": medicine.id, "reminder_id": reminder.id}


@router.post("/{family_id}/reminders", status_code=201)
def add_reminder(family_id: int, body: ReminderIn, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    _check_clip(session, family_id, body.opening_clip_id)
    reminder = _save_reminder(session, Reminder(family_id=family_id, **body.model_dump()))
    return {"id": reminder.id}


def _live_reminder(session: Session, family_id: int, reminder_id: int) -> Reminder:
    return owned_or_404(session, Reminder, reminder_id, family_id, "reminder not found", usable=lambda r: not r.archived)


def _live_medicine(session: Session, family_id: int, medicine_id: int) -> Medicine:
    return owned_or_404(
        session, Medicine, medicine_id, family_id, "medicine not found",
        family_of=lambda m: session.get(Member, m.member_id).family_id,
    )


def _apply_changes(session: Session, reminder: Reminder, changes: dict, now: datetime) -> None:
    with refused(session, ReminderRuleError, sched.ScheduleError, status=422):
        manage.update(session, reminder, changes, now)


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
    with refused(session, ReminderRuleError, sched.ScheduleError, status=422):
        return reminder_admin.restart_medicine(session, family_id, medicine, now, _medicine_clip_id(session, family_id))


def _check_medicine_patch(session: Session, medicine: Medicine, changes: dict) -> None:
    if not changes.keys() & {"name", "times", "active"} or changes.get("active") is False:
        return
    if not (medicine.active or changes.get("active")):
        return
    reminder = reminder_admin.any_medicine_reminder(session, medicine.id)
    times = changes.get("times") or (reminder.schedule.get("times", []) if reminder else [])
    _check_duplicate_medicine(session, medicine.member_id, changes.get("name") or medicine.name, times, medicine.id)


@router.patch("/{family_id}/medicines/{medicine_id}")
def patch_medicine(family_id: int, medicine_id: int, body: MedicinePatch, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    medicine = _live_medicine(session, family_id, medicine_id)
    changes = body.model_dump(exclude_unset=True)
    _check_medicine_patch(session, medicine, changes)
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
    event = owned_or_404(session, ReminderEvent, event_id, family_id, "reminder not found", family_of=lambda e: e.reminder.family_id)
    if event.status in (EventStatus.DELIVERED, EventStatus.PENDING, EventStatus.LATER):
        event.status = EventStatus.DONE
        event.resolved_at = now
        session.commit()
    return {"status": event.status}


@router.post("/{family_id}/alerts/{alert_id}/handle")
def handle_alert(family_id: int, alert_id: int, member_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    alert = owned_or_404(session, Alert, alert_id, family_id, "alert not found")
    if member_in_family(session, family_id, member_id).role not in ADULT_ROLES:
        raise HTTPException(403, "only a family adult can handle an alert")
    if alert.handled_at is None:
        alert.handled_at = now
        alert.handled_by_id = member_id
        session.commit()
    return {"ok": True}
