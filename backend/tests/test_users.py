


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_register_login_profile_and_sessions(client):
    reg = client.post(
        "/v1/auth/register",
        json={"name": "Priya", "email": "Priya@Example.com", "password": "tulip-garden-77", "language": "ta-IN", "device_label": "Laptop"},
    )
    assert reg.status_code == 201
    data = reg.json()
    token = data["token"]
    assert data["user"]["email"] == "priya@example.com"
    assert len(data["user"]["families"]) == 1
    assert data["user"]["families"][0]["role"] == "owner"

    dup = client.post(
        "/v1/auth/register",
        json={"name": "Priya", "email": "priya@example.com", "password": "tulip-garden-77"},
    )
    assert dup.status_code == 422

    bad_login = client.post("/v1/auth/login", json={"email": "priya@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    login2 = client.post("/v1/auth/login", json={"email": "priya@example.com", "password": "tulip-garden-77", "device_label": "Phone"})
    assert login2.status_code == 200
    token2 = login2.json()["token"]
    sess2_id = login2.json()["session_id"]

    sessions = client.get("/v1/auth/sessions", headers=auth_headers(token)).json()
    assert len(sessions) == 2

    assert client.delete(f"/v1/auth/sessions/{sess2_id}", headers=auth_headers(token)).status_code == 204
    assert client.get("/v1/auth/me", headers=auth_headers(token2)).status_code == 401

    bad_pw = client.patch(
        "/v1/auth/me",
        headers=auth_headers(token),
        json={"current_password": "wrong", "new_password": "newpassword123"},
    )
    assert bad_pw.status_code == 422

    upd = client.patch(
        "/v1/auth/me",
        headers=auth_headers(token),
        json={"name": "Priya S", "current_password": "tulip-garden-77", "new_password": "newpassword123"},
    )
    assert upd.status_code == 200
    assert upd.json()["user"]["name"] == "Priya S"

    assert client.post("/v1/auth/logout", headers=auth_headers(token)).status_code == 204
    assert client.get("/v1/auth/me", headers=auth_headers(token)).status_code == 401

    relogin = client.post("/v1/auth/login", json={"email": "priya@example.com", "password": "newpassword123"})
    assert relogin.status_code == 200


def test_claim_demo_family_invite_roles_and_rotate_elder_link(client):
    fam_id = client.post("/v1/demo/seed").json()["id"]

    owner_reg = client.post(
        "/v1/auth/register",
        json={"name": "Priya", "email": "owner@example.com", "password": "tulip-garden-77", "claim_family_id": fam_id},
    )
    assert owner_reg.status_code == 201
    owner_token = owner_reg.json()["token"]
    owner_id = owner_reg.json()["user"]["id"]
    assert owner_reg.json()["user"]["families"][0]["family_id"] == fam_id

    inv = client.post(
        f"/v1/families/{fam_id}/invites",
        headers=auth_headers(owner_token),
        json={"role": "caregiver", "email": "rahul@example.com"},
    )
    assert inv.status_code == 201
    code = inv.json()["code"]

    rahul_reg = client.post(
        "/v1/auth/register",
        json={"name": "Rahul", "email": "rahul@example.com", "password": "tulip-garden-77", "invite_code": code},
    )
    assert rahul_reg.status_code == 201
    rahul_token = rahul_reg.json()["token"]
    rahul_id = rahul_reg.json()["user"]["id"]

    forbidden_inv = client.post(
        f"/v1/families/{fam_id}/invites",
        headers=auth_headers(rahul_token),
        json={"role": "viewer"},
    )
    assert forbidden_inv.status_code == 403

    promote = client.patch(
        f"/v1/families/{fam_id}/users/{rahul_id}",
        headers=auth_headers(owner_token),
        json={"role": "admin"},
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "admin"

    downgrade_owner = client.patch(
        f"/v1/families/{fam_id}/users/{owner_id}",
        headers=auth_headers(rahul_token),
        json={"role": "viewer"},
    )
    assert downgrade_owner.status_code == 422

    listing = client.get(f"/v1/families/{fam_id}/users", headers=auth_headers(owner_token)).json()
    assert listing["claimed"] is True
    assert len(listing["users"]) == 2
    elder_info = listing["elder_links"][0]
    old_link = elder_info["link_token"]

    rot = client.post(
        f"/v1/families/{fam_id}/members/{elder_info['member_id']}/rotate_link",
        headers=auth_headers(owner_token),
    )
    assert rot.status_code == 200
    new_link = rot.json()["link_token"]
    assert new_link != old_link
    assert client.get(f"/v1/link/{old_link}").status_code == 404
    assert client.get(f"/v1/link/{new_link}").status_code == 200

    assert client.delete(f"/v1/families/{fam_id}/users/{rahul_id}", headers=auth_headers(owner_token)).status_code == 204
    after = client.get(f"/v1/families/{fam_id}/users", headers=auth_headers(owner_token)).json()
    assert len(after["users"]) == 1


def _signup(client, name, email, **extra):
    r = client.post("/v1/auth/register", json={"name": name, "email": email, "password": "tulip-garden-77", **extra})
    assert r.status_code == 201
    return r.json()


def test_claimed_family_access_list_needs_a_signed_in_member(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    owner = _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    invite = client.post(f"/v1/families/{fam}/invites", json={"role": "admin"}, headers=auth_headers(owner["token"]))
    assert invite.status_code == 201
    assert client.get(f"/v1/families/{fam}/users").status_code == 401
    stranger = _signup(client, "Ravi", "ravi@example.com")
    assert client.get(f"/v1/families/{fam}/users", headers=auth_headers(stranger["token"])).status_code == 403
    mine = client.get(f"/v1/families/{fam}/users", headers=auth_headers(owner["token"]))
    assert mine.status_code == 200 and mine.json()["invites"][0]["code"] == invite.json()["code"]


def test_only_family_admins_can_invite_even_before_a_claim(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    stranger = _signup(client, "Ravi", "ravi@example.com")
    r = client.post(f"/v1/families/{fam}/invites", json={"role": "admin"}, headers=auth_headers(stranger["token"]))
    assert r.status_code == 403


def test_signing_up_with_an_invite_joins_without_making_a_second_family(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    owner = _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    code = client.post(f"/v1/families/{fam}/invites", json={"role": "caregiver"}, headers=auth_headers(owner["token"])).json()["code"]
    rahul = _signup(client, "Rahul", "rahul@example.com", invite_code=code)
    assert [(f["family_id"], f["role"]) for f in rahul["user"]["families"]] == [(fam, "caregiver")]


def _claimed_with(client, role):
    fam_id = client.post("/v1/demo/seed").json()["id"]
    owner = _signup(client, "Priya", "owner2@example.com", claim_family_id=fam_id)
    code = client.post(f"/v1/families/{fam_id}/invites", headers=auth_headers(owner["token"]), json={"role": role}).json()["code"]
    other = _signup(client, "Rahul", "other2@example.com", invite_code=code)
    return fam_id, owner, other


def test_only_admins_see_invite_codes_and_her_page_links(client):
    fam_id, owner, viewer = _claimed_with(client, "viewer")
    client.post(f"/v1/families/{fam_id}/invites", headers=auth_headers(owner["token"]), json={"role": "admin"})
    seen = client.get(f"/v1/families/{fam_id}/users", headers=auth_headers(viewer["token"])).json()
    assert seen["invites"] == [] and seen["elder_links"] == [] and len(seen["users"]) == 2
    full = client.get(f"/v1/families/{fam_id}/users", headers=auth_headers(owner["token"])).json()
    assert full["invites"] and full["elder_links"]


def test_a_viewer_can_leave_but_not_change_anything(client):
    fam_id, _, viewer = _claimed_with(client, "viewer")
    headers = auth_headers(viewer["token"])
    assert client.put(f"/v1/families/{fam_id}/settings", headers=headers, json={}).status_code == 403
    assert client.delete(f"/v1/families/{fam_id}/users/{viewer['user']['id']}", headers=headers).status_code == 204


def test_the_simulator_needs_a_member_of_a_claimed_family(client):
    fam_id, owner, _ = _claimed_with(client, "caregiver")
    assert client.get(f"/v1/sim/calls?family_id={fam_id}").status_code == 401
    assert client.post("/v1/sim/calls/1/no_answer").status_code in (401, 404)
    assert client.get(f"/v1/sim/calls?family_id={fam_id}", headers=auth_headers(owner["token"])).status_code == 200


def test_deleting_the_owner_hands_the_family_on_or_removes_it(client):
    fam_id, owner, caregiver = _claimed_with(client, "caregiver")
    assert client.delete("/v1/auth/me", headers=auth_headers(owner["token"])).status_code == 204
    assert client.get(f"/v1/families/{fam_id}/dashboard").status_code == 401
    listing = client.get(f"/v1/families/{fam_id}/users", headers=auth_headers(caregiver["token"])).json()
    assert listing["users"][0]["role"] == "owner"
    assert client.delete("/v1/auth/me", headers=auth_headers(caregiver["token"])).status_code == 204
    assert client.get(f"/v1/families/{fam_id}/dashboard").status_code == 404


def test_invites_create_matching_member_roles_for_all_roles(client):
    owner = _signup(client, "Priya", "priya.roles@example.com")
    fam_id = owner["user"]["families"][0]["family_id"]
    oh = auth_headers(owner["token"])

    elder_inv = client.post(f"/v1/families/{fam_id}/invites", headers=oh, json={"role": "viewer", "member_role": "elder"})
    assert elder_inv.status_code == 201
    assert elder_inv.json()["member_role"] == "elder"
    _signup(client, "Amma", "amma.roles@example.com", invite_code=elder_inv.json()["code"])

    rel_inv = client.post(f"/v1/families/{fam_id}/invites", headers=oh, json={"role": "viewer", "member_role": "relative"})
    assert rel_inv.status_code == 201
    chitti = _signup(client, "Chitti", "chitti.roles@example.com")
    acc = client.post(f"/v1/auth/invites/{rel_inv.json()['code']}/accept", headers=auth_headers(chitti["token"]))
    assert acc.status_code == 200

    child_inv = client.post(f"/v1/families/{fam_id}/invites", headers=oh, json={"role": "viewer", "member_role": "child"})
    assert child_inv.status_code == 201
    _signup(client, "Arjun", "arjun.roles@example.com", invite_code=child_inv.json()["code"])

    bad_me = client.post(f"/v1/families/{fam_id}/invites", headers=oh, json={"role": "caregiver", "member_role": "me"})
    assert bad_me.status_code == 422

    dash = client.get(f"/v1/families/{fam_id}/dashboard", headers=oh).json()
    by_name = {m["name"]: m for m in dash["members"]}
    assert by_name["Amma"]["role"] == "elder" and by_name["Amma"]["link_token"]
    assert by_name["Chitti"]["role"] == "relative"
    assert by_name["Arjun"]["role"] == "child"
