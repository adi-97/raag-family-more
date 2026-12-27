import base64
import json
from types import SimpleNamespace

import pytest

import sarvamai
from app import sarvam
from app.sarvam import (
    SarvamDecider, SarvamDocReader, SarvamExtractor, SarvamIdentifier, SarvamPlanner, SarvamRewriter,
    SarvamSetupReader, SarvamSpeaker, SarvamTranscriber, SarvamTranslator,
)

RETRY_OFF = {"max_retries": 0}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16


class FakeSDK:
    calls: list[tuple[str, dict]] = []

    def __init__(self, api_subscription_key=None, timeout=None):
        self.key, self.timeout = api_subscription_key, timeout
        self.chat = SimpleNamespace(completions=self.completions)
        self.speech_to_text = SimpleNamespace(transcribe=self.hit("transcribe", SimpleNamespace(transcript="hello")))
        self.text_to_speech = SimpleNamespace(
            convert=self.hit("convert", SimpleNamespace(audios=[base64.b64encode(b"wav").decode()]))
        )
        self.text = SimpleNamespace(
            translate=self.hit("translate", SimpleNamespace(translated_text="vanakkam")),
            identify_language=self.hit("identify", SimpleNamespace(language_code="ta-IN")),
        )
        self.decisions = SimpleNamespace(
            create=self.hit("decide", SimpleNamespace(answers={"q": SimpleNamespace(choice="a", confidence=0.9)}))
        )
        self.doc_ai = SimpleNamespace(
            extract=self.hit("extract_doc", SimpleNamespace(job_id="j1")),
            get_status=self.hit("status", SimpleNamespace(status="completed")),
            get_results=self.hit("results", SimpleNamespace(result={"a": 1}, annotations=None)),
        )

    def hit(self, name, result):
        def call(*args, **kwargs):
            FakeSDK.calls.append((name, kwargs))
            return result

        return call

    def completions(self, **kwargs):
        FakeSDK.calls.append(("completions", kwargs))
        function = SimpleNamespace(name=kwargs["tools"][0]["function"]["name"], arguments=self.arguments)
        message = SimpleNamespace(tool_calls=[SimpleNamespace(function=function)])
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")])

    arguments = "{}"


@pytest.fixture(autouse=True)
def fake_sdk(monkeypatch):
    FakeSDK.calls = []
    monkeypatch.setattr(sarvamai, "SarvamAI", FakeSDK)
    return FakeSDK


def tool(name):
    return {"type": "function", "function": {"name": name, "parameters": {"type": "object", "properties": {}}}}


def assert_no_retry():
    assert FakeSDK.calls
    for name, kwargs in FakeSDK.calls:
        assert kwargs.get("request_options") == RETRY_OFF, name


def test_planner_required_tool_call():
    planner = SarvamPlanner("k")
    assert planner.model == sarvam.PLANNER_MODEL
    assert planner.client._target.timeout == sarvam.TIMEOUT_SECONDS
    FakeSDK.arguments = "{}"
    planner.plan("sys", "hi", [tool("say")])
    (_, kwargs), = FakeSDK.calls
    assert kwargs["tool_choice"] == "required"
    assert kwargs["reasoning_effort"] == "low"
    assert kwargs["max_tokens"] == 1200
    assert kwargs["messages"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]
    assert_no_retry()


def test_extractor_setup_reader_and_rewriter(monkeypatch):
    monkeypatch.setattr(FakeSDK, "arguments", json.dumps({"card": " a card "}))
    SarvamExtractor("k").extract("sys", "hi", [tool("extract")])
    assert SarvamSetupReader("k").read("sys", "hi", tool("setup")) == {"card": " a card "}
    assert SarvamRewriter("k").rewrite("memory", "ta-IN") == "a card"
    assert [kwargs["max_tokens"] for _, kwargs in FakeSDK.calls] == [500, 1200, 1600]
    assert_no_retry()


def test_no_tool_call_is_recorded(monkeypatch):
    seen = []
    monkeypatch.setattr(sarvam, "record", lambda *args, **fields: seen.append(args))
    monkeypatch.setattr(FakeSDK, "arguments", "not json")
    assert SarvamSetupReader("k").read("sys", "hi", tool("setup")) is None
    assert SarvamRewriter("k").rewrite("memory", "ta-IN") is None
    assert [args[1:3] for args in seen] == [("setup", "no_tool_call"), ("kid_card", "empty")]


def test_speech_and_documents():
    assert SarvamTranscriber("k").transcribe(b"RIFF....WAVE", "ta-IN") == "hello"
    assert SarvamTranscriber("k").transcribe_native(b"RIFF....WAVE", "ta-IN") == "hello"
    assert SarvamSpeaker("k").speak("hi", "ta-IN") == b"wav"
    reader = SarvamDocReader("k")
    assert reader.start(PNG, "image/png", "a.png", "{}") == "j1"
    assert reader.poll("j1")[0] == "completed"
    assert_no_retry()
    assert {name for name, _ in FakeSDK.calls} >= {"transcribe", "convert", "extract_doc", "status", "results"}


def test_translator_decider_identifier_and_caches():
    translator = SarvamTranslator("k")
    assert translator.translate("hello", "en-IN", "ta-IN") == "vanakkam"
    assert translator.translate("hello", "en-IN", "ta-IN") == "vanakkam"
    assert SarvamDecider("k").decide("state", {"q": {}}) == {"q": ("a", 0.9)}
    identifier = SarvamIdentifier("k")
    assert identifier.identify("vanakkam") == "ta-IN"
    assert identifier.identify("vanakkam") == "ta-IN"
    assert [name for name, _ in FakeSDK.calls].count("translate") == 1
    assert [name for name, _ in FakeSDK.calls].count("identify") == 1
    assert_no_retry()


def test_default_timeouts_and_models():
    assert SarvamTranscriber("k").client._target.timeout == sarvam.TIMEOUT_SECONDS * 2
    assert SarvamSetupReader("k").client._target.timeout == sarvam.TIMEOUT_SECONDS * 2
    assert SarvamDocReader("k").client._target.timeout == sarvam.TIMEOUT_SECONDS * 3
    assert SarvamDecider("k").client._target.timeout == 3
    assert SarvamIdentifier("k").client._target.timeout == 3
    assert SarvamDecider("k").model == "sarvam-prism"
    assert SarvamSpeaker("k").model == sarvam.TTS_MODEL
    assert SarvamTranslator("k", timeout=2).client._target.timeout == 2


def test_caller_cannot_override_retry_setting():
    client = sarvam._NoRetry(FakeSDK())
    client.text.translate(input="x", request_options={"max_retries": 5})
    assert_no_retry()


def test_adapters_do_not_pass_retry_options_themselves():
    source = open(sarvam.__file__, encoding="utf-8").read()
    assert source.count("request_options") == 1
