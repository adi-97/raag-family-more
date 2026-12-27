from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'access.db'}", run_worker=False)) as c:
        c.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        yield c


def h(person):
    return {"Authorization": f"Bearer {person['token']}"}


def signup(client, name, email, **extra):
    r = client.post("/v1/auth/register", json={"name": name, "email": email, "password": "tulip-garden-77", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def claimed(client, *roles):
    fam = client.post("/v1/demo/seed").json()["id"]
    owner = signup(client, "Priya", f"owner{fam}@example.com", claim_family_id=fam)
    people = []
    for i, role in enumerate(roles):
        code = client.post(f"/v1/families/{fam}/invites", headers=h(owner), json={"role": role}).json()["code"]
        people.append(signup(client, f"P{i}", f"p{i}-{fam}@example.com", invite_code=code))
    return fam, owner, people


def test_a_viewer_can_leave_but_cannot_remove_someone_else(client):
    fam, owner, (viewer, carer) = claimed(client, "viewer", "caregiver")
    assert client.delete(f"/v1/families/{fam}/users/{carer['user']['id']}", headers=h(viewer)).status_code == 403
    assert client.delete(f"/v1/families/{fam}/users/{owner['user']['id']}", headers=h(viewer)).status_code == 403


def test_a_caregiver_cannot_remove_others_or_rotate_her_link(client):
    fam, owner, (carer, viewer) = claimed(client, "caregiver", "viewer")
    assert client.delete(f"/v1/families/{fam}/users/{viewer['user']['id']}", headers=h(carer)).status_code == 403
    elder = next(m for m in client.get(f"/v1/families/{fam}/dashboard", headers=h(owner)).json()["members"] if m["role"] == "elder")
    assert client.post(f"/v1/families/{fam}/members/{elder['id']}/rotate_link", headers=h(carer)).status_code == 403


def test_the_owner_cannot_be_removed_and_no_second_owner_can_be_made(client):
    fam, owner, (admin,) = claimed(client, "admin")
    assert client.delete(f"/v1/families/{fam}/users/{owner['user']['id']}", headers=h(admin)).status_code == 422
    assert client.patch(f"/v1/families/{fam}/users/{admin['user']['id']}", headers=h(owner), json={"role": "owner"}).status_code == 422


def test_an_invite_code_works_only_once(client):
    fam, owner, _ = claimed(client)
    code = client.post(f"/v1/families/{fam}/invites", headers=h(owner), json={"role": "caregiver"}).json()["code"]
    signup(client, "First", "first@example.com", invite_code=code)
    late = signup(client, "Late", "late@example.com")
    assert client.post(f"/v1/auth/invites/{code}/accept", headers=h(late)).status_code == 422


def _later(monkeypatch, days):
    from app.services import users

    real = users.utcnow
    monkeypatch.setattr(users, "utcnow", lambda: real() + timedelta(days=days))


def test_an_invite_expires(client, monkeypatch):
    fam, owner, _ = claimed(client)
    code = client.post(f"/v1/families/{fam}/invites", headers=h(owner), json={"role": "caregiver"}).json()["code"]
    late = signup(client, "Late", "late@example.com")
    _later(monkeypatch, 8)
    late = client.post("/v1/auth/login", json={"email": "late@example.com", "password": "tulip-garden-77"}).json()
    assert client.post(f"/v1/auth/invites/{code}/accept", headers=h(late)).status_code == 422


def test_an_invite_for_one_email_cannot_be_used_by_another(client):
    fam, owner, _ = claimed(client)
    code = client.post(f"/v1/families/{fam}/invites", headers=h(owner), json={"role": "caregiver", "email": "Rahul@Example.com"}).json()["code"]
    wrong = signup(client, "Mallory", "mallory@example.com")
    assert client.post(f"/v1/auth/invites/{code}/accept", headers=h(wrong)).status_code == 422
    right = signup(client, "Rahul", "rahul@example.com")
    assert client.post(f"/v1/auth/invites/{code}/accept", headers=h(right)).status_code == 200


def test_an_invite_cannot_link_a_member_of_another_family(client):
    fam, owner, _ = claimed(client)
    other = client.post("/v1/demo/seed").json()["id"]
    stranger = client.get(f"/v1/families/{other}/dashboard").json()["members"][0]
    assert client.post(f"/v1/families/{fam}/invites", headers=h(owner), json={"role": "caregiver", "member_id": stranger["id"]}).status_code == 404


def test_an_invite_of_another_family_cannot_be_deleted_through_mine(client):
    fam, owner, _ = claimed(client)
    other_fam, other_owner, _ = claimed(client)
    theirs = client.post(f"/v1/families/{other_fam}/invites", headers=h(other_owner), json={"role": "viewer"}).json()
    assert client.delete(f"/v1/families/{fam}/invites/{theirs['id']}", headers=h(owner)).status_code == 404


def test_a_stranger_cannot_claim_or_read_a_claimed_family(client):
    fam, owner, _ = claimed(client)
    stranger = signup(client, "Eve", "eve@example.com")
    assert client.post(f"/v1/auth/families/{fam}/claim", headers=h(stranger)).status_code == 403
    assert client.get(f"/v1/families/{fam}/dashboard", headers=h(stranger)).status_code == 403
    assert client.get(f"/v1/families/{fam}/dashboard").status_code == 401


def test_someone_elses_session_cannot_be_revoked(client):
    a = signup(client, "A", "a@example.com")
    b = signup(client, "B", "b@example.com")
    assert client.delete(f"/v1/auth/sessions/{b['session_id']}", headers=h(a)).status_code == 404
    assert client.get("/v1/auth/me", headers=h(b)).status_code == 200


def test_sessions_expire(client, monkeypatch):
    a = signup(client, "A", "a@example.com")
    _later(monkeypatch, 31)
    assert client.get("/v1/auth/me", headers=h(a)).status_code == 401


def test_moving_the_demo_clock_does_not_touch_sessions(client):
    a = signup(client, "A", "a@example.com")
    client.post("/v1/clock", json={"at": "2028-01-01T10:00:00+05:30"})
    assert client.get("/v1/auth/me", headers=h(a)).status_code == 200


def test_garbage_tokens_are_rejected(client):
    fam, owner, _ = claimed(client)
    for header in ("Bearer", "Bearer ", "Basic abc", "Bearer not-a-real-token", owner["token"]):
        assert client.get(f"/v1/families/{fam}/dashboard", headers={"Authorization": header}).status_code == 401


def test_login_is_rate_limited(client):
    signup(client, "A", "a@example.com")
    codes = [client.post("/v1/auth/login", json={"email": "a@example.com", "password": "wrong-password"}).status_code for _ in range(35)]
    assert 429 in codes and codes[0] == 401
