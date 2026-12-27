from datetime import timedelta

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import model_log
from app.api import access, guard
from app.api.deps import family_or_404
from app.main import create_app
from app.model_log import SarvamPaused, watched
from app.services import public_demo
from app.timeutil import utcnow
from tests.test_users import _signup, auth_headers


@pytest.fixture
def make(tmp_path):
    made = []

    def build(name="test.db"):
        client = TestClient(create_app(f"sqlite:///{tmp_path / name}", run_worker=False))
        client.__enter__()
        made.append(client)
        return client

    yield build
    for c in made:
        c.__exit__(None, None, None)


@pytest.fixture
def client(make):
    return make()


@pytest.fixture(autouse=True)
def fresh_budget():
    model_log.reset_budget()
    yield
    model_log.reset_budget()


def elder_token(client, fam, headers=None):
    members = client.get(f"/v1/families/{fam}/dashboard", headers=headers).json()["members"]
    return next(m["link_token"] for m in members if m["role"] == "elder")


def caller(token, method="GET", path="/v1/families/1/dashboard", cleared=None):
    return access.Caller(token, method, path, utcnow(), cleared)


def test_family_or_404_enforces_membership_itself(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    owner = _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    stranger = _signup(client, "Someone", "someone@example.com")
    code = client.post(f"/v1/families/{fam}/invites", json={"role": "viewer"}, headers=auth_headers(owner["token"])).json()["code"]
    viewer = _signup(client, "Viewer", "viewer@example.com", invite_code=code)
    with client.app.state.factory() as session:
        for raw, method, path, allowed in [
            (owner["token"], "POST", "/v1/anything", True),
            (viewer["token"], "GET", "/v1/anything", True),
            (viewer["token"], "POST", "/v1/anything", False),
            (stranger["token"], "GET", "/v1/anything", False),
            ("", "GET", "/v1/anything", False),
            ("", "POST", "/v1/link/abc/chat", True),
        ]:
            token = access.CALLER.set(caller(raw, method, path))
            try:
                if allowed:
                    assert family_or_404(session, fam).id == fam
                else:
                    with pytest.raises(HTTPException) as err:
                        family_or_404(session, fam)
                    assert err.value.status_code in (401, 403)
            finally:
                access.CALLER.reset(token)


def test_an_unclaimed_family_needs_no_account(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    with client.app.state.factory() as session:
        token = access.CALLER.set(caller("", "POST", "/v1/anything"))
        try:
            assert family_or_404(session, fam).id == fam
        finally:
            access.CALLER.reset(token)


def test_sarvam_activity_is_scoped_to_the_callers_family(client):
    first = client.post("/v1/demo/seed").json()["id"]
    second = client.post("/v1/demo/seed").json()["id"]
    for fam, op in ((first, "mine"), (second, "theirs")):
        scope = model_log.for_family(fam)
        try:
            model_log._note("sarvam-105b", op, 5, True)
        finally:
            model_log.reset_family(scope)
    ops = [r["op"] for r in client.get(f"/v1/families/{first}/sarvam/recent").json()]
    assert "mine" in ops and "theirs" not in ops
    owner = _signup(client, "Priya", "priya@example.com", claim_family_id=second)
    assert client.get(f"/v1/families/{second}/sarvam/recent").status_code == 401
    assert [r["op"] for r in client.get(f"/v1/families/{second}/sarvam/recent", headers=auth_headers(owner["token"])).json()] == ["theirs"]


def test_hear_is_limited_per_link(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    token = elder_token(client, fam)
    codes = [client.post(f"/v1/link/{token}/hear", content=b"not audio", headers={"Content-Type": "audio/wav"}).status_code for _ in range(21)]
    assert 429 not in codes[:20] and codes[20] == 429


def test_one_address_is_limited_across_links(client, monkeypatch):
    monkeypatch.setattr(guard, "PER_IP_MINUTE", 3)
    tokens = [elder_token(client, client.post("/v1/demo/seed").json()["id"]) for _ in range(2)]
    codes = [client.post(f"/v1/link/{tokens[i % 2]}/chat", json={"text": "hello", "language": "en-IN"}).status_code for i in range(4)]
    assert 429 not in codes[:3] and codes[3] == 429


def test_proxy_address_is_used_only_when_trusted(client, monkeypatch):
    monkeypatch.setattr(guard, "PER_IP_MINUTE", 1)
    monkeypatch.setenv("TRUST_PROXY", "1")
    token = elder_token(client, client.post("/v1/demo/seed").json()["id"])
    send = lambda ip: client.post(f"/v1/link/{token}/chat", json={"text": "hello", "language": "en-IN"}, headers={"X-Forwarded-For": ip}).status_code
    assert send("1.1.1.1") == 200 and send("2.2.2.2") == 200 and send("1.1.1.1") == 429


def test_each_public_visitor_gets_a_private_family(make, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    visitor = make()
    fam = visitor.post("/v1/demo/seed").json()["id"]
    assert public_demo.COOKIE in visitor.cookies
    assert visitor.get(f"/v1/families/{fam}/dashboard").status_code == 200
    token = elder_token(visitor, fam)
    assert visitor.post(f"/v1/link/{token}/chat", json={"text": "hello", "language": "ta-IN"}).status_code == 200
    other = TestClient(visitor.app)
    assert other.get(f"/v1/families/{fam}/dashboard").status_code == 401
    theirs = other.post("/v1/demo/seed").json()["id"]
    assert theirs != fam
    assert other.get(f"/v1/families/{fam}/dashboard").status_code == 403
    assert other.get(f"/v1/families/{theirs}/dashboard").status_code == 200


def test_a_visitor_can_seed_three_families_a_day(make, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    visitor = make()
    codes = [visitor.post("/v1/demo/seed").status_code for _ in range(4)]
    assert codes == [201, 201, 201, 429]


def test_outside_the_public_demo_seeding_is_unlimited_and_open(client):
    codes = [client.post("/v1/demo/seed").status_code for _ in range(5)]
    assert codes == [201] * 5
    assert public_demo.COOKIE not in client.cookies


def test_visitor_families_expire_after_a_day(make, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    visitor = make()
    fam = visitor.post("/v1/demo/seed").json()["id"]
    with visitor.app.state.factory() as session:
        assert public_demo.expire(session) == 0
        session.commit()
    later = utcnow() + timedelta(hours=25)
    monkeypatch.setattr(public_demo, "utcnow", lambda: later)
    with visitor.app.state.factory() as session:
        assert public_demo.expire(session) == 1
        session.commit()
    assert visitor.get(f"/v1/families/{fam}/dashboard").status_code == 404


def test_expiry_runs_on_the_tick_only_in_the_public_demo(make, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    visitor = make()
    fam = visitor.post("/v1/demo/seed").json()["id"]
    later = utcnow() + timedelta(hours=25)
    monkeypatch.setattr(public_demo, "utcnow", lambda: later)
    visitor.post("/v1/tick")
    assert visitor.get(f"/v1/families/{fam}/dashboard").status_code == 404


def test_public_demo_has_its_own_daily_sarvam_budget(monkeypatch):
    monkeypatch.delenv("SARVAM_DAILY_CAP", raising=False)
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    monkeypatch.setenv("PUBLIC_DEMO_SARVAM_PER_DAY", "2")
    for _ in range(2):
        with watched("sarvam-105b", "plan"):
            pass
    with pytest.raises(SarvamPaused, match="demo_budget"):
        with watched("sarvam-105b", "plan"):
            pass
    assert model_log.budget()["public_cap"] == 2 and model_log.budget()["cap"] is None


def test_public_budget_defaults_and_is_off_outside_the_demo(monkeypatch):
    monkeypatch.delenv("PUBLIC_DEMO_SARVAM_PER_DAY", raising=False)
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    assert model_log.public_cap() == 300
    monkeypatch.setenv("PUBLIC_DEMO", "0")
    assert model_log.public_cap() is None


def test_spent_budget_falls_back_to_offline_answers(make, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    monkeypatch.setenv("PUBLIC_DEMO_SARVAM_PER_DAY", "0")
    visitor = make()
    fam = visitor.post("/v1/demo/seed").json()["id"]
    token = elder_token(visitor, fam)
    r = visitor.post(f"/v1/link/{token}/chat", json={"text": "Call Priya", "language": "en-IN"})
    assert r.status_code == 200 and r.json().get("action", {}).get("call")


def test_the_public_demo_clock_is_fixed(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    with TestClient(create_app(f"sqlite:///{tmp_path / 'clock.db'}", run_worker=False)) as client:
        assert client.get("/v1/clock").json()["locked"] is True
        assert client.post("/v1/clock", json={"at": "2026-12-25T09:00:00+05:30"}).status_code == 403
        assert client.post("/v1/clock/reset").status_code == 403
        monkeypatch.setenv("PUBLIC_DEMO", "0")
        assert client.get("/v1/clock").json()["locked"] is False
        assert client.post("/v1/clock", json={"at": "2026-12-25T09:00:00+05:30"}).status_code == 200


def test_public_visitors_cannot_spin_the_tick(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    with TestClient(create_app(f"sqlite:///{tmp_path / 'tick.db'}", run_worker=False)) as client:
        codes = [client.post("/v1/tick").status_code for _ in range(7)]
    assert 429 not in codes[:6] and codes[6] == 429
