from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.service import caregiver
from app.models import ADULT_ROLES, Channel, DoneRule, EventStatus, Member, Pet, Plant, Reminder, ReminderEvent, ReminderKind, Role
from app.policy import window_for
from app.reminders import manage, schedule as sched
from app.reminders.engine import ReminderRuleError, validate_reminder
from app.services.dashboard import register_section
from app.services.demo import DemoFamily, register_seeder
from app.timeutil import ist_at, ist_date, ist_iso, parse_hhmm

VACCINE_TIME = "10:00"
VACCINE_LEAD_DAYS = (3, 0)
DONE_STATES = (EventStatus.DONE,)
PET_ICONS = {"dog": "🐕", "cat": "🐈", "bird": "🦜", "fish": "🐠", "cow": "🐄", "other": "🐾"}


def _carer(session: Session, family_id: int, carer_id: int) -> Member:
    carer = session.get(Member, carer_id)
    if carer is None or carer.family_id != family_id:
        raise ReminderRuleError("members must belong to the family")
    if carer.role not in (Role.ELDER, *ADULT_ROLES):
        raise ReminderRuleError("a pet or plant is looked after by a grandparent or an adult")
    return carer


def _check_times(carer: Member, times: list[str]) -> None:
    for at in times:
        sched.validate({"type": "daily", "times": [at]})
    if carer.role != Role.ELDER:
        return
    window = window_for(carer)
    late = [at for at in times if not window.start <= parse_hhmm(at) < window.end]
    if late:
        raise ReminderRuleError(f"Raag calls her only between {window.start:%H:%M} and {window.end:%H:%M}; change {', '.join(late)}")


def _delivery(carer: Member) -> dict:
    if carer.role == Role.ELDER:
        return {"channel": Channel.CALL if carer.phone else Channel.LINK, "done_rule": DoneRule.ACK}
    return {"channel": Channel.NOTIFICATION, "done_rule": DoneRule.TAP}


def _sync(session: Session, owner, attr: str, kind: str, fields: dict | None, now: datetime) -> None:
    reminder = session.get(Reminder, getattr(owner, attr)) if getattr(owner, attr) else None
    if fields is None:
        if reminder is not None:
            manage.archive(session, reminder, now)
            setattr(owner, attr, None)
        return
    if reminder is None or reminder.archived:
        reminder = Reminder(family_id=owner.family_id, kind=kind, **fields)
        validate_reminder(session, reminder)
        session.add(reminder)
        session.flush()
        setattr(owner, attr, reminder.id)
        manage.reschedule(session, reminder, now)
        return
    manage.update(session, reminder, fields, now)


def _daily(carer: Member, title: str, times: list[str], **extra) -> dict | None:
    if not times:
        return None
    return {"title": title, "for_member_id": carer.id, "reminded_member_id": carer.id, "schedule": {"type": "daily", "times": sorted(times), **extra}, **_delivery(carer)}


def sync_pet(session: Session, pet: Pet, now: datetime) -> None:
    carer = _carer(session, pet.family_id, pet.carer_id)
    _check_times(carer, [*pet.feed_times, *pet.walk_times])
    _sync(session, pet, "feed_reminder_id", ReminderKind.PET, _daily(carer, f"Have you fed {pet.name}?", pet.feed_times), now)
    _sync(session, pet, "walk_reminder_id", ReminderKind.PET, _daily(carer, f"Has {pet.name} been out for a walk?", pet.walk_times), now)
    vaccine = None
    if pet.vaccine_due is not None and pet.vaccine_due >= ist_date(now):
        adult = carer if carer.role in ADULT_ROLES else caregiver(session, pet.family_id)
        if adult is not None:
            vaccine = {
                "title": f"{pet.name}'s vaccination is due",
                "for_member_id": carer.id,
                "reminded_member_id": adult.id,
                "channel": Channel.NOTIFICATION,
                "done_rule": DoneRule.TAP,
                "schedule": {"type": "lead", "due": pet.vaccine_due.isoformat(), "offsets_days": list(VACCINE_LEAD_DAYS), "time": VACCINE_TIME},
            }
    _sync(session, pet, "vaccine_reminder_id", ReminderKind.PET, vaccine, now)
    session.flush()


def sync_plant(session: Session, plant: Plant, now: datetime) -> None:
    carer = _carer(session, plant.family_id, plant.carer_id)
    _check_times(carer, [plant.water_time])
    extra = {"every_days": plant.water_every_days, "starts_on": plant.starts_on.isoformat()} if plant.water_every_days > 1 else {}
    _sync(session, plant, "water_reminder_id", ReminderKind.PLANT, _daily(carer, f"Have you watered the {plant.name}?", [plant.water_time], **extra), now)
    session.flush()


def remove(session: Session, row: Pet | Plant, now: datetime) -> None:
    attrs = ("feed_reminder_id", "walk_reminder_id", "vaccine_reminder_id") if isinstance(row, Pet) else ("water_reminder_id",)
    for attr in attrs:
        _sync(session, row, attr, "", None, now)
    session.delete(row)
    session.flush()


