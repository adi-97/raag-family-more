from sqlalchemy import select

from app.models import Call, Postcard
from app.services import agent
from app.services.agent import ToolCall
from tests.test_agent import FakePlanner, client, home  # noqa: F401


def video_alerts(client, fam):
    return [a for a in client.get(f"/v1/families/{fam}/dashboard").json()["alerts"] if a["kind"] == "video_call"]


def ask_video(say, ids):
    agent.set_planner(FakePlanner(ToolCall("ask_video_call", {"her_words": "வீடியோ கால் பேசணும்", "member_id": ids["Priya"]})))
    return say("பசங்களோட வீடியோ கால் பேசணும்")


def test_she_asks_sarvam_for_a_video_call_and_the_family_is_told(client, home):
    say, ids = home
    r = ask_video(say, ids)
    assert "WhatsApp" not in r["reply"] and r["video"]["member_id"] == ids["Priya"]
    assert "action" not in r
    again = ask_video(say, ids)
    assert again["video"]["alert_id"] == r["video"]["alert_id"]


def test_a_video_request_needs_her_own_words(client, home):
    say, _ = home
    agent.set_planner(FakePlanner(ToolCall("ask_video_call", {"her_words": "video call now"})))
    assert "video" not in say("இன்னைக்கு மழை வருமா")


def _family(client, ids):
    for fam in range(1, 5):
        res = client.get(f"/v1/families/{fam}/dashboard")
        if res.status_code == 200 and any(m["id"] == ids["Priya"] for m in res.json()["members"]):
            return fam


def test_now_reply_reaches_her_in_her_language(client, home):
    say, ids = home
    alert = ask_video(say, ids)["video"]["alert_id"]
    fam = _family(client, ids)
    res = client.post(f"/v1/families/{fam}/alerts/{alert}/video-reply", json={"member_id": ids["Priya"]})
    assert res.status_code == 200 and "WhatsApp" in res.json()["text"] and "வீடியோ" in res.json()["text"]
    assert video_alerts(client, fam)[0]["handled_by"] == "Priya"
    session = client.app.state.factory()
    card = session.get(Postcard, res.json()["postcard_id"])
    assert card.kind == "video" and card.to_member_id != ids["Priya"]
    assert not session.scalars(select(Call).where(Call.purpose == "video_notice")).all()


def test_free_later_rings_her_a_few_minutes_before(client, home):
    say, ids = home
    alert = ask_video(say, ids)["video"]["alert_id"]
    fam = _family(client, ids)
    res = client.post(f"/v1/families/{fam}/alerts/{alert}/video-reply", json={"member_id": ids["Priya"], "at": "18:30"})
    assert "6:30 PM" in res.json()["text"]
    session = client.app.state.factory()
    notice = session.scalars(select(Call).where(Call.purpose == "video_notice")).one()
    assert notice.scheduled_for.strftime("%H:%M") == "12:55"


def test_a_child_cannot_answer_and_bad_times_are_refused(client, home):
    say, ids = home
    alert = ask_video(say, ids)["video"]["alert_id"]
    fam = _family(client, ids)
    assert client.post(f"/v1/families/{fam}/alerts/{alert}/video-reply", json={"member_id": ids["Arjun"]}).status_code == 422
    assert client.post(f"/v1/families/{fam}/alerts/{alert}/video-reply", json={"member_id": ids["Priya"], "at": "soon"}).status_code == 422
