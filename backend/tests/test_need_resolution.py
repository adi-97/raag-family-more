import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.models import Alert, Order, OrderState
from app.services import agent
from app.services import orders as svc
from app.services.agent import NullPlanner, ToolCall
from tests.test_agent import FakePlanner

T0 = "2026-12-25T10:00:00+05:30"
T1 = "2026-12-25T12:00:00+05:30"


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c
    agent.set_planner(NullPlanner())


class Scene:
    def __init__(self, client):
        self.client = client
        client.post("/v1/clock", json={"at": T0})
        self.fam = client.post("/v1/demo/seed").json()["id"]
        members = client.get(f"/v1/families/{self.fam}/dashboard").json()["members"]
        self.ids = {m["name"]: m["id"] for m in members}
        self.token = next(m["link_token"] for m in members if m["role"] == "elder")

    def tell(self, who, message="அம்மாவுக்கு சாப்பாடு order பண்ணுங்க."):
        words = {"Rahul": "பையன் கிட்ட சொல்லு", "Priya": "மகள் கிட்ட சொல்லு"}[who]
        agent.set_planner(FakePlanner(ToolCall("tell_family", {"member_id": self.ids[who], "message": message, "reply": "ok", "her_words": words})))
        return self.client.post(f"/v1/link/{self.token}/chat", json={"text": f"எனக்கு சாப்பிடணும். {words}, order பண்ண சொல்லி.", "language": "ta-IN"}).json()

    def needs(self):
        return self.client.get(f"/v1/families/{self.fam}/needs").json()

    def request(self):
        return next(n for n in self.needs() if n["category"] == "request")

    def alert(self, need_id):
        with self.client.app.state.factory() as session:
            return session.scalar(select(Alert).where(Alert.dedupe_key == f"need:{need_id}"))

    def at(self, iso):
        self.client.post("/v1/clock", json={"at": iso})

    def postcard(self, sender):
        return self.client.post(
            f"/v1/families/{self.fam}/postcards", json={"from_member_id": self.ids[sender], "to_member_id": self.ids["Kamala"], "text": "I will do it"}
        )


@pytest.fixture
def scene(client):
    return Scene(client)


def test_tell_family_records_a_request_for_the_recipient(scene):
    assert scene.tell("Rahul")["told"]["member_id"] == scene.ids["Rahul"]
    need = scene.request()
    assert need["assigned_to_id"] == scene.ids["Rahul"] and need["status"] == "open" and need["resolved_at_ist"] is None
    assert scene.alert(need["id"]).handled_at is None


def test_the_same_open_request_is_not_duplicated(scene):
    scene.tell("Rahul")
    scene.tell("Rahul")
    assert len([n for n in scene.needs() if n["category"] == "request"]) == 1


def test_a_reply_from_the_assigned_member_resolves_it_and_its_alert(scene):
    scene.tell("Rahul")
    need = scene.request()
    scene.at(T1)
    assert scene.postcard("Rahul").status_code == 201
    done = scene.request()
    assert done["status"] == "handled" and done["resolved_at_ist"].startswith("2026-12-25T12:00")
    alert = scene.alert(need["id"])
    assert alert.handled_at is not None and alert.handled_by_id == scene.ids["Rahul"]


def test_an_unrelated_members_postcard_does_not_resolve_it(scene):
    scene.tell("Rahul")
    scene.at(T1)
    scene.postcard("Priya")
    need = scene.request()
    assert need["status"] == "open"
    assert scene.alert(need["id"]).handled_at is None


def test_a_real_conversation_resolves_it(scene):
    scene.tell("Priya")
    scene.at(T1)
    body = {"elder_id": scene.ids["Kamala"], "with_member_id": scene.ids["Priya"], "kind": "call"}
    assert scene.client.post(f"/v1/families/{scene.fam}/conversations", json=body).status_code == 201
    assert scene.request()["status"] == "handled"


def test_a_resolved_request_can_be_repeated_as_a_new_one(scene):
    scene.tell("Rahul")
    scene.at(T1)
    scene.postcard("Rahul")
    scene.tell("Rahul")
    assert sorted(n["status"] for n in scene.needs() if n["category"] == "request") == ["handled", "open"]


def test_marking_done_closes_the_alert_and_records_who(scene):
    scene.tell("Rahul")
    need = scene.request()
    scene.at(T1)
    r = scene.client.post(f"/v1/families/{scene.fam}/needs/{need['id']}/status", json={"status": "handled", "member_id": scene.ids["Priya"]})
    assert r.status_code == 200 and r.json()["resolved_at_ist"]
    assert scene.alert(need["id"]).handled_by_id == scene.ids["Priya"]
    assert scene.request()["claimed_by"] == "Priya"


def test_reopening_clears_the_resolved_time(scene):
    scene.tell("Rahul")
    need = scene.request()
    url = f"/v1/families/{scene.fam}/needs/{need['id']}/status"
    scene.client.post(url, json={"status": "handled"})
    scene.client.post(url, json={"status": "open"})
    assert scene.request()["resolved_at_ist"] is None


def test_a_delivered_order_closes_the_need_alert(scene):
    need = scene.client.post(f"/v1/families/{scene.fam}/needs", json={"member_id": scene.ids["Kamala"], "text": "I want dosa"}).json()
    shop = scene.client.get(f"/v1/families/{scene.fam}/shops").json()[0]
    body = {"elder_id": scene.ids["Kamala"], "shop_id": shop["id"], "items": [{"name": "dosa", "qty": 1}], "price_limit_paise": 40000, "need_id": need["id"], "elder_confirmed": True}
    order = scene.client.post(f"/v1/families/{scene.fam}/orders", json=body).json()
    with scene.client.app.state.factory() as session:
        row = session.get(Order, order["id"])
        row.state = OrderState.PLACED
        svc.close_order(session, row, OrderState.DELIVERED, scene.client.app.state.clock.now())
        session.commit()
    done = next(n for n in scene.needs() if n["id"] == need["id"])
    assert done["status"] == "handled" and done["resolved_at_ist"]
    assert scene.alert(need["id"]).handled_at is not None


def test_a_resolved_need_shows_once_in_the_activity_feed(scene):
    scene.tell("Rahul")
    scene.at(T1)
    scene.postcard("Rahul")
    feed = scene.client.get(f"/v1/families/{scene.fam}/activity").json()
    rows = [i for i in feed if i["kind"] == "need"]
    assert len(rows) == 1 and rows[0]["badge"] == "handled"
