from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.languages import Language
from app.models import Medicine, Member, Role
from app.notifications import notify
from app.scheduler import register_periodic
from app.services import reminder_admin
from app.services.translation import translate
from app.timeutil import IST

MAX_TABLETS = 1000
WARNING = "{elder}'s {medicine} runs out in about {days} days ({tablets} tablets left). Time to buy more."


def refill(medicine: Medicine, tablets: int) -> None:
    medicine.tablets_left = min((medicine.tablets_left or 0) + tablets, MAX_TABLETS)
    medicine.low_warned_on = None


def warn_low(session: Session, now: datetime) -> None:
    today = now.astimezone(IST).date()
    rows = session.execute(
        select(Medicine, Member)
        .join(Member, Member.id == Medicine.member_id)
        .where(Medicine.active.is_(True), Medicine.tablets_left.is_not(None))
    ).all()
    for medicine, elder in rows:
        stock = reminder_admin.medicine_out(session, medicine)
        if not stock["running_low"] or medicine.low_warned_on == today:
            continue
        days = stock["days_left"]
        owner = session.scalar(select(Member).where(Member.family_id == elder.family_id, Member.role == Role.ME))
        if owner is None:
            continue
        text = WARNING.format(elder=elder.form_of_address or elder.name, medicine=medicine.name, days=days, tablets=medicine.tablets_left)
        said = translate(text, Language.ENGLISH.value, owner.language).text or text
        notify(session, elder.family_id, owner.id, said, now)
        medicine.low_warned_on = today


def register() -> None:
    register_periodic(warn_low)
