import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import pairing


@pytest.fixture
def family(tmp_path):
    pairing._fails.clear()
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as client:
        client.post("/v1/clock", json={"at": "2026-12-28T10:00:00+05:30"})
        fam = client.post("/v1/demo/seed").json()["id"]
        members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
        by_role = lambda role: next(m for m in members if m["role"] == role)
        yield client, fam, by_role
    pairing._fails.clear()


def code_for(client, fam, member):
    res = client.post(f"/v1/families/{fam}/members/{member['id']}/pairing-code")
    assert res.status_code == 200, res.text
    return res.json()


def test_amma_signs_in_with_the_family_code_and_lands_on_her_screen(family):
    client, fam, by_role = family
    amma = by_role("elder")
    made = code_for(client, fam, amma)
    assert len(made["code"]) == 6 and made["kind"] == "elder" and made["minutes"] == 15
    res = client.post("/v1/pair", json={"code": made["code"], "kind": "elder"}).json()
    assert res["kind"] == "elder" and res["path"] == f"/link/{amma['link_token']}"
    assert client.get(res["path"]).status_code == 200


def test_a_code_works_once(family):
    client, fam, by_role = family
    made = code_for(client, fam, by_role("elder"))
    assert client.post("/v1/pair", json={"code": made["code"]}).status_code == 200
    assert client.post("/v1/pair", json={"code": made["code"]}).status_code == 404


def test_a_code_expires_after_fifteen_minutes(family):
    client, fam, by_role = family
    made = code_for(client, fam, by_role("elder"))
    client.post("/v1/clock", json={"at": "2026-12-28T10:16:00+05:30"})
    assert client.post("/v1/pair", json={"code": made["code"]}).status_code == 404


def test_a_new_code_replaces_the_old_one(family):
    client, fam, by_role = family
    amma = by_role("elder")
    old = code_for(client, fam, amma)["code"]
    new = code_for(client, fam, amma)["code"]
    if old != new:
        assert client.post("/v1/pair", json={"code": old}).status_code == 404
    assert client.post("/v1/pair", json={"code": new}).status_code == 200


def test_a_kid_gets_only_a_kids_screen(family):
    client, fam, by_role = family
    kid = by_role("child")
    made = code_for(client, fam, kid)
    res = client.post("/v1/pair", json={"code": made["code"], "kind": "kid"}).json()
    assert res["kind"] == "kid" and res["path"].startswith("/kid/")
    token = res["path"].split("/")[-1]
    view = client.get(f"/v1/kid/{token}").json()
    assert view["child"]["id"] == kid["id"] and view["family_id"] == fam
    assert "link_token" not in view["child"] and "members" not in view
    assert client.get(f"/v1/link/{token}").status_code == 404


def test_a_kids_code_does_not_open_ammas_screen(family):
    client, fam, by_role = family
    made = code_for(client, fam, by_role("child"))
    assert client.post("/v1/pair", json={"code": made["code"], "kind": "elder"}).status_code == 404


def test_parents_do_not_get_phone_codes(family):
    client, fam, by_role = family
    me = by_role("me")
    assert client.post(f"/v1/families/{fam}/members/{me['id']}/pairing-code").status_code == 422


def test_guessing_is_stopped(family):
    client, _, _ = family
    codes = [client.post("/v1/pair", json={"code": f"{n:06d}"}).status_code for n in range(10)]
    assert codes[:8] == [404] * 8 and codes[-1] == 429


def test_deleting_the_family_removes_its_codes(family):
    client, fam, by_role = family
    code_for(client, fam, by_role("elder"))
    from app.models import PairingCode
    session = client.app.state.factory()
    assert session.query(PairingCode).count() == 1
    session.close()
    from app.services.users import family_label
    session = client.app.state.factory()
    name = family_label(session, fam)
    session.close()
    assert client.delete(f"/v1/families/{fam}", params={"confirm": name}).status_code in (200, 204)
    session = client.app.state.factory()
    assert session.query(PairingCode).count() == 0
