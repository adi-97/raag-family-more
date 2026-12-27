import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import sign_in_ids


@pytest.fixture
def family(tmp_path):
    sign_in_ids._fails.clear()
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as client:
        fam = client.post("/v1/demo/seed").json()["id"]
        members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
        by_role = lambda role: next(m for m in members if m["role"] == role)
        yield client, fam, by_role
    sign_in_ids._fails.clear()


def give_id(client, fam, member, login_id):
    return client.put(f"/v1/families/{fam}/members/{member['id']}/sign-in-id", json={"login_id": login_id})


def test_amma_signs_in_with_her_id_and_lands_on_her_screen(family):
    client, fam, by_role = family
    amma = by_role("elder")
    assert give_id(client, fam, amma, " Kamala.Amma ").json()["login_id"] == "kamala.amma"
    res = client.post("/v1/sign-in/id", json={"login_id": "KAMALA.amma"}).json()
    assert res["kind"] == "elder" and res["path"] == f"/link/{amma['link_token']}"
    assert client.get(res["path"]).status_code == 200
    assert client.post("/v1/sign-in/id", json={"login_id": "kamala.amma"}).status_code == 200


def test_a_kid_gets_only_a_kids_screen(family):
    client, fam, by_role = family
    kid = by_role("child")
    give_id(client, fam, kid, "arjun7")
    res = client.post("/v1/sign-in/id", json={"login_id": "arjun7"}).json()
    assert res["kind"] == "kid" and res["path"].startswith("/kid/")
    token = res["path"].split("/")[-1]
    view = client.get(f"/v1/kid/{token}").json()
    assert view["child"]["id"] == kid["id"] and view["family_id"] == fam
    assert "link_token" not in view["child"] and "members" not in view
    assert client.get(f"/v1/link/{token}").status_code == 404


def test_the_family_sees_who_has_an_id(family):
    client, fam, by_role = family
    give_id(client, fam, by_role("child"), "arjun7")
    rows = client.get(f"/v1/families/{fam}/sign-in-ids").json()
    assert {r["role"] for r in rows} == {"elder", "child"}
    assert [r["login_id"] for r in rows if r["member_id"] == by_role("child")["id"]] == ["arjun7"]


def test_an_id_must_be_unique_and_well_formed(family):
    client, fam, by_role = family
    give_id(client, fam, by_role("elder"), "amma123")
    assert give_id(client, fam, by_role("child"), "amma123").status_code == 409
    assert give_id(client, fam, by_role("child"), "a!").status_code == 422
    assert give_id(client, fam, by_role("elder"), "amma123").status_code == 200


def test_clearing_an_id_stops_it_working(family):
    client, fam, by_role = family
    give_id(client, fam, by_role("elder"), "amma123")
    assert give_id(client, fam, by_role("elder"), "").json()["login_id"] is None
    assert client.post("/v1/sign-in/id", json={"login_id": "amma123"}).status_code == 404


def test_parents_do_not_get_an_id(family):
    client, fam, by_role = family
    assert give_id(client, fam, by_role("me"), "priya").status_code == 422


def test_guessing_is_stopped(family):
    client, _, _ = family
    codes = [client.post("/v1/sign-in/id", json={"login_id": f"guess{n}"}).status_code for n in range(10)]
    assert codes[:8] == [404] * 8 and codes[-1] == 429


def test_a_kid_uses_their_corner_after_the_family_is_claimed(family):
    client, fam, by_role = family
    kid = by_role("child")
    give_id(client, fam, kid, "arjun7")
    owner = client.post("/v1/auth/register", json={"name": "Owner", "email": "owner@example.test", "password": "long-test-pass", "language": "en-IN", "claim_family_id": fam})
    assert owner.status_code == 201, owner.text
    assert client.get(f"/v1/families/{fam}/kids/{kid['id']}").status_code == 401
    token = client.post("/v1/sign-in/id", json={"login_id": "arjun7"}).json()["path"].split("/")[-1]
    screen = client.get(f"/v1/kid/{token}/corner")
    assert screen.status_code == 200 and screen.json()["child"]["id"] == kid["id"]
    assert client.get(f"/v1/kid/{token}/corner/cards").status_code == 200
    assert client.get("/v1/kid/not-a-token/corner").status_code == 404


def test_the_kids_token_opens_games_questions_and_stories(family):
    client, fam, by_role = family
    give_id(client, fam, by_role("child"), "arjun7")
    client.post("/v1/auth/register", json={"name": "Owner", "email": "owner2@example.test", "password": "long-test-pass", "language": "en-IN", "claim_family_id": fam})
    token = client.post("/v1/sign-in/id", json={"login_id": "arjun7"}).json()["path"].split("/")[-1]
    for path in ("play", "questions", "stories"):
        assert client.get(f"/v1/kid/{token}/corner/{path}").status_code == 200, path
