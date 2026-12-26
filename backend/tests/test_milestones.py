from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.calls.service import new_call
from app.main import create_app
from app.models import Member, Role
from app.services import closeness
from app.services.translation import NullTranslator, set_translator
from tests.conftest import ist


class UpperTranslator:
    def translate(self, text, source, target):
        return text.upper()


@pytest.fixture(autouse=True)
def translator():
    set_translator(UpperTranslator())
    yield
    set_translator(NullTranslator())


@pytest.fixture
def circle(session, family):
    fam = family["family"]
    kavya = Member(family_id=fam.id, role=Role.CHILD, name="Kavya", language="en-IN", birth_date=date(2025, 6, 1))
    session.add(kavya)
    session.flush()
    family["amma"].link_token = "tok-amma"
    session.commit()
    return {**family, "kavya": kavya}


def test_milestone_reaches_the_elder_translated_and_marked(session, circle):
    now = ist(2026, 12, 25, 10)
    card = closeness.send_milestone(session, circle["priya"], circle["amma"], circle["kavya"], "Kavya just said 'Ajji'!", now)
    out = closeness.postcard_out(card, closeness.names_of(session, circle["amma"].family_id))
    assert out["kind"] == "milestone" and out["about"] == "Kavya" and out["from"] == "Priya"
    assert out["text"] == "KAVYA JUST SAID 'AJJI'!" and out["original_text"] == "Kavya just said 'Ajji'!"


def test_milestone_is_mentioned_on_the_next_call_once(session, circle):
    closeness.send_milestone(session, circle["priya"], circle["amma"], circle["kavya"], "first steps!", ist(2026, 12, 25, 10))
    call = new_call(session, circle["amma"], "reminders", ist(2026, 12, 25, 11))
    script = {}
    closeness.announce_postcards(session, call, script)
    assert script["postcards"][0]["text"] == "Priya has good news about Kavya. FIRST STEPS!"
    again = {}
    closeness.announce_postcards(session, call, again)
    assert again == {}


def test_only_a_parent_can_share_and_only_about_a_child_in_the_family(session, circle):
    now = ist(2026, 12, 25, 10)
    with pytest.raises(closeness.ClosenessError):
        closeness.send_milestone(session, circle["amma"], circle["priya"], circle["kavya"], "x", now)
    with pytest.raises(closeness.ClosenessError):
        closeness.send_milestone(session, circle["priya"], circle["amma"], circle["amma"], "x", now)


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def test_endpoint_rejects_other_family_child_and_elder_reply_reaches_parent(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()
    dash = client.get(f"/v1/families/{fam['id']}/dashboard").json()
    members = {m["name"]: m for m in dash["members"]}
    token = fam["elder_link"].rsplit("/", 1)[1]
    other = client.post("/v1/families", json={"name": "Stranger", "language": "en-IN", "phone": "+911111111111"}).json()["id"]
    stranger = client.get(f"/v1/families/{other}/dashboard").json()["members"][0]["id"]
    base = f"/v1/families/{fam['id']}/milestones"
    body = {"from_member_id": members["Priya"]["id"], "to_member_id": members["Kamala"]["id"], "about_child_id": members["Arjun"]["id"], "text": "Arjun lost a tooth!"}
    assert client.post(base, json={**body, "about_child_id": stranger}).status_code == 404
    assert client.post(base, json={**body, "from_member_id": members["Kamala"]["id"], "to_member_id": members["Priya"]["id"]}).status_code == 422
    r = client.post(base, json=body)
    assert r.status_code == 201 and r.json()["kind"] == "milestone"
    cards = client.get(f"/v1/link/{token}/postcards").json()
    assert cards[0]["kind"] == "milestone" and cards[0]["about"] == "Arjun"
    reply = client.post(f"/v1/link/{token}/postcards", json={"to_member_id": members["Priya"]["id"], "text": "God bless him"})
    assert reply.status_code == 201
    back = [c for c in client.get(f"/v1/families/{fam['id']}/postcards").json() if c["to_member_id"] == members["Priya"]["id"]]
    assert back and back[0]["from"] == "Kamala"
