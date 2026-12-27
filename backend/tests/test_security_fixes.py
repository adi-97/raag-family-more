from tests.test_family_safety import claimed, elder_token
from tests.test_guard import joined
from tests.test_users import auth_headers

PASSWORD = "tulip-garden-77"


def test_changing_the_password_signs_out_other_devices(client):
    fam, owner = claimed(client)
    other = client.post("/v1/auth/login", json={"email": "priya@example.com", "password": PASSWORD}).json()
    r = client.patch("/v1/auth/me", json={"current_password": PASSWORD, "new_password": "mango-river-88"}, headers=auth_headers(owner["token"]))
    assert r.status_code == 200
    assert client.get("/v1/auth/me", headers=auth_headers(owner["token"])).status_code == 200
    assert client.get("/v1/auth/me", headers=auth_headers(other["token"])).status_code == 401


def test_making_someone_a_viewer_changes_her_link(client):
    fam, owner = claimed(client)
    oh = auth_headers(owner["token"])
    care = joined(client, fam, owner, "caregiver", "care@example.com")
    before = elder_token(client, fam, oh)
    r = client.patch(f"/v1/families/{fam}/users/{care['user']['id']}", json={"role": "viewer"}, headers=oh)
    assert r.status_code == 200
    after = elder_token(client, fam, oh)
    assert after != before
    assert client.get(f"/v1/link/{before}").status_code == 404


def test_a_member_deleting_their_account_changes_her_link(client):
    fam, owner = claimed(client)
    oh = auth_headers(owner["token"])
    care = joined(client, fam, owner, "caregiver", "care@example.com")
    before = elder_token(client, fam, oh)
    assert client.delete("/v1/auth/me", headers=auth_headers(care["token"])).status_code == 204
    assert elder_token(client, fam, oh) != before


def test_outside_demo_mode_a_family_needs_an_account(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_users import _signup

    monkeypatch.setenv("DEMO_MODE", "0")
    with TestClient(create_app(f"sqlite:///{tmp_path / 'live.db'}", run_worker=False)) as c:
        owner = {"name": "Priya", "language": "ta-IN"}
        assert c.post("/v1/families", json=owner).status_code == 401
        me = _signup(c, "Priya", "priya@example.com")
        fam = c.post("/v1/families", json=owner, headers=auth_headers(me["token"])).json()["id"]
        assert c.get(f"/v1/families/{fam}/dashboard").status_code == 401
        assert c.get(f"/v1/families/{fam}/dashboard", headers=auth_headers(me["token"])).status_code == 200


def test_only_owners_and_admins_remove_someone(client):
    fam, owner = claimed(client)
    oh = auth_headers(owner["token"])
    care = auth_headers(joined(client, fam, owner, "caregiver", "care@example.com")["token"])
    members = client.get(f"/v1/families/{fam}/dashboard", headers=oh).json()["members"]
    elder = next(m["id"] for m in members if m["role"] == "elder")
    r = client.delete(f"/v1/families/{fam}/members/{elder}", headers=care)
    assert r.status_code == 403 and "owner or admin" in r.json()["detail"]
    assert client.delete(f"/v1/families/{fam}/members/{elder}", headers=oh).status_code == 204
