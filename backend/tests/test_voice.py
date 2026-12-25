import base64

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

WEBM = "data:audio/webm;base64," + base64.b64encode(b"\x1a\x45\xdf\xa3" + b"\x00" * 200).decode()


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    return client.post("/v1/demo/seed").json()["id"]


def people(client, fam):
    return {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}


def test_family_voice_message_reaches_amma(client, fam):
    p = people(client, fam)
    card = client.post(f"/v1/families/{fam}/postcards", json={"from_member_id": p["Priya"]["id"], "to_member_id": p["Kamala"]["id"], "text": "Amma, listen to this"}).json()
    r = client.put(f"/v1/families/{fam}/postcards/{card['id']}/audio", json={"audio": WEBM, "seconds": 7})
    assert r.status_code == 200 and r.json()["audio_seconds"] == 7
    token = p["Kamala"]["link_token"]
    listed = client.get(f"/v1/link/{token}/postcards").json()
    assert next(c for c in listed if c["id"] == card["id"])["audio_seconds"] == 7
    audio = client.get(f"/v1/link/{token}/postcards/{card['id']}/audio")
    assert audio.headers["content-type"] == "audio/webm"
    assert audio.content.startswith(b"\x1a\x45\xdf\xa3")


def test_amma_sends_a_voice_only_message(client, fam):
    p = people(client, fam)
    token = p["Kamala"]["link_token"]
    r = client.post(f"/v1/link/{token}/postcards", json={"to_member_id": p["Priya"]["id"], "audio": WEBM, "seconds": 12})
    assert r.status_code == 201
    card = r.json()
    assert card["audio_seconds"] == 12 and card["from"] == "Kamala"
    got = client.get(f"/v1/families/{fam}/postcards/{card['id']}/audio")
    assert got.status_code == 200


@pytest.mark.parametrize("body,code", [
    ({"audio": "not audio", "seconds": 3}, 422),
    ({"audio": "data:audio/webm;base64," + base64.b64encode(b"GIF89a" + b"0" * 30).decode(), "seconds": 3}, 422),
    ({"audio": WEBM, "seconds": 500}, 422),
])
def test_bad_recordings_rejected(client, fam, body, code):
    p = people(client, fam)
    card = client.post(f"/v1/families/{fam}/postcards", json={"from_member_id": p["Priya"]["id"], "to_member_id": p["Kamala"]["id"], "text": "hi"}).json()
    assert client.put(f"/v1/families/{fam}/postcards/{card['id']}/audio", json=body).status_code == code


def test_amma_cannot_message_children_or_read_others(client, fam):
    p = people(client, fam)
    token = p["Kamala"]["link_token"]
    assert client.post(f"/v1/link/{token}/postcards", json={"to_member_id": p["Arjun"]["id"], "text": "hi"}).status_code == 422
    assert client.post(f"/v1/link/{token}/postcards", json={"to_member_id": p["Priya"]["id"]}).status_code == 422
    other = client.post(f"/v1/families/{fam}/postcards", json={"from_member_id": p["Rahul"]["id"], "to_member_id": p["Priya"]["id"], "text": "dinner?"}).json()
    client.put(f"/v1/families/{fam}/postcards/{other['id']}/audio", json={"audio": WEBM, "seconds": 2})
    assert client.get(f"/v1/link/{token}/postcards/{other['id']}/audio").status_code == 404


def test_her_voice_message_is_written_down_and_translated(client, fam):
    from app.services import hearing, translation
    from app.services.hearing import NullTranscriber
    from app.services.translation import NullTranslator
    from tests.test_hear import FakeTranscriber
    from tests.test_sim_voice import FakeTranslator

    seen = FakeTranscriber("நான் நலமாக இருக்கிறேன்")
    hearing.set_transcriber(seen)
    translation.set_translator(FakeTranslator())
    try:
        p = people(client, fam)
        r = client.post(f"/v1/link/{p['Kamala']['link_token']}/postcards", json={"to_member_id": p["Priya"]["id"], "audio": WEBM, "seconds": 9}).json()
        assert r["original_text"] == "நான் நலமாக இருக்கிறேன்"
        assert r["text"] == "[en-IN] நான் நலமாக இருக்கிறேன்" and r["translation_status"] == "done"
        long = client.post(f"/v1/link/{p['Kamala']['link_token']}/postcards", json={"to_member_id": p["Priya"]["id"], "audio": WEBM, "seconds": 90}).json()
        assert long["original_text"] == "🎤" and len(seen.seen) == 1
    finally:
        hearing.set_transcriber(NullTranscriber())
        translation.set_translator(NullTranslator())
