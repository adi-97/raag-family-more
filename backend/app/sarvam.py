import base64
import os
from pathlib import Path

from app.services.agent import NullPlanner, ToolCall, parse_call, set_planner
from app.services.hearing import NullSpeaker, NullTranscriber, set_speaker, set_transcriber
from app.services.intake import ExtractionResult, NullExtractor, parse_extraction, set_extractor

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
PLANNER_MODEL = "sarvam-105b"
STT_MODEL = "saaras:v4"
TTS_MODEL = "bulbul:v4-flash"
TTS_PACE = 0.85
TTS_VOICE = "chaitra_kn_conversation"
TIMEOUT_SECONDS = 8.0


def load_env(path: Path | None = None) -> None:
    paths = (path,) if path is not None else (ENV_FILE, ROOT_ENV_FILE)
    for env_path in paths:
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            cleaned = value.strip().strip("'\"")
            if name.strip() and not name.lstrip().startswith("#") and cleaned:
                os.environ.setdefault(name.strip(), cleaned)


class SarvamPlanner:
    def __init__(self, api_key: str, model: str = PLANNER_MODEL, timeout: float = TIMEOUT_SECONDS):
        from sarvamai import SarvamAI

        self.client = SarvamAI(api_subscription_key=api_key, timeout=timeout)
        self.model = model

    def plan(self, system: str, text: str, tools: list[dict]) -> ToolCall | None:
        response = self.client.chat.completions(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": text}],
            tools=tools,
            tool_choice="required",
            reasoning_effort="low",
            max_tokens=1200,
        )
        calls = response.choices[0].message.tool_calls or []
        return parse_call(calls[0].function.name, calls[0].function.arguments) if calls else None


class SarvamTranscriber:
    def __init__(self, api_key: str, model: str = STT_MODEL, timeout: float = TIMEOUT_SECONDS * 2):
        from sarvamai import SarvamAI

        self.client = SarvamAI(api_subscription_key=api_key, timeout=timeout)
        self.model = model

    def transcribe(self, audio: bytes, language: str) -> str | None:
        response = self.client.speech_to_text.transcribe(
            file=("speech.wav", audio, "audio/wav"),
            model=self.model,
            mode="codemix",
            language_code=language,
        )
        return response.transcript


class SarvamSpeaker:
    def __init__(self, api_key: str, model: str = TTS_MODEL, timeout: float = TIMEOUT_SECONDS):
        from sarvamai import SarvamAI

        self.client = SarvamAI(api_subscription_key=api_key, timeout=timeout)
        self.model = model

    def speak(self, text: str, language: str) -> bytes | None:
        response = self.client.text_to_speech.convert(
            text=text, language_code=language, model=self.model, speaker=TTS_VOICE, pace=TTS_PACE
        )
        return base64.b64decode(response.audios[0]) if response.audios else None


class SarvamExtractor:
    def __init__(self, api_key: str, model: str = PLANNER_MODEL, timeout: float = TIMEOUT_SECONDS):
        from sarvamai import SarvamAI

        self.client = SarvamAI(api_subscription_key=api_key, timeout=timeout)
        self.model = model

    def extract(self, system: str, text: str, tools: list[dict]) -> ExtractionResult | None:
        response = self.client.chat.completions(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": text}],
            tools=tools,
            tool_choice="required",
            reasoning_effort="low",
            max_tokens=500,
        )
        calls = response.choices[0].message.tool_calls or []
        return parse_extraction(calls[0].function.name, calls[0].function.arguments) if calls else None


def configure() -> bool:
    load_env()
    key = os.environ.get("SARVAM_API_KEY", "")
    enabled = bool(key) and os.environ.get("SARVAM_AGENT", "1") == "1"
    set_planner(SarvamPlanner(key) if enabled else NullPlanner())
    set_transcriber(SarvamTranscriber(key) if enabled else NullTranscriber())
    set_speaker(SarvamSpeaker(key) if enabled else NullSpeaker())
    set_extractor(SarvamExtractor(key) if enabled else NullExtractor())
    return enabled
