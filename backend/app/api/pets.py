from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, owned_or_404, refused
from app.api.link import elder_for_token
from app.models import Member, Pet, Plant, Species
from app.reminders import schedule as sched
from app.reminders.engine import ReminderRuleError
from app.schemas import trimmed
from app.services import pets as svc
from app.timeutil import ist_date

router = APIRouter(tags=["pets"])
HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"
Clock = Annotated[str, Field(pattern=HHMM)]


class PetIn(BaseModel):
    carer_id: int
    name: trimmed(60)
    species: Species = Species.DOG
    feed_times: list[Clock] = Field(default_factory=list, max_length=4)
    walk_times: list[Clock] = Field(default_factory=list, max_length=4)
    vet_name: str | None = Field(default=None, max_length=120)
    vet_phone: str | None = Field(default=None, max_length=32, pattern=r"^\+?[\d \-]{6,20}$")
    vaccine_due: date | None = None
    notes: str | None = Field(default=None, max_length=300)


class PlantIn(BaseModel):
    carer_id: int
    name: trimmed(60)
    place: str | None = Field(default=None, max_length=60)
    water_every_days: int = Field(default=1, ge=1, le=60)
    water_time: str = Field(default="10:00", pattern=HHMM)
    starts_on: date | None = None
    notes: str | None = Field(default=None, max_length=300)


class DoneIn(BaseModel):
    reminder_id: int
    at: datetime


def _apply(session: Session, action) -> None:
    with refused(session, ReminderRuleError, sched.ScheduleError, status=422):
        action()
    session.commit()


def _check_carer(session: Session, family_id: int, carer_id: int) -> None:
    member = session.get(Member, carer_id)
    if member is None or member.family_id != family_id:
        raise HTTPException(422, "the carer is not in this family")


def _row(session: Session, model, family_id: int, row_id: int):
    return owned_or_404(session, model, row_id, family_id, f"{model.__tablename__[:-1]} not found")


def _set_pet(pet: Pet, body: PetIn) -> None:
    for key, value in body.model_dump().items():
        setattr(pet, key, value)
    pet.species = body.species.value
    pet.feed_times, pet.walk_times = sorted(set(body.feed_times)), sorted(set(body.walk_times))
    pet.name = " ".join(body.name.split())


def _set_plant(plant: Plant, body: PlantIn, today: date) -> None:
    for key, value in body.model_dump().items():
        setattr(plant, key, value)
    plant.name = " ".join(body.name.split())
    plant.starts_on = body.starts_on or plant.starts_on or today


@router.get("/v1/families/{family_id}/pets")
def list_care(family_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    return svc.summary(session, family_id, now)


@router.post("/v1/families/{family_id}/pets", status_code=201)
def add_pet(family_id: int, body: PetIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    _check_carer(session, family_id, body.carer_id)
    pet = Pet(family_id=family_id)
    _set_pet(pet, body)
    session.add(pet)

    def act():
        session.flush()
        svc.sync_pet(session, pet, now)

    _apply(session, act)
    return svc.pet_out(pet, ist_date(now))


@router.put("/v1/families/{family_id}/pets/{pet_id}")
def edit_pet(family_id: int, pet_id: int, body: PetIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    pet = _row(session, Pet, family_id, pet_id)
    _check_carer(session, family_id, body.carer_id)
    _set_pet(pet, body)
    _apply(session, lambda: svc.sync_pet(session, pet, now))
    return svc.pet_out(pet, ist_date(now))


@router.delete("/v1/families/{family_id}/pets/{pet_id}", status_code=204)
def delete_pet(family_id: int, pet_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    pet = _row(session, Pet, family_id, pet_id)
    _apply(session, lambda: svc.remove(session, pet, now))
    return Response(status_code=204)


@router.post("/v1/families/{family_id}/plants", status_code=201)
def add_plant(family_id: int, body: PlantIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    _check_carer(session, family_id, body.carer_id)
    plant = Plant(family_id=family_id)
    _set_plant(plant, body, ist_date(now))
    session.add(plant)

    def act():
        session.flush()
        svc.sync_plant(session, plant, now)

    _apply(session, act)
    return svc.plant_out(plant, ist_date(now))


@router.put("/v1/families/{family_id}/plants/{plant_id}")
def edit_plant(family_id: int, plant_id: int, body: PlantIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    plant = _row(session, Plant, family_id, plant_id)
    _check_carer(session, family_id, body.carer_id)
    _set_plant(plant, body, ist_date(now))
    _apply(session, lambda: svc.sync_plant(session, plant, now))
    return svc.plant_out(plant, ist_date(now))


@router.delete("/v1/families/{family_id}/plants/{plant_id}", status_code=204)
def delete_plant(family_id: int, plant_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    plant = _row(session, Plant, family_id, plant_id)
    _apply(session, lambda: svc.remove(session, plant, now))
    return Response(status_code=204)


def _done(session: Session, family_id: int, body: DoneIn, now: datetime, carer_id: int | None = None) -> dict:
    try:
        event = svc.mark_done(session, family_id, body.reminder_id, body.at, now, carer_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    session.commit()
    return {"reminder_id": body.reminder_id, "done": event.status == "done"}


@router.post("/v1/families/{family_id}/pets/done")
def family_done(family_id: int, body: DoneIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    return _done(session, family_id, body, now)


@router.get("/v1/link/{token}/pets")
def her_care(token: str, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    return svc.today_tasks(session, elder.family_id, ist_date(now), elder.id)


@router.post("/v1/link/{token}/pets/done")
def her_done(token: str, body: DoneIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    return _done(session, elder.family_id, body, now, elder.id)
