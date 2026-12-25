import pytest
from sqlalchemy import select

from app import scheduler
from app.alerts import is_handled
from app.calls.registry import CallResult, ToolCall
from app.calls.service import new_call, record_call_result
from app.models import (
    Alert,
    AlertLevel,
    Call,
    CallStatus,
    EventStatus,
    MemberStatus,
    Notification,
    ReminderEvent,
)
from app.services.safety import detect, mask_secrets
from tests.conftest import add_reminder, ist


CHECK_IN = dict(kind="check_in", title="Daily check-in", schedule={"type": "daily", "times": ["18:30"]})


def run_call(session, call, now, replies=None, tools=None, transcript=None):
    call.status = CallStatus.IN_PROGRESS
    session.commit()
    result = CallResult("answered", replies or {}, tools or [], transcript)
    return record_call_result(session, call.id, result, now)


def spoken(session, fam, text, now=None, purpose="reminders"):
    now = now or ist(2026, 12, 25, 10)
    call = new_call(session, fam["amma"], purpose, now)
    run_call(session, call, now, transcript=text)
    return call


def alerts(session, kind):
    return list(session.scalars(select(Alert).where(Alert.kind == kind)))


def callbacks(session):
    return list(session.scalars(select(Call).where(Call.purpose == "emergency_callback")))


EMERGENCY_SPEECH = {
    "en": "I fell down in the bathroom, please help",
    "en_roman": "my chest pain is bad, ambulence",
    "hi": "मैं गिर गई हूँ, बचाओ",
    "hi_roman": "saans nahi aa rahi, madad karo",
    "ta": "எனக்கு நெஞ்சு வலி",
    "ta_roman": "nenju vali irukku udhavi",
    "ml": "ഞാൻ വീണു",
    "ml_roman": "swasam kittunnilla sahayikkane",
}


@pytest.mark.parametrize("text", EMERGENCY_SPEECH.values(), ids=EMERGENCY_SPEECH.keys())
def test_emergency_words_in_every_language_are_detected(text):
    assert "emergency" in detect([text])


@pytest.mark.parametrize(
    "text",
    ["The helper called me", "sari, thank you", "theek hai", "ശരി", "சரி நன்றி", "I took my tablet"],
)
def test_ordinary_replies_are_not_emergencies(text):
    assert detect([text]) == []


@pytest.mark.parametrize("text", ["I fell down, help", "मैं गिर गई हूँ", "நெஞ்சு வலி", "ഞാൻ വീണു"])
def test_emergency_raises_urgent_alert_and_plans_callback(session, family, text):
    now = ist(2026, 12, 25, 10)
    spoken(session, family, text, now)
    alert = alerts(session, "emergency")[0]
    assert alert.level == AlertLevel.URGENT
    assert "BP tablet (after breakfast)" in alert.text and "help is" not in alert.text.lower()
    callback = callbacks(session)[0]
    assert callback.scheduled_for == ist(2026, 12, 25, 10, 2)
    assert callback.context["alert_key"] == alert.dedupe_key


def test_callback_runs_in_quiet_hours_and_notifies_the_family(session, family):
    now = ist(2026, 12, 25, 21)
    spoken(session, family, "chest pain", now)
    scheduler.tick(session, ist(2026, 12, 25, 21, 3))
    callback = callbacks(session)[0]
    assert callback.status == CallStatus.QUEUED
    assert callback.script["items"][0]["prompt"] == "Are you safe? Did you reach someone?"
    run_call(session, callback, ist(2026, 12, 25, 21, 4), replies={0: "yes my neighbour came"})
    note = session.scalar(select(Notification).where(Notification.member_id == family["priya"].id))
    assert "neighbour came" in note.text


def test_callback_is_skipped_once_the_alert_is_handled(session, family):
    spoken(session, family, "chest pain", ist(2026, 12, 25, 10))
    alert = alerts(session, "emergency")[0]
    alert.handled_at = ist(2026, 12, 25, 10, 1)
    session.commit()
    assert is_handled(session, alert.dedupe_key)
    scheduler.tick(session, ist(2026, 12, 25, 10, 3))
    assert callbacks(session)[0].status == CallStatus.CANCELLED


def test_an_unanswered_callback_alerts_the_family_again(session, family):
    spoken(session, family, "chest pain", ist(2026, 12, 25, 10))
    scheduler.tick(session, ist(2026, 12, 25, 10, 3))
    callback = callbacks(session)[0]
    callback.status = CallStatus.IN_PROGRESS
    session.commit()
    record_call_result(session, callback.id, CallResult("no_answer"), ist(2026, 12, 25, 10, 4))
    assert alerts(session, "callback_missed")[0].level == AlertLevel.URGENT
    assert len(callbacks(session)) == 1


def test_an_emergency_during_the_callback_does_not_loop(session, family):
    spoken(session, family, "chest pain", ist(2026, 12, 25, 10))
    scheduler.tick(session, ist(2026, 12, 25, 10, 3))
    run_call(session, callbacks(session)[0], ist(2026, 12, 25, 10, 4), replies={0: "no, help me"})
    assert len(alerts(session, "emergency")) == 2
    assert len(callbacks(session)) == 1


