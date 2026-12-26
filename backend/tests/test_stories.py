import base64

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.main import create_app
from app.services import hearing
from tests.test_hear import FakeTranscriber

WEBM = "data:audio/webm;base64," + base64.b64encode(b"\x1a\x45\xdf\xa3" + b"\x00" * 200).decode()


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def demo(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    members = {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}
    return fam, members


@pytest.fixture
def fake_ear():
    ear = FakeTranscriber("ஒரு காலத்தில் ஒரு ராஜா இருந்தார்")
    hearing.set_transcriber(ear)
    yield ear
    hearing.set_transcriber(hearing.NullTranscriber())


def elder_url(members):
    return f"/v1/link/{members['Kamala']['link_token']}"


def kid_url(fam, members, name):
    return f"/v1/families/{fam}/kids/{members[name]['id']}/stories"


def test_short_clip_is_transcribed(client, demo, fake_ear):
    fam, members = demo
    made = client.post(f"{elder_url(members)}/stories", json={"audio": WEBM, "seconds": 12, "for_child_id": members["Arjun"]["id"]})
    assert made.status_code == 201
    assert made.json()["text"] == "ஒரு காலத்தில் ஒரு ராஜா இருந்தார்" and made.json()["for_child"] == "Arjun"
    assert len(fake_ear.seen) == 1
    assert [s["id"] for s in client.get(f"{elder_url(members)}/stories").json()] == [made.json()["id"]]


def test_long_clip_keeps_the_title_and_skips_the_transcriber(client, demo, fake_ear):
    _, members = demo
    made = client.post(f"{elder_url(members)}/stories", json={"audio": WEBM, "seconds": 120, "title": "The mango tree"}).json()
    assert made["text"] == "The mango tree" and made["for_child_id"] is None and fake_ear.seen == []
    bare = client.post(f"{elder_url(members)}/stories", json={"audio": WEBM, "seconds": 90}).json()
    assert bare["text"] == "🎙️"


def test_transcriber_failure_falls_back(client, demo):
    _, members = demo
    hearing.set_transcriber(FakeTranscriber(error=True))
    try:
        made = client.post(f"{elder_url(members)}/stories", json={"audio": WEBM, "seconds": 5, "title": "Fallback"})
    finally:
        hearing.set_transcriber(hearing.NullTranscriber())
    assert made.status_code == 201 and made.json()["text"] == "Fallback"


def test_validation(client, demo):
    fam, members = demo
    url = f"{elder_url(members)}/stories"
    assert client.post(url, json={"audio": WEBM, "seconds": 181}).status_code == 422
    assert client.post(url, json={"audio": WEBM, "seconds": 0}).status_code == 422
    assert client.post(url, json={"audio": WEBM, "seconds": 10, "for_child_id": members["Priya"]["id"]}).status_code == 422
    assert client.post(url, json={"audio": "bm90IGF1ZGlv" * 3, "seconds": 10}).status_code == 422
    assert client.post("/v1/link/nope/stories", json={"audio": WEBM, "seconds": 10}).status_code == 404


def test_children_see_their_own_and_shared_stories_only(client, demo, fake_ear):
    fam, members = demo
    url = f"{elder_url(members)}/stories"
    mine = client.post(url, json={"audio": WEBM, "seconds": 8, "for_child_id": members["Arjun"]["id"]}).json()
    shared = client.post(url, json={"audio": WEBM, "seconds": 90, "title": "For all of you"}).json()
    sibling = client.post(url, json={"audio": WEBM, "seconds": 90, "title": "Only Kavya", "for_child_id": members["Kavya"]["id"]}).json()
    arjun = {s["id"]: s for s in client.get(kid_url(fam, members, "Arjun")).json()}
    assert mine["id"] in arjun and shared["id"] in arjun and sibling["id"] not in arjun
    assert arjun[mine["id"]]["has_audio"] and arjun[mine["id"]]["seconds"] == 8 and arjun[mine["id"]]["played"] is False
    assert client.get(f"{kid_url(fam, members, 'Arjun')}/{sibling['id']}/audio").status_code == 404
    assert client.post(f"{kid_url(fam, members, 'Arjun')}/{sibling['id']}/played").status_code == 404


def test_audio_is_served_and_played_is_marked(client, demo, fake_ear):
    fam, members = demo
    made = client.post(f"{elder_url(members)}/stories", json={"audio": WEBM, "seconds": 8, "for_child_id": members["Arjun"]["id"]}).json()
    audio = client.get(f"{kid_url(fam, members, 'Arjun')}/{made['id']}/audio")
    assert audio.headers["content-type"] == "audio/webm" and audio.content.startswith(b"\x1a\x45\xdf\xa3")
    assert client.get(f"{elder_url(members)}/stories/{made['id']}/audio").status_code == 200
    assert client.post(f"{kid_url(fam, members, 'Arjun')}/{made['id']}/played").json() == {"played": True}
    assert next(s for s in client.get(kid_url(fam, members, "Arjun")).json() if s["id"] == made["id"])["played"] is True


def test_voice_only_story_stays_out_of_kid_cards(client, demo):
    fam, members = demo
    client.post(f"{elder_url(members)}/stories", json={"audio": WEBM, "seconds": 90})
    cards = client.get(f"/v1/families/{fam}/kids/{members['Arjun']['id']}/cards").json()["cards"]
    assert all(c["text"] != "🎙️" for c in cards)


def test_grandchildren_list(client, demo):
    _, members = demo
    names = [k["name"] for k in client.get(f"{elder_url(members)}/grandchildren").json()]
    assert names == ["Arjun", "Kavya", "Meera"]


def test_family_purge_removes_story_clips(client, demo, tmp_path):
    fam, members = demo
    client.post(f"{elder_url(members)}/stories", json={"audio": WEBM, "seconds": 90})
    assert client.delete(f"/v1/families/{fam}").status_code == 204
    with create_engine(f"sqlite:///{tmp_path / 'test.db'}").connect() as conn:
        assert conn.execute(text("select count(*) from story_clips")).scalar() == 0
