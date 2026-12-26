import pytest

from app import model_log, sarvam
from app.model_log import SarvamPaused, watched


class RateLimited(Exception):
    status_code = 429


@pytest.fixture(autouse=True)
def fresh_budget(monkeypatch):
    model_log.reset_budget()
    yield
    model_log.reset_budget()


def test_daily_cap_blocks_calls_after_the_limit(monkeypatch):
    monkeypatch.setenv("SARVAM_DAILY_CAP", "2")
    ran = []
    for _ in range(2):
        with watched("sarvam-105b", "plan"):
            ran.append(1)
    with pytest.raises(SarvamPaused):
        with watched("sarvam-105b", "plan"):
            ran.append(1)
    assert len(ran) == 2
    assert model_log.budget()["used"] == 2


def test_a_429_pauses_every_call_without_retrying():
    with pytest.raises(RateLimited):
        with watched("bulbul:v4-flash", "speak"):
            raise RateLimited("429 Too Many Requests")
    assert model_log.budget()["cooling_off_seconds"] > 0
    with pytest.raises(SarvamPaused):
        with watched("saaras:v4", "transcribe"):
            pass


def test_the_app_has_no_daily_cap_unless_development_sets_one(monkeypatch):
    monkeypatch.delenv("SARVAM_DAILY_CAP", raising=False)
    for _ in range(500):
        with watched("sarvam-105b", "plan"):
            pass
    assert model_log.budget()["cap"] is None


def test_other_errors_do_not_pause():
    with pytest.raises(ValueError):
        with watched("sarvam-105b", "plan"):
            raise ValueError("bad")
    with watched("sarvam-105b", "plan"):
        pass
    assert model_log.budget()["cooling_off_seconds"] == 0


def test_each_language_gets_a_known_bulbul_voice():
    from typing import get_args

    from sarvamai.types.text_to_speech_speaker import TextToSpeechSpeaker

    known = set(get_args(get_args(TextToSpeechSpeaker)[0]))
    for code in ("ta-IN", "en-IN", "hi-IN", "ml-IN", "bn-IN", "gu-IN", "kn-IN", "mr-IN", "od-IN", "pa-IN", "te-IN"):
        assert sarvam.voice_for(code) in known
    assert sarvam.voice_for("hi-IN") != sarvam.voice_for("kn-IN")


def test_sarvam_clients_never_let_the_sdk_retry():
    assert sarvam.NO_RETRY == {"max_retries": 0}
