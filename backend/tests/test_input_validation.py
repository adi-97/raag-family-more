import pytest

BIG = 2**70
NOW = "2026-12-25T10:00:00+05:30"


@pytest.fixture
def seeded(client):
    client.post("/v1/clock", json={"at": NOW})
    fam = client.post("/v1/demo/seed").json()["id"]
    members = {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}
    return fam, members


def ids(members):
    elder = next(m for m in members.values() if m["role"] == "elder")
    child = next(m for m in members.values() if m["role"] == "child")
    adult = next(m for m in members.values() if m["role"] == "me")
    return elder["id"], child["id"], adult["id"]


def test_future_reading_is_refused(client, seeded):
    fam, members = seeded
    elder, _, _ = ids(members)
    base = {"member_id": elder, "kind": "bp", "systolic": 120, "diastolic": 80}
    res = client.post(f"/v1/families/{fam}/readings", json={**base, "at": "2030-01-01T10:00:00+05:30"})
    assert res.status_code == 422 and "future" in res.json()["detail"]
    assert client.post(f"/v1/families/{fam}/readings", json={**base, "at": "2026-12-25T10:05:00+05:30"}).status_code == 201
    assert client.post(f"/v1/families/{fam}/readings", json={**base, "at": "2026-12-25T10:30:00+05:30"}).status_code == 422
    assert client.post(f"/v1/families/{fam}/readings", json=base).status_code == 201


@pytest.mark.parametrize("field", ["max_calls_per_day", "status", "mood_consent", "consent_status", "call_window_start", "call_window_end"])
def test_member_patch_null_is_refused(client, seeded, field):
    fam, members = seeded
    elder, _, _ = ids(members)
    res = client.patch(f"/v1/families/{fam}/members/{elder}", json={field: None})
    assert res.status_code == 422


def test_unknown_clip_is_refused(client, seeded):
    fam, members = seeded
    elder, _, _ = ids(members)
    med = {"member_id": elder, "name": "Vitamin D", "times": ["12:00"], "opening_clip_id": 99999}
    assert client.post(f"/v1/families/{fam}/medicines", json=med).status_code == 422
    reminder = {
        "for_member_id": elder, "reminded_member_id": elder, "kind": "medicine", "title": "Vitamin D",
        "channel": "call", "schedule": {"type": "daily", "times": ["12:00"]}, "opening_clip_id": 99999,
    }
    assert client.post(f"/v1/families/{fam}/reminders", json=reminder).status_code == 422


def test_unknown_carer_is_refused(client, seeded):
    fam, members = seeded
    adult = ids(members)[2]
    body = {"carer_id": 99999, "name": "Tulsi"}
    assert client.post(f"/v1/families/{fam}/plants", json=body).status_code == 422
    plant = client.post(f"/v1/families/{fam}/plants", json={**body, "carer_id": adult})
    assert plant.status_code == 201
    assert client.put(f"/v1/families/{fam}/plants/{plant.json()['id']}", json=body).status_code == 422
    assert client.post(f"/v1/families/{fam}/pets", json=body).status_code == 422


@pytest.mark.parametrize("path", ["expenses", "calendar"])
@pytest.mark.parametrize("month", ["9999-12", "1999-12", "2101-01"])
def test_far_months_are_refused(client, seeded, path, month):
    fam, _ = seeded
    res = client.get(f"/v1/families/{fam}/{path}", params={"month": month})
    assert res.status_code == 422 and "month" in res.json()["detail"]
    assert client.get(f"/v1/families/{fam}/{path}", params={"month": "2026-12"}).status_code == 200


