import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.favourites import search_url, video_id


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def home(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    elder = next(m for m in members if m["role"] == "elder")
    child = next(m for m in members if m["role"] == "child")
    return fam, elder, child


@pytest.mark.parametrize("url,expected", [
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10", "dQw4w9WgXcQ"),
    ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/results?search_query=old+songs", None),
    ("https://evil.example/watch?v=dQw4w9WgXcQ", None),
    ("https://youtu.be/short", None),
])
def test_video_id(url, expected):
    assert video_id(url) == expected


def test_demo_amma_has_favourites_and_dashboard_shows_them(client, home):
    fam, elder, _ = home
    items = client.get(f"/v1/link/{elder['link_token']}/favourites").json()
    assert [i["kind"] for i in items][:2] == ["song", "song"]
    assert items[0]["url"] == search_url(items[0]["title"]) and items[0]["video_id"] is None
    section = client.get(f"/v1/families/{fam}/dashboard").json()["favourites"]
    assert section[0]["elder_id"] == elder["id"] and len(section[0]["items"]) == len(items)


def test_family_adds_orders_and_removes_favourites(client, home):
    fam, elder, _ = home
    base = f"/v1/families/{fam}/favourites"
    added = client.post(base, json={"elder_id": elder["id"], "kind": "series", "title": "Ramayan", "url": "https://youtu.be/dQw4w9WgXcQ"})
    assert added.status_code == 201 and added.json()["video_id"] == "dQw4w9WgXcQ"
    assert client.post(f"{base}/{added.json()['id']}/move", json={"position": 0}).status_code == 204
    items = client.get(f"/v1/link/{elder['link_token']}/favourites").json()
    assert items[0]["title"] == "Ramayan" and [i["position"] for i in items] == list(range(len(items)))
    assert client.delete(f"{base}/{added.json()['id']}").status_code == 204
    assert all(i["title"] != "Ramayan" for i in client.get(f"/v1/link/{elder['link_token']}/favourites").json())


def test_favourites_reject_bad_input(client, home):
    fam, elder, child = home
    base = f"/v1/families/{fam}/favourites"
    assert client.post(base, json={"elder_id": child["id"], "title": "x"}).status_code == 422
    assert client.post(base, json={"elder_id": elder["id"], "kind": "film", "title": "x"}).status_code == 422
    assert client.post(base, json={"elder_id": elder["id"], "title": "x", "url": "http://insecure.example"}).status_code == 422
    assert client.post(base, json={"elder_id": elder["id"], "title": "   "}).status_code == 422
    assert client.delete(f"{base}/9999").status_code == 404


def test_playing_a_favourite_is_logged_as_a_joy(client, home):
    fam, elder, _ = home
    token = elder["link_token"]
    first = client.get(f"/v1/link/{token}/favourites").json()[0]
    assert client.post(f"/v1/link/{token}/favourites/{first['id']}/played").status_code == 204
    assert client.post(f"/v1/link/{token}/favourites/9999/played").status_code == 404
    joys = client.get(f"/v1/families/{fam}/dashboard").json()["joys"]
    assert joys[0]["activities"] == {"favourite": 1}