def test_scam_story_raises_urgent_alert_with_steps(session, family):
    spoken(session, family, "A man said digital arrest, I must tell him the OTP")
    alert = alerts(session, "scam")[0]
    assert alert.level == AlertLevel.URGENT
    for step in ("1930", "cybercrime.gov.in", "Chakshu", "Sanchar Saathi"):
        assert step in alert.text


@pytest.mark.parametrize(
    "text",
    ["पेंशन बंद हो जाएगी, केवाईसी करो", "pension nirutha porangalam, kyc update", "പെൻഷൻ നിർത്തും, ഒടിപി പറയൂ", "send money to your grandson"],
)
def test_scam_patterns_in_every_language(text):
    assert "scam" in detect([text])


def test_mask_secrets_hides_otp_pin_card_and_long_numbers():
    assert mask_secrets("my otp is 482913") == "my otp is ••••"
    assert mask_secrets("PIN 1 2 3 4 ok") == "PIN •••• ok"
    assert mask_secrets("card 4111 1111 1111 1111") == "card ••••"
    assert mask_secrets("aadhaar 123456789012") == "aadhaar ••••"
    assert mask_secrets("shopping 2000 rupees, BP 138 by 88") == "shopping 2000 rupees, BP 138 by 88"


def test_otp_read_out_is_masked_in_every_stored_text(session, family):
    add_reminder(session, family, **CHECK_IN)
    scheduler.tick(session, ist(2026, 12, 25, 18, 30))
    call = session.scalar(select(Call).where(Call.status == CallStatus.QUEUED))
    event = session.scalar(select(ReminderEvent))
    run_call(
        session,
        call,
        ist(2026, 12, 25, 18, 35),
        replies={event.id: "he asked my otp, it is 482913"},
        tools=[ToolCall("flag_concern", {"text": "pin 9876 asked"}, event.id)],
        transcript="caller: otp? amma: 482913",
    )
    session.refresh(call)
    session.refresh(event)
    assert "482913" not in call.transcript and "••••" in call.transcript
    assert event.outcome_text == "he asked my otp, it is ••••"
    alert = alerts(session, "concern")[0]
    assert "9876" not in alert.text


@pytest.mark.parametrize(
    "text",
    ["please stop these calls", "फोन मत करो", "call pannadheenga", "vilikkaruthu", "don't call me again"],
)
def test_stop_phrases_in_every_language(text):
    assert "stop" in detect([text])


def test_stop_opts_out_and_later_reminder_calls_are_skipped(session, family):
    add_reminder(session, family, medicine_id=family["bp"].id)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    call = session.scalar(select(Call).where(Call.status == CallStatus.QUEUED))
    event = session.scalar(select(ReminderEvent))
    run_call(session, call, ist(2026, 12, 25, 9, 1), replies={event.id: "please stop these calls"})
    assert family["amma"].status == MemberStatus.OPTED_OUT
    alert = alerts(session, "stop")[0]
    assert alert.level == AlertLevel.ACTION
    assert alert.text.startswith("Amma asked to stop these calls. Only the family can restart them")
    scheduler.tick(session, ist(2026, 12, 26, 9))
    next_call = session.scalar(select(Call).where(Call.id != call.id).order_by(Call.id.desc()))
    assert next_call.status == CallStatus.CANCELLED
    assert session.scalars(select(ReminderEvent).order_by(ReminderEvent.id.desc())).first().status == EventStatus.SKIPPED


def test_medical_advice_request_asks_the_family_to_check_with_the_doctor(session, family):
    spoken(session, family, "should I take an extra tablet today?")
    alert = alerts(session, "medical_advice")[0]
    assert alert.level == AlertLevel.INFO and "doctor" in alert.text
    assert all(detect([t]) == ["medical_advice"] for t in ("ज्यादा गोली लूँ", "koodutal gulika kazhikkamo", "extra maathirai edukkalama"))


def test_every_script_carries_the_safety_block(session, family):
    add_reminder(session, family, medicine_id=family["bp"].id)
    scheduler.tick(session, ist(2026, 12, 25, 9))
    safety = session.scalar(select(Call)).script["safety"]
    assert safety["emergency_line"] == "Please call 112 now. Or call your neighbour."
    assert safety["emergency_repeat"] == 2
    assert "help is on the way" not in str(safety)
    assert "family_message" in safety["no_barge_in"] and "safety" in safety["no_barge_in"]
    assert {"repeat", "slower", "later", "stop", "call Priya"} <= set(safety["always_works"])
    assert "Priya" in safety["scam_line"]


@pytest.mark.parametrize("text", ["எனக்கு போர் அடிக்குது", "காபி குடித்தேன்", "मुझे बोरियत हो रही है", "എനിക്ക് ബോറടിക്കുന്നു"])
def test_indic_vowel_signs_do_not_make_false_alarms(text):
    assert detect([text]) == []


def test_tamil_arrest_word_still_counts_as_a_scam():
    assert "scam" in detect(["போலீஸ் கைது செய்வார்கள் என்றார்கள்"])
