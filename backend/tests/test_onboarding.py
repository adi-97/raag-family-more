import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    return client.post("/v1/demo/seed").json()["id"]


def roster(client, fam):
    return {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}


def add(client, fam, **body):
    return client.post(f"/v1/families/{fam}/members", json={"language": "ta-IN", **body})


def test_add_close_relative_with_relation(client, fam):
    r = add(client, fam, role="relative", name="Lakshmi", relation="Aunt", form_of_address="Chitti", phone="+91 98400 11111")
    assert r.status_code == 201
    assert r.json()["relation"] == "Aunt"
    assert r.json()["link_token"] is None
    token = roster(client, fam)["Kamala"]["link_token"]
    contacts = client.get(f"/v1/link/{token}").json()["contacts"]
    assert any(c["name"] == "Lakshmi" for c in contacts)


def test_relatives_are_never_reminded(client, fam):
    rel = add(client, fam, role="relative", name="Ravi", relation="Uncle", phone="+919840022222").json()
    r = client.post(f"/v1/families/{fam}/reminders", json={
        "for_member_id": rel["id"], "reminded_member_id": rel["id"], "kind": "custom", "title": "Hi",
        "channel": "call", "done_rule": "ack", "schedule": {"type": "daily", "times": ["10:00"]},
    })
    assert r.status_code == 422


def test_edit_member_details(client, fam):
    amma = roster(client, fam)["Kamala"]
    r = client.patch(f"/v1/families/{fam}/members/{amma['id']}", json={
        "name": "Kamala", "language": "ml-IN", "form_of_address": "Ammachi", "relation": "Mother",
        "address": "4 Beach Road, Kochi", "device_type": "basic_phone", "call_window_start": "10:00",
    })
    assert r.status_code == 200
    body = r.json()
    assert (body["language"], body["form_of_address"], body["relation"], body["address"]) == ("ml-IN", "Ammachi", "Mother", "4 Beach Road, Kochi")
    assert body["call_window"][0] == "10:00"


@pytest.mark.parametrize("name,change", [
    ("Arjun", {"phone": "+919840033333"}),
    ("Arjun", {"birth_date": None}),
    ("Rahul", {"address": "Somewhere"}),
    ("Rahul", {"name": None}),
    ("Rahul", {"phone": "call me"}),
    ("Kamala", {"call_window_end": "late"}),
])
def test_edit_rules(client, fam, name, change):
    member = roster(client, fam)[name]
    assert client.patch(f"/v1/families/{fam}/members/{member['id']}", json=change).status_code == 422


def test_remove_relative_and_not_caregiver(client, fam):
    rel = add(client, fam, role="relative", name="Meena", relation="Neighbour", phone="+919840044444").json()
    assert client.delete(f"/v1/families/{fam}/members/{rel['id']}").status_code == 204
    assert "Meena" not in roster(client, fam)
    priya = roster(client, fam)["Priya"]
    assert client.delete(f"/v1/families/{fam}/members/{priya['id']}").status_code == 422


def test_removing_a_child_drops_their_reminders(client, fam):
    arjun = roster(client, fam)["Arjun"]
    assert client.delete(f"/v1/families/{fam}/members/{arjun['id']}").status_code == 204
    titles = [r["for_member_id"] for r in client.get(f"/v1/families/{fam}/reminders").json()]
    assert arjun["id"] not in titles


def test_missing_nullable_columns_are_added(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE members (id INTEGER PRIMARY KEY, family_id INTEGER, role VARCHAR(16), name VARCHAR(120), language VARCHAR(16))")
    con.commit()
    con.close()
    create_app(f"sqlite:///{path}", run_worker=False)
    con = sqlite3.connect(path)
    columns = {row[1] for row in con.execute("PRAGMA table_info(members)")}
    con.close()
    assert {"relation", "address", "form_of_address"} <= columns


JPEG = "data:image/jpeg;base64," + __import__("base64").b64encode(b"\xff\xd8\xff\xe0" + b"0" * 64).decode()


def test_member_photo_upload_serve_and_remove(client, fam):
    amma = roster(client, fam)["Kamala"]
    base = f"/v1/families/{fam}/members/{amma['id']}/photo"
    assert amma["photo_url"] is None
    r = client.put(base, json={"image": JPEG})
    assert r.status_code == 200
    url = r.json()["photo_url"]
    assert url.startswith(base + "?v=")
    got = client.get(url)
    assert got.headers["content-type"] == "image/jpeg"
    assert got.content.startswith(b"\xff\xd8\xff")
    assert roster(client, fam)["Kamala"]["photo_url"] == url
    assert client.delete(base).status_code == 204
    assert client.get(base).status_code == 404
    assert roster(client, fam)["Kamala"]["photo_url"] is None


@pytest.mark.parametrize("image", ["not base64!!", "data:image/gif;base64," + __import__("base64").b64encode(b"GIF89a" + b"0" * 20).decode()])
def test_bad_photos_are_rejected(client, fam, image):
    rahul = roster(client, fam)["Rahul"]
    assert client.put(f"/v1/families/{fam}/members/{rahul['id']}/photo", json={"image": image}).status_code == 422
