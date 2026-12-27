from app.api import guard
from tests.test_users import _signup


def test_strangers_cannot_use_up_a_familys_allowance(client, monkeypatch):
    monkeypatch.setattr(guard, "DENIED_PER_MINUTE", 10**6)
    fam = client.post("/v1/demo/seed").json()["id"]
    owner = _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    for _ in range(guard.PER_MINUTE + 1):
        assert client.post(f"/v1/families/{fam}/assist", json={"text": "hi"}).status_code == 401
    r = client.post(f"/v1/families/{fam}/assist", json={"text": "hi"}, headers={"Authorization": f"Bearer {owner['token']}"})
    assert r.status_code != 429


def test_rejected_requests_are_limited_by_address(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    codes = [client.get(f"/v1/families/{fam}/dashboard").status_code for _ in range(guard.DENIED_PER_MINUTE + 1)]
    assert codes[:-1] == [401] * guard.DENIED_PER_MINUTE and codes[-1] == 429


def test_password_guessing_is_limited_per_account(client, monkeypatch):
    monkeypatch.setenv("TRUST_PROXY", "1")
    _signup(client, "Priya", "priya@example.com")
    codes = [
        client.post("/v1/auth/login", json={"email": "Priya@example.com", "password": f"wrong-{i}"}, headers={"X-Forwarded-For": f"10.0.0.{i}"}).status_code
        for i in range(guard.LOGIN_PER_MINUTE + 1)
    ]
    assert 429 not in codes[:-1] and codes[-1] == 429


def test_the_proxy_address_is_the_last_one(client, monkeypatch):
    monkeypatch.setenv("TRUST_PROXY", "1")

    class Fake:
        headers = {"x-forwarded-for": "1.2.3.4, 9.9.9.9"}
        client = None

    assert guard.client_ip(Fake()) == "9.9.9.9"


def test_oversized_bodies_are_refused_before_reading(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    token = next(m["link_token"] for m in members if m["role"] == "elder")
    big = b"0" * (guard.MAX_VOICE_BODY + 1)
    assert client.post(f"/v1/link/{token}/hear", content=big, headers={"Content-Type": "audio/wav"}).status_code == 413


def test_pages_carry_security_headers(client):
    headers = client.get("/family").headers
    assert headers["X-Frame-Options"] == "SAMEORIGIN" and headers["Referrer-Policy"] == "no-referrer"
    assert "frame-ancestors 'self'" in headers["Content-Security-Policy"]


def test_api_docs_are_hidden_outside_demo_mode(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setenv("DEMO_MODE", "0")
    with TestClient(create_app(f"sqlite:///{tmp_path / 'live.db'}", run_worker=False)) as c:
        assert c.get("/docs").status_code == 404 and c.get("/openapi.json").status_code == 404
        assert c.post("/v1/demo/seed").status_code == 404