def test_huge_numbers_are_refused_not_crashed(client, seeded):
    fam, members = seeded
    elder, _, adult = ids(members)
    assert client.get(f"/v1/families/{BIG}/dashboard").status_code == 422
    assert client.patch(f"/v1/families/{fam}/members/{BIG}", json={"name": "X"}).status_code == 422
    assert client.post(f"/v1/families/{fam}/expenses", json={"member_id": BIG, "amount_paise": 100}).status_code == 422
    assert client.post(f"/v1/families/{fam}/expenses", json={"member_id": adult, "amount_paise": BIG}).status_code == 422
    assert client.post(f"/v1/families/{fam}/plants", json={"carer_id": BIG, "name": "Tulsi"}).status_code == 422
    assert client.post(f"/v1/families/{fam}/medicines", json={"member_id": elder, "name": "A", "times": ["12:00"], "opening_clip_id": BIG}).status_code == 422


@pytest.mark.parametrize(
    "path, body",
    [
        ("medicines", {"member_id": "E", "name": "   ", "times": ["12:00"]}),
        ("reminders", {"for_member_id": "E", "reminded_member_id": "E", "kind": "custom", "title": "  ", "channel": "call", "schedule": {"type": "daily", "times": ["12:00"]}}),
        ("shops", {"elder_id": "E", "name": "   ", "phone": "+919800000009", "language": "ta-IN", "categories": ["grocery"]}),
        ("plants", {"carer_id": "A", "name": "   "}),
        ("pets", {"carer_id": "A", "name": "   "}),
        ("needs", {"member_id": "E", "text": "   "}),
        ("postcards", {"from_member_id": "A", "to_member_id": "E", "text": "   "}),
        ("medical/records", {"member_id": "E", "kind": "visit", "title": "   ", "on": "2026-12-01"}),
    ],
)
def test_blank_names_are_refused(client, seeded, path, body):
    fam, members = seeded
    elder, _, adult = ids(members)
    body = {k: (elder if v == "E" else adult if v == "A" else v) for k, v in body.items()}
    assert client.post(f"/v1/families/{fam}/{path}", json=body).status_code == 422


def test_names_are_trimmed(client, seeded):
    fam, members = seeded
    elder, _, _ = ids(members)
    res = client.post(f"/v1/families/{fam}/medicines", json={"member_id": elder, "name": "  Vitamin D  ", "times": ["12:00"]})
    assert res.status_code == 201
    names = [m["name"] for m in client.get(f"/v1/families/{fam}/medicines").json()]
    assert "Vitamin D" in names


def test_blank_account_name_is_refused(client):
    res = client.post("/v1/auth/register", json={"name": "   ", "email": "a@example.com", "password": "longenough1"})
    assert res.status_code == 422


def test_length_limits(client, seeded):
    fam, members = seeded
    elder, _, _ = ids(members)
    assert client.post("/v1/families", json={"name": "Priya", "language": "en-IN", "phone": "9" * 21}).status_code == 422
    assert client.post("/v1/families", json={"name": "Priya", "language": "en-IN", "phone": "9" * 20}).status_code == 201
    med = {"member_id": elder, "name": "Vitamin D", "times": ["12:00"]}
    assert client.post(f"/v1/families/{fam}/medicines", json={**med, "instructions": "x" * 201}).status_code == 422
    assert client.post(f"/v1/families/{fam}/medicines", json={**med, "instructions": "x" * 200}).status_code == 201


@pytest.mark.parametrize(
    "role, born, ok",
    [
        ("child", "2050-01-01", False),
        ("child", "1950-01-01", False),
        ("child", "2015-01-01", True),
        ("elder", "2090-01-01", False),
        ("elder", "2010-01-01", False),
        ("elder", "1950-01-01", True),
        ("elder", "1890-01-01", False),
        ("adult", "2050-01-01", False),
        ("adult", "1890-01-01", False),
        ("adult", "1985-01-01", True),
    ],
)
def test_birth_dates(client, seeded, role, born, ok):
    fam, members = seeded
    _, _, adult = ids(members)
    body = {"role": role, "name": "Someone", "language": "en-IN", "birth_date": born}
    if role == "child":
        body.update(parent_id=adult, parent_consent=True)
    res = client.post(f"/v1/families/{fam}/members", json=body)
    assert (res.status_code == 201) is ok


