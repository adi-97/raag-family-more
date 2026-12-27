from datetime import datetime

import pytest

from app.alerts import BILLS_AREA, CARE_AREA, ORDERS_AREA, create_alert
from app.models import AlertLevel, Member, Role
from app.services import rota
from app.services.needs import create_need
from app.timeutil import IST

NOW = datetime(2026, 12, 26, 10, 0, tzinfo=IST)


def test_rota_assigns_new_alerts_and_needs(session, family):
    fam, amma = family["family"], family["amma"]
    rahul = Member(family_id=fam.id, role=Role.ADULT, name="Rahul", language="hi-IN")
    session.add(rahul)
    session.flush()
    rota.assign(session, fam.id, CARE_AREA, rahul.id)
    rota.assign(session, fam.id, ORDERS_AREA, rahul.id)
    alert = create_alert(session, fam.id, amma.id, AlertLevel.ACTION, "concern", "knee hurts", "rota-1")
    need = create_need(session, amma, "gas cylinder", NOW)
    assert alert.assigned_to_id == rahul.id
    assert need.assigned_to_id == rahul.id
    assert rota.listed(session, fam.id)[CARE_AREA] == rahul.id


def test_without_a_rota_nothing_is_assigned(session, family):
    alert = create_alert(session, family["family"].id, family["amma"].id, AlertLevel.ACTION, "concern", "x", "rota-2")
    assert alert.assigned_to_id is None


def test_only_adults_take_a_known_area(session, family):
    fam = family["family"]
    with pytest.raises(rota.RotaError):
        rota.assign(session, fam.id, BILLS_AREA, family["amma"].id)
    with pytest.raises(rota.RotaError):
        rota.assign(session, fam.id, "laundry", family["priya"].id)
    rota.assign(session, fam.id, BILLS_AREA, family["priya"].id)
    rota.assign(session, fam.id, BILLS_AREA, None)
    assert rota.listed(session, fam.id)[BILLS_AREA] is None


def test_rota_api_and_bill_payer_default(client, demo):
    fam, members = demo
    rahul, amma = members["Rahul"]["id"], next(m["id"] for m in members.values() if m["role"] == "elder")
    assert client.get(f"/v1/families/{fam}/rota").json()["bills"] == rahul
    bill = client.post(
        f"/v1/families/{fam}/bills",
        json={"home_member_id": amma, "name": "Water", "category": "water", "frequency": "monthly", "next_due": "2027-01-10"},
    )
    assert bill.status_code == 201, bill.text
    assert bill.json()["payer_id"] == rahul
    assert client.put(f"/v1/families/{fam}/rota", json={"area": "bills", "member_id": amma}).status_code == 422
    assert client.get(f"/v1/families/{fam}/dashboard").json()["rota"]["care"] == members["Priya"]["id"]
