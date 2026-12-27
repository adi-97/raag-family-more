import pytest

from app.models import Alert
from tests.conftest import family_name, wipe
from tests.test_guard import joined
from tests.test_users import _signup, auth_headers


def claimed(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    owner = _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    return fam, owner


def elder_token(client, fam, headers=None):
    members = client.get(f"/v1/families/{fam}/dashboard", headers=headers).json()["members"]
    return next(m for m in members if m["role"] == "elder")["link_token"]


def test_only_the_owner_can_delete_a_family(client):
    fam, owner = claimed(client)
    oh = auth_headers(owner["token"])
    caregiver = auth_headers(joined(client, fam, owner, "caregiver", "care@example.com")["token"])
    admin = auth_headers(joined(client, fam, owner, "admin", "admin@example.com")["token"])
    name = family_name(client, fam, oh)
    for who in (caregiver, admin):
        r = client.delete(f"/v1/families/{fam}", params={"confirm": name}, headers=who)
        assert r.status_code == 403 and "owner" in r.json()["detail"]
    assert client.get(f"/v1/families/{fam}/dashboard", headers=oh).status_code == 200
    assert wipe(client, fam, oh).status_code == 204
    assert client.get(f"/v1/families/{fam}/dashboard", headers=oh).status_code == 404


def test_deleting_a_family_needs_its_name_typed(client):
    fam, owner = claimed(client)
    oh = auth_headers(owner["token"])
    for params in ({}, {"confirm": "nope"}):
        r = client.delete(f"/v1/families/{fam}", params=params, headers=oh)
        assert r.status_code == 422 and r.json()["detail"] == "Type the family name to confirm."
    assert client.get(f"/v1/families/{fam}/dashboard", headers=oh).status_code == 200
    r = client.delete(f"/v1/families/{fam}", params={"confirm": family_name(client, fam, oh).upper()}, headers=oh)
    assert r.status_code == 204


def test_an_unclaimed_family_can_be_deleted_with_its_name(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    assert client.delete(f"/v1/families/{fam}").status_code == 422
    assert wipe(client, fam).status_code == 204


def test_a_viewer_never_sees_the_elder_link(client):
    fam, owner = claimed(client)
    oh = auth_headers(owner["token"])
    viewer = auth_headers(joined(client, fam, owner, "viewer", "viewer@example.com")["token"])
    token = elder_token(client, fam, oh)
    assert token
    members = client.get(f"/v1/families/{fam}/dashboard", headers=viewer).json()["members"]
    assert all(m["link_token"] is None for m in members)
    assert token not in client.get(f"/v1/families/{fam}/dashboard", headers=viewer).text
    elder_id = next(m["id"] for m in members if m["role"] == "elder")
    qr = client.get(f"/v1/families/{fam}/members/{elder_id}/link_qr", params={"origin": "http://x.test"})
    assert qr.status_code == 401
    qr = client.get(f"/v1/families/{fam}/members/{elder_id}/link_qr", params={"origin": "http://x.test"}, headers=viewer)
    assert qr.status_code == 403
    assert client.get(f"/v1/families/{fam}/members/{elder_id}/link_qr", params={"origin": "http://x.test"}, headers=oh).status_code == 200
    assert elder_token(client, fam, oh) == token


def test_removing_a_user_rotates_the_elder_links(client):
    fam, owner = claimed(client)
    oh = auth_headers(owner["token"])
    caregiver = joined(client, fam, owner, "caregiver", "care@example.com")
    old = elder_token(client, fam, oh)
    assert client.get(f"/v1/link/{old}/todos").status_code == 200
    uid = caregiver["user"]["id"]
    assert client.delete(f"/v1/families/{fam}/users/{uid}", headers=oh).status_code == 204
    new = elder_token(client, fam, oh)
    assert new != old
    assert client.get(f"/v1/link/{old}/todos").status_code == 404
    assert client.get(f"/v1/link/{new}/todos").status_code == 200


def test_a_child_cannot_handle_an_alert(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    child = next(m["id"] for m in members if m["role"] == "child")
    adult = next(m["id"] for m in members if m["role"] in ("me", "adult"))
    with client.app.state.factory() as s:
        alert = Alert(family_id=fam, level="info", kind="test", text="x")
        s.add(alert)
        s.commit()
        alert_id = alert.id
    r = client.post(f"/v1/families/{fam}/alerts/{alert_id}/handle", params={"member_id": child})
    assert r.status_code == 403 and "family adult" in r.json()["detail"]
    assert client.post(f"/v1/families/{fam}/alerts/{alert_id}/handle", params={"member_id": adult}).status_code == 200


@pytest.mark.parametrize("password", ["12345678", "password", "qwerty123", "11111111", "iloveyou", "PASSWORD", "aaaaaaaaaa"])
def test_common_passwords_are_refused_at_signup(client, password):
    r = client.post("/v1/auth/register", json={"name": "A", "email": "a@example.com", "password": password})
    assert r.status_code == 422 and "too common" in r.json()["detail"]


def test_common_passwords_are_refused_on_change(client):
    owner = _signup(client, "Priya", "priya@example.com")
    r = client.patch("/v1/auth/me", json={"current_password": "tulip-garden-77", "new_password": "12345678"}, headers=auth_headers(owner["token"]))
    assert r.status_code == 422 and "too common" in r.json()["detail"]
    r = client.patch("/v1/auth/me", json={"current_password": "tulip-garden-77", "new_password": "a-better-one-42"}, headers=auth_headers(owner["token"]))
    assert r.status_code == 200