def pet_out(pet: Pet, today: date) -> dict:
    return {
        "id": pet.id,
        "name": pet.name,
        "species": pet.species,
        "icon": PET_ICONS.get(pet.species, "🐾"),
        "carer_id": pet.carer_id,
        "feed_times": pet.feed_times,
        "walk_times": pet.walk_times,
        "vet_name": pet.vet_name,
        "vet_phone": pet.vet_phone,
        "vaccine_due": pet.vaccine_due,
        "vaccine_days_left": (pet.vaccine_due - today).days if pet.vaccine_due else None,
        "notes": pet.notes,
    }


def _next_water(plant: Plant, today: date) -> date:
    if today < plant.starts_on:
        return plant.starts_on
    gap = (today - plant.starts_on).days % plant.water_every_days
    return today if gap == 0 else today + timedelta(days=plant.water_every_days - gap)


def plant_out(plant: Plant, today: date) -> dict:
    return {
        "id": plant.id,
        "name": plant.name,
        "place": plant.place,
        "carer_id": plant.carer_id,
        "water_every_days": plant.water_every_days,
        "water_time": plant.water_time,
        "starts_on": plant.starts_on,
        "next_water": _next_water(plant, today),
        "notes": plant.notes,
    }


def _tasks_for(rows: list[tuple[int | None, str, str, str, str]], session: Session, today: date) -> list[dict]:
    start = ist_at(today, time(0, 0))
    end = start + timedelta(days=1)
    out = []
    for reminder_id, what, name, icon, kind in rows:
        reminder = session.get(Reminder, reminder_id) if reminder_id else None
        if reminder is None or not reminder.active:
            continue
        done = {e.scheduled_for: e for e in session.scalars(select(ReminderEvent).where(ReminderEvent.reminder_id == reminder.id, ReminderEvent.scheduled_for >= start, ReminderEvent.scheduled_for < end))}
        for at in sched.occurrences(reminder.schedule, start, end):
            event = done.get(at)
            out.append({"reminder_id": reminder.id, "what": what, "name": name, "icon": icon, "species": kind, "at": ist_iso(at), "done": event is not None and event.status in DONE_STATES})
    return sorted(out, key=lambda t: t["at"])


def today_tasks(session: Session, family_id: int, today: date, carer_id: int | None = None) -> list[dict]:
    pets = session.scalars(select(Pet).where(Pet.family_id == family_id)).all()
    plants = session.scalars(select(Plant).where(Plant.family_id == family_id)).all()
    rows = []
    for p in pets:
        if carer_id in (None, p.carer_id):
            icon = PET_ICONS.get(p.species, "🐾")
            rows += [(p.feed_reminder_id, "feed", p.name, icon, p.species), (p.walk_reminder_id, "walk", p.name, icon, p.species)]
    for p in plants:
        if carer_id in (None, p.carer_id):
            rows.append((p.water_reminder_id, "water", p.name, "🪴", "plant"))
    return _tasks_for(rows, session, today)


def mark_done(session: Session, family_id: int, reminder_id: int, at: datetime, now: datetime, carer_id: int | None = None) -> ReminderEvent:
    reminder = session.get(Reminder, reminder_id)
    if reminder is None or reminder.family_id != family_id or reminder.kind not in (ReminderKind.PET, ReminderKind.PLANT):
        raise LookupError("task not found")
    if carer_id is not None and reminder.reminded_member_id != carer_id:
        raise LookupError("task not found")
    day = ist_date(at)
    start = ist_at(day, time(0, 0))
    if at not in sched.occurrences(reminder.schedule, start, start + timedelta(days=1)):
        raise LookupError("task not found")
    event = session.scalar(select(ReminderEvent).where(ReminderEvent.reminder_id == reminder.id, ReminderEvent.scheduled_for == at))
    if event is None:
        event = ReminderEvent(reminder_id=reminder.id, scheduled_for=at, deliver_at=at, trace_id="care-tap")
        session.add(event)
    event.status = EventStatus.DONE
    event.resolved_at = now
    session.flush()
    return event


def summary(session: Session, family_id: int, now: datetime) -> dict:
    today = ist_date(now)
    pets = session.scalars(select(Pet).where(Pet.family_id == family_id).order_by(Pet.id)).all()
    plants = session.scalars(select(Plant).where(Plant.family_id == family_id).order_by(Plant.id)).all()
    return {
        "pets": [pet_out(p, today) for p in pets],
        "plants": [plant_out(p, today) for p in plants],
        "today": today_tasks(session, family_id, today),
    }


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    amma, rahul = demo.members["amma"], demo.members["rahul"]
    tommy = Pet(family_id=demo.family.id, carer_id=amma.id, name="Tommy", species="dog", feed_times=["09:30", "19:00"], walk_times=[], vet_name="Dr. Kumar, Pet Clinic", vaccine_due=demo.today + timedelta(days=10), notes="Rice and curd, no onion")
    session.add(tommy)
    session.flush()
    sync_pet(session, tommy, now)
    rows = [("Tulsi", "Courtyard", 1, "10:00", amma), ("Money plant", "Balcony", 3, "11:00", amma), ("Rose", "Terrace", 2, "18:30", rahul)]
    for name, place, every, at, carer in rows:
        plant = Plant(family_id=demo.family.id, carer_id=carer.id, name=name, place=place, water_every_days=every, water_time=at, starts_on=demo.today)
        session.add(plant)
        session.flush()
        sync_plant(session, plant, now)


def register() -> None:
    register_seeder(seed_demo)
    register_section("pets", summary)
