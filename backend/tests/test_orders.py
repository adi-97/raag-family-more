import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.models import Alert, Approval, Order, OrderState, Shop
from app.services import orders as svc
from tests.conftest import ist

ADDRESS = "Temple Road"
T0 = "2026-12-25T11:00:00+05:30"


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


class Scene:
    def __init__(self, client):
        self.client = client
        self.set_clock(T0)
        self.fam = client.post("/v1/demo/seed").json()["id"]
        members = {m["name"]: m["id"] for m in self.get(f"/v1/families/{self.fam}/dashboard")["members"]}
        self.elder, self.priya, self.rahul, self.arjun = members["Kamala"], members["Priya"], members["Rahul"], members["Arjun"]
        self.shops = {s["name"]: s for s in self.get(f"/v1/families/{self.fam}/shops")}

    def get(self, url):
        return self.client.get(url).json()

    def set_clock(self, iso):
        self.client.post("/v1/clock", json={"at": iso})

    def tick(self, iso=None):
        if iso:
            self.set_clock(iso)
        self.client.post("/v1/tick")

    def shop(self, name):
        return self.shops[name]["id"]

    def order_request(self, shop="Sree Krishna Tiffins", limit=40000, confirmed=True, **extra):
        body = {
            "elder_id": self.elder,
            "shop_id": self.shop(shop),
            "items": [{"name": "masala dosa", "qty": 2}],
            "price_limit_paise": limit,
            "elder_confirmed": confirmed,
            **extra,
        }
        return self.client.post(f"/v1/families/{self.fam}/orders", json=body)

    def order(self, order_id=None):
        rows = self.get(f"/v1/families/{self.fam}/orders")
        return next(o for o in rows if order_id in (None, o["id"]))

    def decide(self, approval_id, member, action="approve"):
        return self.client.post(f"/v1/families/{self.fam}/approvals/{approval_id}/{action}", json={"member_id": member})

    def live(self, purpose):
        calls = self.get(f"/v1/sim/calls?family_id={self.fam}")
        return [c for c in calls if c["purpose"] == purpose]

    def answer(self, call, replies=None, tools=None):
        body = {"replies": replies or {}, "tools": tools or []}
        return self.client.post(f"/v1/sim/calls/{call['id']}/answer", json=body)

    def quote(self, call, price=18000, eta=30, available=True):
        args = {"price_paise": price, "eta_minutes": eta, "available": available}
        return self.answer(call, tools=[{"name": "quote", "args": args}])

    def alerts(self, kind):
        return [a for a in self.get(f"/v1/families/{self.fam}/dashboard")["alerts"] if a["kind"] == kind]

    def approved_order_at_shop(self, **kw):
        order = self.order_request(**kw).json()
        self.decide(order["approval"]["id"], self.priya)
        self.tick()
        return order["id"], self.live("shop_order")[0]

    def db(self):
        return self.client.app.state.factory()


@pytest.fixture
def scene(client):
    return Scene(client)


def test_happy_path_end_to_end(scene):
    need = scene.client.post(f"/v1/families/{scene.fam}/needs", json={"member_id": scene.elder, "text": "I want dosa"}).json()
    created = scene.order_request(confirmed=False, need_id=need["id"]).json()
    assert created["state"] == "requested"

    scene.tick()
    confirm = scene.live("order_confirm")[0]
    assert "Sree Krishna Tiffins" in confirm["script"]["prompt"] and "₹400" in confirm["script"]["prompt"]
    assert ADDRESS not in json.dumps(confirm["script"])
    scene.answer(confirm, replies={0: "haan"})

    order = scene.order(created["id"])
    assert order["state"] == "awaiting_family" and order["approval"]["status"] == "open"
    assert "would like 2 masala dosa from Sree Krishna Tiffins" in scene.alerts("approval")[0]["text"]
    assert scene.decide(order["approval"]["id"], scene.priya).json()["state"] == "approved"

    scene.tick()
    order = scene.order(created["id"])
    assert order["state"] == "calling_shop" and order["approval"]["status"] == "used"
    shop_call = scene.live("shop_order")[0]
    assert shop_call["to_phone"] == scene.shops["Sree Krishna Tiffins"]["phone"]
    assert shop_call["script"]["delivery_address"].endswith("Chennai")
    assert shop_call["script"]["payment"] == "cash on delivery"

    scene.quote(shop_call, price=18000, eta=30)
    order = scene.order(created["id"])
    assert order["state"] == "placed" and order["quoted_price_paise"] == 18000 and order["delivery_eta_minutes"] == 30

    scene.tick()
    update = scene.live("order_update")[0]
    assert "30 minutes" in update["script"]["message"] and "Priya" in update["script"]["message"]
    assert ADDRESS not in json.dumps(update["script"])
    scene.answer(update)

    scene.tick("2026-12-26T10:00:00+05:30")
    followup = scene.live("delivery_followup")[0]
    scene.answer(followup, replies={0: "yes it came"})
    assert scene.order(created["id"])["state"] == "delivered"
    assert next(n for n in scene.get(f"/v1/families/{scene.fam}/needs") if n["id"] == need["id"])["status"] == "handled"
    assert scene.get(f"/v1/families/{scene.fam}/dashboard")["orders"]["orders"][0]["state"] == "delivered"


