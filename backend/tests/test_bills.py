import pytest
from tests.conftest import wipe



@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    return client.post("/v1/demo/seed").json()["id"]


def members(client, fam):
    rows = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    return {m["name"]: m["id"] for m in rows}


def bills(client, fam):
    return client.get(f"/v1/families/{fam}/bills").json()


def bill_named(client, fam, name):
    return next(b for b in bills(client, fam)["bills"] if b["name"] == name)


def titles(client, fam):
    return [u["title"] for u in client.get(f"/v1/families/{fam}/dashboard").json()["upcoming"]]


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


def test_list_status_and_month_total(client, fam):
    data = bills(client, fam)
    assert [b["name"] for b in data["bills"]] == ["Internet", "Electricity", "Cooking gas", "Water", "Property tax"]
    assert data["due_soon_count"] == 1
    assert bill_named(client, fam, "Internet")["status"] == "due_soon"
    assert bill_named(client, fam, "Internet")["days_left"] == 1
    assert bill_named(client, fam, "Cooking gas")["status"] == "upcoming"
    assert bill_named(client, fam, "Cooking gas")["paid_recently"] is False
    expected = 92_500 + 10_667 + 90_500 + 69_900 + 35_000
    assert data["month_total_paise"] == expected


def test_new_bill_has_upcoming_reminder_immediately(client, fam):
    r = client.post(f"/v1/families/{fam}/bills", json=new_body(client, fam))
    assert r.status_code == 201
    assert r.json()["reminder_id"] and r.json()["days_left"] == 5
    assert titles(client, fam).count("Mobile bill due") == 2


def test_elder_or_child_payer_is_rejected(client, fam):
    m = members(client, fam)
    for who in ("Kamala", "Arjun"):
        r = client.post(f"/v1/families/{fam}/bills", json=new_body(client, fam, payer_id=m[who]))
        assert r.status_code == 422
    assert len(bills(client, fam)["bills"]) == 5


def test_mark_paid_records_expense_and_advances(client, fam):
    m = members(client, fam)
    b = bill_named(client, fam, "Internet")
    r = client.post(f"/v1/families/{fam}/bills/{b['id']}/paid", json={"member_id": m["Rahul"]})
    assert r.status_code == 200
    out = r.json()
    assert out["next_due"] == "2027-01-26" and out["last_paid_on"] == "2026-12-25"
    assert out["last_paid_paise"] == 69_900 and out["paid_recently"] is True
    month = client.get(f"/v1/families/{fam}/expenses?month=2026-12").json()
    item = next(i for i in month["items"] if i["id"] == out["expense_id"])
    assert item["category"] == "bills" and item["note"] == "Internet bill" and item["amount_paise"] == 69_900
    assert "Internet bill due" not in titles(client, fam)


def test_paid_requires_amount_when_none_and_catches_up(client, fam):
    m = members(client, fam)
    body = new_body(client, fam, next_due="2026-09-30")
    body.pop("amount_paise")
    b = client.post(f"/v1/families/{fam}/bills", json=body).json()
    assert b["status"] == "overdue"
    url = f"/v1/families/{fam}/bills/{b['id']}/paid"
    assert client.post(url, json={"member_id": m["Priya"]}).status_code == 422
    assert client.post(url, json={"member_id": m["Kamala"], "amount_paise": 100}).status_code == 422
    out = client.post(url, json={"member_id": m["Priya"], "amount_paise": 50_000}).json()
    assert out["next_due"] == "2026-12-30"


def test_patch_moves_upcoming_event(client, fam):
    b = bill_named(client, fam, "Electricity")
    assert titles(client, fam).count("Electricity bill due") == 2
    r = client.patch(f"/v1/families/{fam}/bills/{b['id']}", json={"next_due": "2027-03-01", "amount_paise": 200_000})
    assert r.status_code == 200 and r.json()["next_due"] == "2027-03-01"
    assert "Electricity bill due" not in titles(client, fam)
    ups = client.get(f"/v1/families/{fam}/dashboard").json()["upcoming"]
    assert not any(u["title"] == "Electricity bill due" for u in ups)
    client.patch(f"/v1/families/{fam}/bills/{b['id']}", json={"next_due": "2026-12-27", "name": "Power"})
    assert "Power bill due" in titles(client, fam)


def test_patch_to_elder_payer_is_rejected(client, fam):
    m = members(client, fam)
    b = bill_named(client, fam, "Water")
    r = client.patch(f"/v1/families/{fam}/bills/{b['id']}", json={"payer_id": m["Kamala"]})
    assert r.status_code == 422
    assert bill_named(client, fam, "Water")["payer_id"] == m["Priya"]


def test_delete_removes_bill_and_events(client, fam):
    b = bill_named(client, fam, "Internet")
    assert "Internet bill due" in titles(client, fam)
    assert client.delete(f"/v1/families/{fam}/bills/{b['id']}").status_code == 204
    assert all(x["name"] != "Internet" for x in bills(client, fam)["bills"])
    assert "Internet bill due" not in titles(client, fam)
    assert client.delete(f"/v1/families/{fam}/bills/{b['id']}").status_code == 404


def test_family_delete_purges_bills(client, fam):
    assert wipe(client, fam).status_code == 204
    from app.models import Bill
    from sqlalchemy import func, select

    with client.app.state.factory() as session:
        assert session.scalar(select(func.count()).select_from(Bill)) == 0


def test_bill_pay_link_is_saved_and_must_be_https(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    bill = client.get(f"/v1/families/{fam}/bills").json()["bills"][0]
    url = f"/v1/families/{fam}/bills/{bill['id']}"
    r = client.patch(url, json={"pay_app": "paytm", "pay_url": "https://paytm.com/electricity-bill-payment"})
    assert r.status_code == 200 and r.json()["pay_app"] == "paytm" and r.json()["pay_url"].startswith("https://")
    assert client.patch(url, json={"pay_url": "javascript:alert(1)"}).status_code == 422
    assert client.patch(url, json={"pay_app": "Bad App!"}).status_code == 422
    assert client.patch(url, json={"pay_url": None}).json()["pay_url"] is None


def test_bill_named_with_bill_is_not_doubled_in_the_expense_note(client, fam):
    m = members(client, fam)
    made = client.post(f"/v1/families/{fam}/bills", json=new_body(client, fam, name="Electricity bill", category="electricity")).json()
    out = client.post(f"/v1/families/{fam}/bills/{made['id']}/paid", json={"member_id": m["Rahul"]}).json()
    month = client.get(f"/v1/families/{fam}/expenses?month=2026-12").json()
    assert next(i for i in month["items"] if i["id"] == out["expense_id"])["note"] == "Electricity bill"