def test_birth_date_patch_follows_role(client, seeded):
    fam, members = seeded
    elder, child, _ = ids(members)
    assert client.patch(f"/v1/families/{fam}/members/{child}", json={"birth_date": "1950-01-01"}).status_code == 422
    assert client.patch(f"/v1/families/{fam}/members/{elder}", json={"birth_date": "2090-01-01"}).status_code == 422
    assert client.patch(f"/v1/families/{fam}/members/{elder}", json={"birth_date": "1950-01-01"}).status_code == 200


@pytest.mark.parametrize(
    "changes, ok",
    [
        ({"call_window_start": "20:00", "call_window_end": "09:00"}, False),
        ({"call_window_start": "10:00", "call_window_end": "10:00"}, False),
        ({"call_window_start": "10:00", "call_window_end": "18:00"}, True),
        ({"call_window_start": "21:00"}, False),
        ({"call_window_end": "08:00"}, False),
        ({"call_window_start": "09:00", "call_window_end": "21:00"}, True),
    ],
)
def test_call_windows(client, seeded, changes, ok):
    fam, members = seeded
    elder, _, _ = ids(members)
    res = client.patch(f"/v1/families/{fam}/members/{elder}", json=changes)
    assert (res.status_code == 200) is ok


def test_zero_and_negative_expenses_are_refused(client, seeded):
    fam, members = seeded
    _, _, adult = ids(members)
    for amount in (0, -5):
        assert client.post(f"/v1/families/{fam}/expenses", json={"member_id": adult, "amount_paise": amount}).status_code == 422
    assert client.post(f"/v1/families/{fam}/expenses", json={"member_id": adult, "amount_paise": 1}).status_code == 201


def test_duplicate_medicine_at_same_time_is_refused(client, seeded):
    fam, members = seeded
    elder, _, _ = ids(members)
    body = {"member_id": elder, "name": "  Dolo  ", "times": ["12:00"]}
    assert client.post(f"/v1/families/{fam}/medicines", json=body).status_code == 201
    dup = client.post(f"/v1/families/{fam}/medicines", json={**body, "name": "dolo"})
    assert dup.status_code == 409 and dup.json()["detail"] == "That medicine is already set at this time."
    other_time = client.post(f"/v1/families/{fam}/medicines", json={**body, "times": ["18:00"]})
    assert other_time.status_code == 201
    later = client.post(f"/v1/families/{fam}/medicines", json={**body, "name": "Dolo 2", "times": ["12:00"]})
    assert later.status_code == 201
    clash = client.patch(f"/v1/families/{fam}/medicines/{later.json()['medicine_id']}", json={"name": "DOLO"})
    assert clash.status_code == 409


def test_a_stopped_medicine_does_not_block_a_new_one(client, seeded):
    fam, members = seeded
    elder, _, _ = ids(members)
    body = {"member_id": elder, "name": "Dolo", "times": ["12:00"]}
    first = client.post(f"/v1/families/{fam}/medicines", json=body).json()
    assert client.delete(f"/v1/families/{fam}/medicines/{first['medicine_id']}").status_code == 204
    assert client.post(f"/v1/families/{fam}/medicines", json=body).status_code == 201


def test_alerts_follow_the_demo_clock(client, seeded):
    fam, members = seeded
    elder, _, _ = ids(members)
    client.post("/v1/clock", json={"at": "2026-12-26T08:55:00+05:30"})
    client.post(f"/v1/families/{fam}/readings", json={"member_id": elder, "kind": "bp", "systolic": 190, "diastolic": 120})
    alerts = [a for a in client.get(f"/v1/families/{fam}/dashboard").json()["alerts"] if a["kind"] == "vital"]
    assert alerts and alerts[0]["created_at_ist"].startswith("2026-12-26T08:55")