def test_not_delivered_raises_an_alert_to_call_the_shop(scene):
    order_id, shop_call = scene.approved_order_at_shop()
    scene.quote(shop_call)
    scene.tick("2026-12-26T10:00:00+05:30")
    scene.answer(scene.live("delivery_followup")[0], replies={0: "illa"})
    assert scene.order(order_id)["state"] == "not_delivered"
    assert "call the shop" in scene.alerts("not_delivered")[0]["text"].lower()


def test_elder_can_confirm_with_a_tool_or_decline(scene):
    first = scene.order_request(confirmed=False).json()
    second = scene.order_request(confirmed=False).json()
    scene.tick()
    confirm_calls = scene.live("order_confirm")
    tool = {"name": "confirm_order", "args": {"order_id": first["id"], "answer": "yes"}}
    scene.answer(confirm_calls[0], tools=[tool], replies={0: "nahi"})
    scene.answer(confirm_calls[1], replies={0: "venda"})
    assert scene.order(first["id"])["state"] == "awaiting_family"
    assert scene.order(second["id"])["state"] == "declined"


def test_no_address_before_the_shop_call_and_none_in_confirm_script(scene):
    created = scene.order_request(limit=40000, confirmed=False).json()
    scene.tick()
    assert ADDRESS not in json.dumps(scene.live("order_confirm")[0]["script"])
    with scene.db() as session:
        assert session.get(Order, created["id"]).address_shared_at is None


def test_price_above_limit_is_never_placed(scene):
    order_id, shop_call = scene.approved_order_at_shop(limit=40000)
    scene.quote(shop_call, price=50000)
    order = scene.order(order_id)
    assert order["state"] == "awaiting_family"
    assert order["price_limit_paise"] == 50000 and order["approval"]["status"] == "open"
    assert scene.live("order_update") == []
    scene.decide(order["approval"]["id"], scene.priya)
    scene.tick()
    scene.quote(scene.live("shop_order")[0], price=50000)
    assert scene.order(order_id)["state"] == "placed"


def test_approval_is_single_use(scene):
    order = scene.order_request().json()
    approval_id = order["approval"]["id"]
    assert scene.decide(approval_id, scene.priya).status_code == 200
    assert scene.decide(approval_id, scene.rahul).status_code == 409
    scene.tick()
    assert scene.order(order["id"])["approval"]["status"] == "used"
    assert scene.decide(approval_id, scene.priya).status_code == 409
    assert len(scene.live("shop_order")) == 1


def test_claiming_twice_only_succeeds_once(session, family):
    from app.models import Shop

    amma, priya = family["amma"], family["priya"]
    shop = Shop(family_id=amma.family_id, elder_id=amma.id, name="S", phone="+91999", language="ml-IN", categories=["food"], consented=True)
    session.add(shop)
    session.flush()
    now = ist(2026, 12, 25, 11)
    order = svc.create_order(session, amma, shop, [{"name": "tea", "qty": 1}], 5000, None, True, now)
    approval = session.get(Approval, order.approval_id)
    svc.approve(session, approval, priya, now)
    assert svc.claim_approval(session, order, now) is None
    assert svc.claim_approval(session, order, now) == "approval_not_available"
    assert order.state == OrderState.CALLING_SHOP


def test_illegal_transitions_are_refused(session, family):
    order = Order(family_id=1, elder_id=1, shop_id=1, state=OrderState.DELIVERED, items=[], price_limit_paise=1)
    with pytest.raises(svc.OrderError):
        svc.move(order, OrderState.PLACED, ist(2026, 12, 25))


def test_open_approval_expires_after_an_hour(scene):
    order = scene.order_request().json()
    scene.tick("2026-12-25T11:30:00+05:30")
    assert scene.order(order["id"])["state"] == "awaiting_family"
    scene.tick("2026-12-25T12:01:00+05:30")
    expired = scene.order(order["id"])
    assert expired["state"] == "declined" and expired["note"] == "approval expired"
    assert expired["approval"]["status"] == "expired"
    assert scene.alerts("approval_expired")[0]["level"] == "info"
    assert scene.decide(order["approval"]["id"], scene.priya).status_code == 409


def test_changed_items_break_the_approval(scene):
    order = scene.order_request().json()
    with scene.db() as session:
        session.get(Order, order["id"]).items = [{"name": "masala dosa", "qty": 20}]
        session.commit()
    response = scene.decide(order["approval"]["id"], scene.priya)
    assert response.status_code == 409 and response.json()["detail"] == "approval_mismatch"
    assert scene.order(order["id"])["state"] == "awaiting_family"


