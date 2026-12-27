import os
import tempfile
from datetime import date, datetime

os.environ.setdefault("DEMO_MODE", "1")
os.environ.setdefault("SARVAM_LOG", os.path.join(tempfile.gettempdir(), "raag-test-sarvam.log"))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

from app import features
from app.db import Base, make_session_factory
from app.main import create_app
from app.models import (
    Channel,
    Clip,
    ConsentStatus,
    DoneRule,
    Family,
    Medicine,
    Member,
    Reminder,
    ReminderKind,
    Role,
)
from app.timeutil import IST

os.environ["SARVAM_AGENT"] = "0"
os.environ["NEWS_FEED"] = "0"
os.environ["WEATHER_FEED"] = "0"


def ist(y, m, d, hh=0, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=IST)


@pytest.fixture
def session():
    features.load()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    from app import models

    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    with factory() as s:
        yield s


@pytest.fixture
def family(session):
    fam = Family()
    session.add(fam)
    session.flush()
    priya = Member(family_id=fam.id, role=Role.ME, name="Priya", language="en-IN", phone="+919800000001")
    amma = Member(
        family_id=fam.id,
        role=Role.ELDER,
        name="Amma",
        language="ml-IN",
        phone="+919800000002",
        device_type="basic_phone",
        consent_status=ConsentStatus.GIVEN,
        form_of_address="Amma",
    )
    arjun = Member(family_id=fam.id, role=Role.CHILD, name="Arjun", language="en-IN", birth_date=date(2017, 6, 1))
    session.add_all([priya, amma, arjun])
    session.flush()
    clip = Clip(family_id=fam.id, recorded_by_id=arjun.id, purpose="medicine_time", text="Ammamma, medicine time! Love you!")
    bp = Medicine(member_id=amma.id, name="BP tablet", instructions="after breakfast")
    session.add_all([clip, bp])
    session.flush()
    session.commit()
    return {"family": fam, "priya": priya, "amma": amma, "arjun": arjun, "clip": clip, "bp": bp}


def add_reminder(session, fam, **kw):
    defaults = dict(
        family_id=fam["family"].id,
        for_member_id=fam["amma"].id,
        reminded_member_id=fam["amma"].id,
        kind=ReminderKind.MEDICINE,
        title="BP tablet",
        channel=Channel.CALL,
        schedule={"type": "daily", "times": ["09:00"]},
        done_rule=DoneRule.ACK,
    )
    defaults.update(kw)
    reminder = Reminder(**defaults)
    session.add(reminder)
    session.commit()
    return reminder


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)) as c:
        yield c


@pytest.fixture
def demo(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    members = {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}
    return fam, members


def family_name(client, fam, headers=None):
    members = client.get(f"/v1/families/{fam}/dashboard", headers=headers).json()["members"]
    return ", ".join(m["form_of_address"] or m["name"] for m in sorted(members, key=lambda m: m["id"]) if m["role"] != "child")


def wipe(client, fam, headers=None):
    return client.delete(f"/v1/families/{fam}", params={"confirm": family_name(client, fam, headers)}, headers=headers)
