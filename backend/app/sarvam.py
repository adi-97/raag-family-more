import os
from pathlib import Path

from app.services.agent import NullPlanner, ToolCall, parse_call, set_planner
from app.services.hearing import NullTranscriber, set_transcriber

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
PLANNER_MODEL = "sarvam-105b"
STT_MODEL = "saaras:v4"
TIMEOUT_SECONDS = 8.0


def load_env(path: Path = ENV_FILE) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.strip() and not name.lstrip().startswith("#") and value.strip():
            os.environ.setdefault(name.strip(), value.strip())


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
            max_tokens=400,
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


def configure() -> bool:
    load_env()
    key = os.environ.get("SARVAM_API_KEY", "")
    enabled = bool(key) and os.environ.get("SARVAM_AGENT", "1") == "1"
    set_planner(SarvamPlanner(key) if enabled else NullPlanner())
    set_transcriber(SarvamTranscriber(key) if enabled else NullTranscriber())
    return enabled
