from datetime import date

import pytest
from sqlalchemy import inspect, select

from app.db import make_engine
from app.migrate import upgrade
from app.models import Bill, Expense, Member, Notification, Reminder, Role
from app.services.bills import advance


@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    return client.post("/v1/demo/seed").json()["id"]


def members(client, fam):
    rows = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    return {m["name"]: m["id"] for m in rows}


def bill_named(client, fam, name):
    return next(b for b in client.get(f"/v1/families/{fam}/bills").json()["bills"] if b["name"] == name)


def new_body(client, fam, **over):
    m = members(client, fam)
    body = {
        "home_member_id": m["Kamala"],
        "payer_id": m["Priya"],
        "name": "Mobile",
        "category": "phone",
        "amount_paise": 59_900,
        "frequency": "monthly",
        "next_due": "2026-12-30",
    }
    return {**body, **over}


def test_removing_a_payer_moves_their_bills_to_the_caregiver(client, fam):
    m = members(client, fam)
    internet = bill_named(client, fam, "Internet")
    assert internet["payer_id"] == m["Rahul"]
    assert client.delete(f"/v1/families/{fam}/members/{m['Rahul']}").status_code == 204
    moved = bill_named(client, fam, "Internet")
    with client.app.state.factory() as session:
        caregiver = session.scalar(select(Member.id).where(Member.family_id == fam, Member.role == Role.ME))
        assert moved["payer_id"] == caregiver
        reminder = session.get(Reminder, moved["reminder_id"])
        assert reminder.reminded_member_id == caregiver
        notes = [n.text for n in session.scalars(select(Notification).where(Notification.family_id == fam, Notification.member_id == caregiver))]
    assert any("Internet" in text for text in notes)


def test_payer_foreign_key_is_set_null_not_cascade(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'm.db'}")
    upgrade(engine)
    keys = {fk["constrained_columns"][0]: fk["options"].get("ondelete") for fk in inspect(engine).get_foreign_keys("bills")}
    assert keys["payer_id"] == "SET NULL" and keys["paid_expense_id"] == "SET NULL"
    assert Bill.__table__.c.payer_id.nullable


def test_mark_paid_twice_is_refused_and_undo_restores(client, fam):
    m = members(client, fam)
    b = bill_named(client, fam, "Internet")
    url = f"/v1/families/{fam}/bills/{b['id']}"
    first = client.post(f"{url}/paid", json={"member_id": m["Rahul"]}).json()
    assert first["next_due"] == "2027-01-26" and first["paid_for_cycle"] and first["can_undo"]
    again = client.post(f"{url}/paid", json={"member_id": m["Priya"]})
    assert again.status_code == 409 and "already marked as paid" in again.json()["detail"]
    with client.app.state.factory() as session:
        assert len(session.scalars(select(Expense).where(Expense.family_id == fam, Expense.note == "Internet bill")).all()) == 1
    undone = client.post(f"{url}/undo-paid")
    assert undone.status_code == 200
    out = undone.json()
    assert out["next_due"] == b["next_due"] and out["last_paid_on"] is None and not out["can_undo"]
    with client.app.state.factory() as session:
        assert session.get(Expense, first["expense_id"]) is None
    assert client.post(f"{url}/undo-paid").status_code == 409
    assert client.post(f"{url}/paid", json={"member_id": m["Rahul"]}).status_code == 200


def test_editing_the_due_date_clears_the_paid_state(client, fam):
    m = members(client, fam)
    b = bill_named(client, fam, "Internet")
    url = f"/v1/families/{fam}/bills/{b['id']}"
    client.post(f"{url}/paid", json={"member_id": m["Rahul"]})
    kept = client.patch(url, json={"name": "Internet"}).json()
    assert kept["can_undo"]
    moved = client.patch(url, json={"next_due": "2027-02-10"}).json()
    assert not moved["can_undo"] and not moved["paid_for_cycle"]


def test_month_end_due_day_survives_short_months(client, fam):
    m = members(client, fam)
    assert advance(date(2027, 2, 28), "monthly", 31) == date(2027, 3, 31)
    assert advance(date(2026, 12, 31), "monthly") == date(2027, 1, 31)
    b = client.post(f"/v1/families/{fam}/bills", json=new_body(client, fam, next_due="2026-12-31")).json()
    out = client.post(f"/v1/families/{fam}/bills/{b['id']}/paid", json={"member_id": m["Priya"], "paid_on": "2027-03-01"}).json()
    assert out["next_due"] == "2027-03-31"
    short = client.post(f"/v1/families/{fam}/bills", json=new_body(client, fam, name="Rent", next_due="2027-01-31")).json()
    out = client.post(f"/v1/families/{fam}/bills/{short['id']}/paid", json={"member_id": m["Priya"], "paid_on": "2027-01-31"}).json()
    assert out["next_due"] == "2027-02-28"


def test_question_about_a_named_bill_answers_about_that_bill(client, fam):
    url = f"/v1/families/{fam}/bills/ask"
    tax = client.post(url, json={"question": "when is property tax due"}).json()["answer"]
    assert "Property tax" in tax and "60" in tax
    net = client.post(url, json={"question": "when is internet due"}).json()["answer"]
    assert "Internet" in net and "Electricity" not in net


def test_spending_question_uses_payments(client, fam):
    m = members(client, fam)
    url = f"/v1/families/{fam}/bills/ask"
    none = client.post(url, json={"question": "how much did I spend on electricity"}).json()["answer"]
    assert "No payment for Electricity" in none
    b = bill_named(client, fam, "Electricity")
    client.post(f"/v1/families/{fam}/bills/{b['id']}/paid", json={"member_id": m["Priya"]})
    said = client.post(url, json={"question": "how much did I spend on electricity"}).json()["answer"]
    assert "₹1,850" in said and "Electricity" in said and "due" not in said


def _all(view):
    return [e for d in view["days"].values() for e in d]


def test_calendar_shows_bills_and_vaccines_only_on_their_real_date(client, fam):
    client.post("/v1/tick")
    dec = client.get(f"/v1/families/{fam}/calendar?month=2026-12").json()
    internet = [d for d, es in dec["days"].items() for e in es if e["category"] == "bills" and e["title"].startswith("Internet")]
    assert internet == ["2026-12-26"]
    jan = client.get(f"/v1/families/{fam}/calendar?month=2027-01").json()
    vaccine = [d for d, es in jan["days"].items() for e in es if "vaccination" in e["title"]]
    assert vaccine == ["2027-01-04"]
    assert not [e for e in _all(dec) if "vaccination" in e["title"]]


def test_bill_due_date_range_and_names(client, fam):
    url = f"/v1/families/{fam}/bills"
    assert client.post(url, json=new_body(client, fam, next_due="0001-01-01")).status_code == 422
    assert client.post(url, json=new_body(client, fam, next_due="9999-12-31")).status_code == 422
    assert client.post(url, json=new_body(client, fam, name="   ")).status_code == 422
    made = client.post(url, json=new_body(client, fam, name="  Mobile  "))
    assert made.status_code == 201 and made.json()["name"] == "Mobile"
    one = f"{url}/{made.json()['id']}"
    assert client.patch(one, json={"next_due": "0001-01-01"}).status_code == 422
    assert client.patch(one, json={"name": "  "}).status_code == 422
    assert client.patch(one, json={"name": " Phone "}).json()["name"] == "Phone"
