import pytest
from fastapi.testclient import TestClient

from app.main import create_app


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


def elder_of(members):
    return next(m for m in members.values() if m["role"] == "elder")


@pytest.fixture
def table(client, demo):
    fam, members = demo
    base = f"/v1/families/{fam}/kids/{members['Arjun']['id']}/play"
    token = elder_of(members)["link_token"]
    return client, base, f"/v1/link/{token}/play", fam, members


def kid_move(client, base, cell):
    return client.post(f"{base}/move", json={"cell": cell})


def elder_move(client, link, game_id, cell):
    return client.post(f"{link}/{game_id}/move", json={"cell": cell})


def test_kid_wins(table):
    client, base, link, _, _ = table
    assert client.get(base).json() == {"game": None}
    game = client.post(base).json()["game"]
    assert game["board"] == "." * 9 and game["turn"] == "kid" and game["opponent"]
    assert client.post(base).json()["game"]["id"] == game["id"]
    assert kid_move(client, base, 0).status_code == 200
    seen = client.get(link).json()["games"]
    assert len(seen) == 1 and seen[0]["your_turn"] is True and seen[0]["board"][0] == "X" and seen[0]["opponent"] == "Arjun"
    assert elder_move(client, link, game["id"], 3).status_code == 200
    kid_move(client, base, 1)
    elder_move(client, link, game["id"], 4)
    done = kid_move(client, base, 2).json()["game"]
    assert done["status"] == "won_kid" and done["your_turn"] is False
    assert elder_move(client, link, game["id"], 5).status_code == 409
    assert client.get(link).json()["games"][0]["status"] == "won_kid"
    again = client.post(base).json()["game"]
    assert again["id"] != game["id"] and again["status"] == "playing"
    assert client.get(base).json()["game"]["id"] == again["id"]


def test_wrong_turn_and_occupied(table):
    client, base, link, _, _ = table
    game = client.post(base).json()["game"]
    assert elder_move(client, link, game["id"], 0).status_code == 409
    kid_move(client, base, 4)
    assert kid_move(client, base, 0).status_code == 409
    assert elder_move(client, link, game["id"], 4).status_code == 409
    assert elder_move(client, link, game["id"], 9).status_code == 422
    assert kid_move(client, base, -1).status_code == 422
    assert elder_move(client, link, game["id"], 0).status_code == 200


def test_other_elder_cannot_move(table):
    client, base, link, fam, members = table
    game = client.post(base).json()["game"]
    kid_move(client, base, 0)
    other = client.post("/v1/demo/seed").json()["id"]
    stranger = next(m for m in client.get(f"/v1/families/{other}/dashboard").json()["members"] if m["role"] == "elder")
    assert stranger["link_token"] != elder_of(members)["link_token"]
    assert elder_move(client, f"/v1/link/{stranger['link_token']}/play", game["id"], 1).status_code == 404
    assert client.get(f"/v1/link/{stranger['link_token']}/play").json()["games"] == []
    assert elder_move(client, "/v1/link/nope/play", game["id"], 1).status_code == 404


def test_draw(table):
    client, base, link, _, _ = table
    game = client.post(base).json()["game"]
    order = [(0, "kid"), (1, "elder"), (2, "kid"), (4, "elder"), (3, "kid"), (5, "elder"), (7, "kid"), (6, "elder"), (8, "kid")]
    last = None
    for cell, who in order:
        last = kid_move(client, base, cell) if who == "kid" else elder_move(client, link, game["id"], cell)
        assert last.status_code == 200
    assert last.json()["game"]["status"] == "draw"
    assert client.get(link).json()["games"][0]["status"] == "draw"
