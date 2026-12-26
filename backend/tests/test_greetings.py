import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def home(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        c.post("/v1/clock", json={"at": "2027-01-12T10:00:00+05:30"})
        fam = c.post("/v1/demo/seed").json()["id"]
        members = c.get(f"/v1/families/{fam}/dashboard").json()["members"]
        yield c, fam, {m["role"]: m for m in members}, members


def clock(c, at):
    c.post("/v1/clock", json={"at": at})


def add(c, fam, elder, **kw):
    body = {"elder_id": elder["id"], "kind": "festival", "name": "Pongal", "on_date": "2027-01-14", **kw}
    return c.post(f"/v1/families/{fam}/occasions", json=body)


def notes(c, fam):
    return c.get(f"/v1/families/{fam}/dashboard").json()["notifications"]


def test_the_default_festivals_are_offered(home):
    c, fam, by, _ = home
    out = c.get(f"/v1/families/{fam}/occasions").json()
    assert {"Pongal", "Diwali", "Onam"} <= {f["name"] for f in out["festivals"]}


def test_every_adult_is_asked_the_day_before_and_children_are_not(home):
    c, fam, by, members = home
    assert add(c, fam, by["elder"]).status_code == 201
    clock(c, "2027-01-13T09:30:00+05:30")
    c.post("/v1/tick")
    c.post("/v1/tick")
    asked = [n for n in notes(c, fam) if n["text"].startswith("Record a greeting")]
    adults = [m for m in members if m["role"] in ("me", "adult")]
    assert sorted(n["member_id"] for n in asked) == sorted(m["id"] for m in adults)
    assert all("Pongal" in n["text"] and "tomorrow" in n["text"] for n in asked)
    assert not any(n["member_id"] in {m["id"] for m in members if m["role"] == "child"} for n in asked)


def test_a_child_cannot_record_a_greeting(home):
    c, fam, by, members = home
    occ = add(c, fam, by["elder"]).json()
    child = next((m for m in members if m["role"] == "child"), None)
    if child:
        r = c.post(f"/v1/families/{fam}/occasions/{occ['id']}/greetings", json={"from_member_id": child["id"], "text": "Hi"})
        assert r.status_code == 422


def greeting_calls(c, fam):
    from sqlalchemy import select

    from app.calls.registry import purpose_for
    from app.models import Call, ReminderEvent

    with c.app.state.factory() as s:
        found = []
        for call in s.scalars(select(Call).where(Call.purpose == "reminders")):
            events = s.scalars(select(ReminderEvent).where(ReminderEvent.call_id == call.id)).all()
            if any(e.reminder.kind == "greeting" for e in events):
                found.append((call.scheduled_for, purpose_for(call).build_script(s, call)))
        return found


def test_the_greeting_call_speaks_each_greeting_inside_the_window(home):
    from app.timeutil import to_ist

    c, fam, by, _ = home
    occ = add(c, fam, by["elder"]).json()
    for who, text in (("me", "Happy Pongal, Amma!"), ("adult", "Pongal vazhthukal!")):
        r = c.post(f"/v1/families/{fam}/occasions/{occ['id']}/greetings", json={"from_member_id": by[who]["id"], "text": text})
        assert r.status_code == 201
    clock(c, "2027-01-14T08:00:00+05:30")
    c.post("/v1/tick")
    found = greeting_calls(c, fam)
    assert len(found) == 1
    at, script = found[0]
    assert 9 <= to_ist(at).hour < 20
    item = next(i for i in script["items"] if i["kind"] == "greeting")
    assert "Happy Pongal!" in item["prompt"]
    assert f"{by['me']['name']} says: Happy Pongal, Amma!" in item["prompt"]
    assert f"{by['adult']['name']} says: Pongal vazhthukal!" in item["prompt"]
    assert not item["expects_answer"]


def test_a_greeting_is_never_called_in_the_quiet_hours(home):
    from app.timeutil import to_ist

    c, fam, by, _ = home
    clock(c, "2027-01-14T21:00:00+05:30")
    add(c, fam, by["elder"], on_date="2027-01-14")
    c.post("/v1/tick")
    for at, _script in greeting_calls(c, fam):
        assert 9 <= to_ist(at).hour < 20 and to_ist(at).date().isoformat() != "2027-01-14"


def test_the_elders_page_shows_the_days_greetings(home):
    c, fam, by, _ = home
    occ = add(c, fam, by["elder"]).json()
    c.post(f"/v1/families/{fam}/occasions/{occ['id']}/greetings", json={"from_member_id": by["me"]["id"], "text": "Happy Pongal!"})
    token = by["elder"]["link_token"]
    assert c.get(f"/v1/link/{token}").json()["greetings"] == []
    clock(c, "2027-01-14T07:00:00+05:30")
    today = c.get(f"/v1/link/{token}").json()["greetings"]
    assert today[0]["occasion"] == "Pongal" and today[0]["greetings"][0]["text"] == "Happy Pongal!"


def test_a_birthday_comes_back_every_year_and_can_be_removed(home):
    c, fam, by, _ = home
    occ = add(c, fam, by["elder"], kind="birthday", name="Birthday", on_date="1950-03-02").json()
    assert occ["next_date"] == "2027-03-02"
    assert c.patch(f"/v1/families/{fam}/occasions/{occ['id']}", json={"on_date": "1950-03-05"}).json()["next_date"] == "2027-03-05"
    assert c.delete(f"/v1/families/{fam}/occasions/{occ['id']}").status_code == 204
    assert c.get(f"/v1/families/{fam}/occasions").json()["occasions"] == []
