import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_users import _signup, auth_headers


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def joined(client, fam, owner, role, email):
    code = client.post(f"/v1/families/{fam}/invites", json={"role": role}, headers=auth_headers(owner["token"])).json()["code"]
    return _signup(client, role, email, invite_code=code)


def test_an_unclaimed_demo_family_stays_open(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    assert client.get(f"/v1/families/{fam}/dashboard").status_code == 200


def test_a_claimed_family_is_only_for_its_members(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    owner = _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    stranger = _signup(client, "Someone", "someone@example.com")
    assert client.get(f"/v1/families/{fam}/dashboard").status_code == 401
    assert client.get(f"/v1/families/{fam}/dashboard", headers=auth_headers(stranger["token"])).status_code == 403
    assert client.get(f"/v1/families/{fam}/dashboard", headers=auth_headers(owner["token"])).status_code == 200
    assert client.delete(f"/v1/families/{fam}").status_code == 401


def test_a_viewer_can_look_but_not_change(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    owner = _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    viewer = auth_headers(joined(client, fam, owner, "viewer", "viewer@example.com")["token"])
    assert client.get(f"/v1/families/{fam}/dashboard", headers=viewer).status_code == 200
    r = client.put(f"/v1/families/{fam}/settings", json={"assistant_name": "Kanmani"}, headers=viewer)
    assert r.status_code == 403
    caregiver = auth_headers(joined(client, fam, owner, "caregiver", "care@example.com")["token"])
    assert client.put(f"/v1/families/{fam}/settings", json={"assistant_name": "Kanmani"}, headers=caregiver).status_code == 200


def test_her_voice_link_has_a_spend_limit(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    token = next(m["link_token"] for m in members if m["role"] == "elder")
    codes = [client.post(f"/v1/link/{token}/chat", json={"text": "hello", "language": "ta-IN"}).status_code for _ in range(21)]
    assert codes[:20].count(429) == 0 and codes[20] == 429


def test_model_activity_is_hidden_outside_demo_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "0")
    app = create_app(f"sqlite:///{tmp_path / 'live.db'}", run_worker=False)
    with TestClient(app) as c:
        assert c.get("/v1/families/1/sarvam/recent").status_code == 404


def test_her_link_qr_points_at_the_page_the_family_uses(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    elder = next(m for m in members if m["role"] == "elder")
    r = client.get(f"/v1/families/{fam}/members/{elder['id']}/link_qr", params={"origin": "http://192.168.1.10:8765"})
    assert r.status_code == 200 and r.text.startswith("<svg")
    assert client.get(f"/v1/families/{fam}/members/{elder['id']}/link_qr", params={"origin": "javascript:alert(1)"}).status_code == 422
