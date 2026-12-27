import secrets
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Callable

from sqlalchemy.orm import Session

from app.languages import Language
from app.models import (
    Channel,
    Clip,
    ConsentStatus,
    DeviceType,
    DoneRule,
    Family,
    FamilySettings,
    Medicine,
    Member,
    ParentConsent,
    Reminder,
    ReminderKind,
    Role,
)
from app.timeutil import to_ist


@dataclass
class DemoFamily:
    family: Family
    members: dict[str, Member]
    clips: dict[str, Clip] = field(default_factory=dict)
    today: date = date.today()


Seeder = Callable[[Session, DemoFamily, datetime], None]
SEEDERS: list[Seeder] = []


def register_seeder(seeder: Seeder) -> Seeder:
    if seeder not in SEEDERS:
        SEEDERS.append(seeder)
    return seeder


def _members(session: Session, family: Family, today: date) -> dict[str, Member]:
    priya = Member(family_id=family.id, role=Role.ME, name="Priya", relation="Daughter", language=Language.ENGLISH, phone="+910000000001")
    rahul = Member(family_id=family.id, role=Role.ADULT, name="Rahul", relation="Son-in-law", language=Language.HINDI, phone="+910000000002")
    amma = Member(
        family_id=family.id,
        role=Role.ELDER,
        name="Kamala",
        form_of_address="Amma",
        relation="Mother",
        language=Language.TAMIL,
        phone="+910000000003",
        device_type=DeviceType.BASIC_PHONE,
        consent_status=ConsentStatus.GIVEN,
        address="12 Temple Road, Mylapore, Chennai",
        link_token=secrets.token_urlsafe(16),
    )
    session.add_all([priya, rahul, amma])
    session.flush()
    arjun = Member(family_id=family.id, role=Role.CHILD, name="Arjun", relation="Grandson", language=Language.ENGLISH, birth_date=date(today.year - 9, 3, 14))
    kavya = Member(family_id=family.id, role=Role.CHILD, name="Kavya", relation="Granddaughter", language=Language.ENGLISH, birth_date=today - timedelta(days=548))
    meera = Member(family_id=family.id, role=Role.CHILD, name="Meera", relation="Granddaughter", language=Language.ENGLISH, birth_date=date(today.year - 14, 5, 20))
    session.add_all([arjun, kavya, meera])
    session.flush()
    return {"priya": priya, "rahul": rahul, "amma": amma, "arjun": arjun, "kavya": kavya, "meera": meera}


def _core(session: Session, demo: DemoFamily, now: datetime) -> None:
    m, today, fid = demo.members, demo.today, demo.family.id
    session.add_all([ParentConsent(child_id=m[c].id, parent_id=m["priya"].id, consented_at=now) for c in ("arjun", "kavya", "meera")])
    clip = Clip(family_id=fid, recorded_by_id=m["arjun"].id, purpose="medicine_time", text="Paati, medicine time! Love you!")
    bp = Medicine(member_id=m["amma"].id, name="BP tablet", instructions="after breakfast", tablets_left=2)
    sugar = Medicine(member_id=m["amma"].id, name="sugar tablet", instructions="after dinner", tablets_left=18)
    session.add_all([clip, bp, sugar])
    session.flush()
    demo.clips["medicine_time"] = clip
    amma, priya, rahul, arjun, kavya = m["amma"], m["priya"], m["rahul"], m["arjun"], m["kavya"]

    def call_reminder(**kw) -> Reminder:
        return Reminder(family_id=fid, for_member_id=amma.id, reminded_member_id=amma.id, channel=Channel.CALL, **kw)

    def parent_note(child: Member, parent: Member, **kw) -> Reminder:
        return Reminder(family_id=fid, for_member_id=child.id, reminded_member_id=parent.id, channel=Channel.NOTIFICATION, done_rule=DoneRule.TAP, **kw)

    session.add_all(
        [
            call_reminder(kind=ReminderKind.MEDICINE, title="BP tablet", schedule={"type": "daily", "times": ["09:00"]},
                          done_rule=DoneRule.ACK, medicine_id=bp.id, opening_clip_id=clip.id),
            call_reminder(kind=ReminderKind.MEDICINE, title="sugar tablet", schedule={"type": "daily", "times": ["21:00"]},
                          done_rule=DoneRule.ACK, medicine_id=sugar.id, opening_clip_id=clip.id),
            parent_note(arjun, priya, kind=ReminderKind.FEE, title="Arjun's school fee", amount_paise=1_850_000,
                        schedule={"type": "lead", "due": (today + timedelta(days=8)).isoformat(), "offsets_days": [7, 1], "time": "19:00"}),
            parent_note(kavya, priya, kind=ReminderKind.VACCINE, title="Kavya's vaccines at 10 am",
                        schedule={"type": "lead", "due": (today + timedelta(days=3)).isoformat(), "offsets_days": [3, 1, 0], "time": "08:00"}),
            parent_note(arjun, rahul, kind=ReminderKind.SCHOOL, title="Arjun: PE uniform tomorrow",
                        schedule={"type": "weekly", "days": ["mon", "thu"], "times": ["20:00"]}),
        ]
    )


def seed(session: Session, now: datetime) -> DemoFamily:
    today = to_ist(now).date()
    family = Family()
    session.add(family)
    session.flush()
    session.add(FamilySettings(family_id=family.id, standing_limit_paise=30_000))
    demo = DemoFamily(family=family, members=_members(session, family, today), today=today)
    _core(session, demo, now)
    for seeder in SEEDERS:
        seeder(session, demo, now)
    session.commit()
    return demo