def test_items_changed_after_approval_cancel_the_shop_call(scene):
    order = scene.order_request().json()
    scene.decide(order["approval"]["id"], scene.priya)
    with scene.db() as session:
        session.get(Order, order["id"]).items = [{"name": "masala dosa", "qty": 20}]
        session.commit()
    scene.tick()
    assert scene.live("shop_order") == []
    assert scene.order(order["id"])["state"] == "failed"
    assert scene.order(order["id"])["approval"]["status"] == "approved"


def test_standing_limit_auto_approves_until_used_up(scene):
    first = scene.order_request(limit=20000).json()
    assert first["state"] == "approved" and first["approval"]["standing"] is True
    second = scene.order_request(limit=15000).json()
    assert second["state"] == "awaiting_family" and second["approval"]["standing"] is False
    scene.tick()
    assert scene.order(first["id"])["state"] == "calling_shop"
    assert len(scene.live("shop_order")) == 1


def test_unavailable_shop_falls_back_to_next_consented_shop(scene):
    order_id, shop_call = scene.approved_order_at_shop()
    scene.quote(shop_call, available=False)
    scene.tick()
    fallback = scene.live("shop_order")[0]
    assert fallback["to_phone"] == scene.shops["Udupi Grand"]["phone"]
    assert fallback["script"]["delivery_address"].endswith("Chennai")
    assert scene.order(order_id)["shop"] == "Udupi Grand"
    scene.quote(fallback, available=False)
    assert scene.order(order_id)["state"] == "failed"
    assert scene.alerts("order_failed")[0]["level"] == "action"


def test_shop_that_never_answers_falls_back_then_fails(scene):
    order_id, shop_call = scene.approved_order_at_shop()
    scene.client.post(f"/v1/sim/calls/{shop_call['id']}/no_answer")
    scene.tick("2026-12-25T11:11:00+05:30")
    retry = scene.live("shop_order")[0]
    assert retry["attempt"] == 2
    scene.client.post(f"/v1/sim/calls/{retry['id']}/no_answer")
    scene.tick("2026-12-25T11:12:00+05:30")
    assert scene.live("shop_order")[0]["to_phone"] == scene.shops["Udupi Grand"]["phone"]
    assert scene.order(order_id)["state"] == "calling_shop"


def test_a_child_cannot_approve_or_reject(scene):
    order = scene.order_request().json()
    approval_id = order["approval"]["id"]
    assert scene.decide(approval_id, scene.arjun).status_code == 403
    assert scene.decide(approval_id, scene.arjun, "reject").status_code == 403
    assert scene.order(order["id"])["approval"]["status"] == "open"


def test_family_can_reject(scene):
    order = scene.order_request().json()
    assert scene.decide(order["approval"]["id"], scene.rahul, "reject").json()["state"] == "declined"
    scene.tick()
    assert scene.live("shop_order") == []


def test_only_consented_shops_of_that_elder_can_be_used(scene):
    body = {"elder_id": scene.elder, "name": "New Shop", "phone": "+9100", "language": "ml-IN", "categories": ["food"]}
    shop = scene.client.post(f"/v1/families/{scene.fam}/shops", json=body).json()
    assert shop["consented"] is False
    response = scene.client.post(
        f"/v1/families/{scene.fam}/orders",
        json={"elder_id": scene.elder, "shop_id": shop["id"], "items": [{"name": "tea", "qty": 1}], "price_limit_paise": 1000},
    )
    assert response.status_code == 422


def test_shops_and_orders_cannot_involve_a_child(scene):
    body = {"elder_id": scene.arjun, "name": "X", "phone": "+9100", "language": "en-IN", "categories": ["food"]}
    assert scene.client.post(f"/v1/families/{scene.fam}/shops", json=body).status_code == 422


def test_needs_can_be_claimed_and_updated(scene):
    need = scene.client.post(f"/v1/families/{scene.fam}/needs", json={"member_id": scene.elder, "text": "fix the fan"}).json()
    url = f"/v1/families/{scene.fam}/needs/{need['id']}"
    assert scene.client.post(f"{url}/claim", json={"member_id": scene.arjun}).status_code == 403
    assert scene.client.post(f"{url}/claim", json={"member_id": scene.rahul}).status_code == 200
    assert scene.client.post(f"{url}/claim", json={"member_id": scene.priya}).status_code == 409
    assert scene.client.post(f"{url}/status", json={"status": "handled"}).json()["status"] == "handled"
    listed = scene.get(f"/v1/families/{scene.fam}/needs")
    assert listed[0]["claimed_by"] == "Rahul" and listed[0]["status"] == "handled"


def test_demo_seeds_trusted_shops(scene):
    assert set(scene.shops) == {"Sree Krishna Tiffins", "Lakshmi Medicals", "Udupi Grand"}
    assert all(s["consented"] for s in scene.shops.values())
