from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.reminders import schedule as sched
from app.timeutil import IST


@pytest.fixture
def home(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'pets.db'}", run_worker=False)) as c:
        c.post("/v1/clock", json={"at": "2026-12-25T08:00:00+05:30"})
        fam = c.post("/v1/demo/seed").json()["id"]
        members = c.get(f"/v1/families/{fam}/dashboard").json()["members"]
        elder = next(m for m in members if m["role"] == "elder")
        me = next(m for m in members if m["role"] == "me")
        child = next((m for m in members if m["role"] == "child"), None)
        yield c, fam, elder, me, child


def reminders(c, fam):
    return [r for r in c.get(f"/v1/families/{fam}/reminders").json() if r["kind"] in ("pet", "plant")]


def test_demo_family_has_a_dog_and_plants_with_reminders(home):
    c, fam, elder, me, _ = home
    data = c.get(f"/v1/families/{fam}/pets").json()
    assert [p["name"] for p in data["pets"]] == ["Tommy"]
    assert {p["name"] for p in data["plants"]} == {"Tulsi", "Money plant", "Rose"}
    titles = {r["title"] for r in reminders(c, fam)}
    assert "Have you fed Tommy?" in titles and "Have you watered the Tulsi?" in titles
    assert "pets" in c.get(f"/v1/families/{fam}/dashboard").json()


def test_her_pet_reminders_are_calls_and_an_adults_are_notifications(home):
    c, fam, elder, me, _ = home
    rows = reminders(c, fam)
    fed = next(r for r in rows if r["title"] == "Have you fed Tommy?")
    rose = next(r for r in rows if r["title"] == "Have you watered the Rose?")
    assert fed["channel"] == "call" and fed["done_rule"] == "ack"
    assert rose["channel"] == "notification"


def test_a_pet_for_her_cannot_be_fed_outside_her_call_hours(home):
    c, fam, elder, me, _ = home
    r = c.post(f"/v1/families/{fam}/pets", json={"carer_id": elder["id"], "name": "Kitty", "species": "cat", "feed_times": ["07:00"]})
    assert r.status_code == 422 and "07:00" in r.json()["detail"]
    assert c.post(f"/v1/families/{fam}/pets", json={"carer_id": me["id"], "name": "Kitty", "species": "cat", "feed_times": ["07:00"]}).status_code == 201


def test_bad_times_and_children_are_refused(home):
    c, fam, elder, me, child = home
    assert c.post(f"/v1/families/{fam}/pets", json={"carer_id": me["id"], "name": "X", "feed_times": ["25:00"]}).status_code == 422
    assert c.post(f"/v1/families/{fam}/plants", json={"carer_id": me["id"], "name": "X", "water_every_days": 0}).status_code == 422
    if child:
        assert c.post(f"/v1/families/{fam}/plants", json={"carer_id": child["id"], "name": "Sunflower"}).status_code == 422


def test_a_vaccine_reminder_goes_to_an_adult(home):
    c, fam, elder, me, _ = home
    vaccine = next(r for r in reminders(c, fam) if r["title"] == "Tommy's vaccination is due")
    assert vaccine["reminded_member_id"] == me["id"] and vaccine["channel"] == "notification"


def test_editing_and_deleting_keeps_reminders_in_step(home):
    c, fam, elder, me, _ = home
    pet = c.post(f"/v1/families/{fam}/pets", json={"carer_id": me["id"], "name": "Bruno", "feed_times": ["08:00"], "walk_times": ["18:00"]}).json()
    assert {"Have you fed Bruno?", "Has Bruno been out for a walk?"} <= {r["title"] for r in reminders(c, fam)}
    c.put(f"/v1/families/{fam}/pets/{pet['id']}", json={"carer_id": me["id"], "name": "Bruno", "feed_times": ["08:00"], "walk_times": []})
    assert "Has Bruno been out for a walk?" not in {r["title"] for r in reminders(c, fam)}
    assert c.delete(f"/v1/families/{fam}/pets/{pet['id']}").status_code == 204
    assert not any("Bruno" in r["title"] for r in reminders(c, fam))


def test_another_familys_pet_is_out_of_reach(home):
    c, fam, elder, me, _ = home
    tommy = c.get(f"/v1/families/{fam}/pets").json()["pets"][0]
    other = c.post("/v1/demo/seed").json()["id"]
    assert c.delete(f"/v1/families/{other}/pets/{tommy['id']}").status_code == 404


def test_she_sees_her_tasks_today_and_ticks_one(home):
    c, fam, elder, me, _ = home
    token = elder["link_token"]
    tasks = c.get(f"/v1/link/{token}/pets").json()
    names = {(t["what"], t["name"]) for t in tasks}
    assert ("feed", "Tommy") in names and ("water", "Tulsi") in names and ("water", "Rose") not in names
    first = next(t for t in tasks if t["what"] == "feed")
    assert c.post(f"/v1/link/{token}/pets/done", json={"reminder_id": first["reminder_id"], "at": first["at"]}).json()["done"]
    again = next(t for t in c.get(f"/v1/link/{token}/pets").json() if t["reminder_id"] == first["reminder_id"] and t["at"] == first["at"])
    assert again["done"]


def test_she_cannot_tick_someone_elses_task_or_a_made_up_time(home):
    c, fam, elder, me, _ = home
    token = elder["link_token"]
    rose = next(t for t in c.get(f"/v1/families/{fam}/pets").json()["today"] if t["name"] == "Rose")
    assert c.post(f"/v1/link/{token}/pets/done", json={"reminder_id": rose["reminder_id"], "at": rose["at"]}).status_code == 404
    feed = next(t for t in c.get(f"/v1/link/{token}/pets").json() if t["what"] == "feed")
    assert c.post(f"/v1/link/{token}/pets/done", json={"reminder_id": feed["reminder_id"], "at": "2026-12-25T03:17:00+05:30"}).status_code == 404


def test_watering_every_three_days():
    rule = {"type": "daily", "times": ["10:00"], "every_days": 3, "starts_on": "2026-12-25"}
    days = [d.date() for d in sched.occurrences(rule, datetime(2026, 12, 25, tzinfo=IST), datetime(2027, 1, 5, tzinfo=IST))]
    assert days == [date(2026, 12, 25), date(2026, 12, 28), date(2026, 12, 31), date(2027, 1, 3)]


def test_every_days_needs_a_start():
    with pytest.raises(sched.ScheduleError):
        sched.validate({"type": "daily", "times": ["10:00"], "every_days": 3})


def test_money_plant_next_watering_is_shown(home):
    c, fam, *_ = home
    money = next(p for p in c.get(f"/v1/families/{fam}/pets").json()["plants"] if p["name"] == "Money plant")
    assert money["next_water"] == "2026-12-25" and money["water_every_days"] == 3
    c.post("/v1/clock", json={"at": "2026-12-26T08:00:00+05:30"})
    money = next(p for p in c.get(f"/v1/families/{fam}/pets").json()["plants"] if p["name"] == "Money plant")
    assert money["next_water"] == "2026-12-28"
