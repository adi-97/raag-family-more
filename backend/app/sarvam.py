import base64
import inspect
import json
import os
import re
from collections import OrderedDict
from pathlib import Path

from app.model_log import record, watched
from app.services.agent import NullCompanion, NullDecider, NullPlanner, ToolCall, parse_call, set_companion, set_decider, set_planner
from app.services.hearing import NullSpeaker, NullTranscriber, audio_kind, set_speaker, set_transcriber
from app.services.kids_corner import NullRewriter, set_rewriter
from app.services.intake import ExtractionResult, NullExtractor, parse_extraction, set_extractor
from app.services.documents import STOP_STATES, NullDocReader
from app.services.documents import set_reader as set_doc_reader
from app.services.setup_talk import NullReader, set_reader
from app.services.translation import NullIdentifier, NullTranslator, set_identifier, set_translator

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
PLANNER_MODEL = "sarvam-105b"
CHAT_MODEL = "sarvam-105b-conversations"
STT_MODEL = "saaras:v4"
TRANSLATE_MODEL = "sarvam-translate:v1"
TRANSLATE_CACHE = 256
TTS_MODEL = "bulbul:v4-flash"
DOC_MODEL = "sarvam-doc-ai"
TTS_PACE = 0.85
TTS_VOICE = "chaitra_kn_conversation"
TTS_VOICES = {
    "en-IN": "aparna_en_companion",
    "hi-IN": "roopa_hi_companion",
    "bn-IN": "roopa_bn_conversational",
    "gu-IN": "pooja_gu_conversational",
    "kn-IN": "chaitra_kn_conversation",
    "mr-IN": "ishita_mr_conversational",
    "pa-IN": "anand_pa_conversation",
    "te-IN": "kavitha_te_conversation",
}
NO_RETRY = {"max_retries": 0}
TIMEOUT_SECONDS = 8.0
CARD_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "write_card",
            "description": "The finished card for the child",
            "parameters": {"type": "object", "properties": {"card": {"type": "string"}}, "required": ["card"]},
        },
    }
]


def voice_for(language: str) -> str:
    return TTS_VOICES.get(language, TTS_VOICE)


def load_env(path: Path | None = None) -> None:
    paths = (path,) if path is not None else (ENV_FILE, ROOT_ENV_FILE)
    for env_path in paths:
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            cleaned = value.strip().strip("'\"")
            if name.strip() and not name.lstrip().startswith("#") and not name.strip().startswith(("DATABASE_URL", "PG", "POSTGRES")) and cleaned:
                os.environ.setdefault(name.strip(), cleaned)


class _NoRetry:
    def __init__(self, target):
        self._target = target

    def __getattr__(self, name):
        attr = getattr(self._target, name)
        if inspect.isroutine(attr):
            return lambda *args, **kwargs: attr(*args, **{**kwargs, "request_options": NO_RETRY})
        return _NoRetry(attr)


class _SarvamClient:
    DEFAULT_MODEL: str | None = None
    DEFAULT_TIMEOUT = TIMEOUT_SECONDS

    def __init__(self, api_key: str, model: str | None = None, timeout: float | None = None):
        self._key, self._timeout, self._client = api_key, self.DEFAULT_TIMEOUT if timeout is None else timeout, None
        self.model = model or self.DEFAULT_MODEL

    @property
    def client(self):
        if self._client is None:
            from sarvamai import SarvamAI

            self._client = _NoRetry(SarvamAI(api_subscription_key=self._key, timeout=self._timeout))
        return self._client

    @client.setter
    def client(self, value) -> None:
        self._client = value

    def _required_tool(self, op: str, system: str, text: str, tools: list[dict], max_tokens: int, **fields):
        with watched(self.model, op, said=text, **fields):
            response = self.client.chat.completions(
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": text}],
                tools=tools,
                tool_choice="required",
                reasoning_effort="low",
                max_tokens=max_tokens,
            )
        calls = response.choices[0].message.tool_calls or []
        return (calls[0].function if calls else None), response.choices[0].finish_reason


class SarvamPlanner(_SarvamClient):
    DEFAULT_MODEL = PLANNER_MODEL

    def plan(self, system: str, text: str, tools: list[dict]) -> ToolCall | None:
        function, finish = self._required_tool("plan", system, text, tools, 1200)
        call = parse_call(function.name, function.arguments) if function else None
        if call is None:
            record(self.model, "plan", "no_tool_call", said=text, finish=finish)
        return call


class SarvamCompanion(_SarvamClient):
    DEFAULT_MODEL = CHAT_MODEL

    def talk(self, system: str, messages: list[dict]) -> str | None:
        with watched(self.model, "talk", said=messages[-1]["content"] if messages else ""):
            response = self.client.chat.completions(
                model=self.model,
                messages=[{"role": "system", "content": system}, *messages],
                reasoning_effort="low",
                max_tokens=700,
            )
        choice = response.choices[0]
        content = (choice.message.content or "").strip()
        if not content or choice.finish_reason == "length":
            record(self.model, "talk", "empty" if not content else "cut_off", said=messages[-1]["content"] if messages else "", finish=choice.finish_reason)
            return None
        return content


class SarvamTranscriber(_SarvamClient):
    DEFAULT_MODEL = STT_MODEL
    DEFAULT_TIMEOUT = TIMEOUT_SECONDS * 2

    def transcribe(self, audio: bytes, language: str, mode: str = "codemix") -> str | None:
        mime, ext = audio_kind(audio) or ("audio/wav", "wav")
        with watched(self.model, "transcribe", language=language, audio_bytes=len(audio)):
            response = self.client.speech_to_text.transcribe(
                file=(f"speech.{ext}", audio, mime),
                model=self.model,
                mode=mode,
                language_code=language
            )
        if not (response.transcript or "").strip():
            record(self.model, "transcribe", "empty", language=language, audio_bytes=len(audio))
        return response.transcript

    def transcribe_native(self, audio: bytes, language: str) -> str | None:
        return self.transcribe(audio, language, "transcribe")


class SarvamSpeaker(_SarvamClient):
    DEFAULT_MODEL = TTS_MODEL

    def speak(self, text: str, language: str) -> bytes | None:
        with watched(self.model, "speak", language=language, text=text):
            response = self.client.text_to_speech.convert(
                text=text, language_code=language, model=self.model, speaker=voice_for(language), pace=TTS_PACE
            )
        if not response.audios:
            record(self.model, "speak", "empty", language=language, text=text)
        return base64.b64decode(response.audios[0]) if response.audios else None


class SarvamExtractor(_SarvamClient):
    DEFAULT_MODEL = PLANNER_MODEL

    def extract(self, system: str, text: str, tools: list[dict]) -> ExtractionResult | None:
        function, finish = self._required_tool("extract", system, text, tools, 500)
        result = parse_extraction(function.name, function.arguments) if function else None
        if result is None:
            record(self.model, "extract", "no_tool_call", said=text, finish=finish)
        return result


class SarvamSetupReader(_SarvamClient):
    DEFAULT_MODEL = PLANNER_MODEL
    DEFAULT_TIMEOUT = TIMEOUT_SECONDS * 2

    def read(self, system: str, text: str, tool: dict) -> dict | None:
        function, finish = self._required_tool("setup", system, text, [tool], 1200)
        try:
            args = json.loads(function.arguments or "{}") if function else None
        except ValueError:
            args = None
        if not isinstance(args, dict):
            record(self.model, "setup", "no_tool_call", said=text, finish=finish)
            return None
        return args


class SarvamDocReader(_SarvamClient):
    DEFAULT_TIMEOUT = TIMEOUT_SECONDS * 3

    def __init__(self, api_key: str, timeout: float = TIMEOUT_SECONDS * 3):
        super().__init__(api_key, None, timeout)

    def start(self, data: bytes, content_type: str, filename: str, schema: str) -> str | None:
        with watched(DOC_MODEL, "doc_extract"):
            job = self.client.doc_ai.extract(file=[(filename, data, content_type)], schema=schema, mode="basic")
        return job.job_id

    def poll(self, job_id: str) -> tuple[str, dict | None, dict | None]:
        with watched(DOC_MODEL, "doc_status"):
            status = self.client.doc_ai.get_status(job_id).status
        if status not in STOP_STATES:
            return status, None, None
        with watched(DOC_MODEL, "doc_results"):
            results = self.client.doc_ai.get_results(job_id)
        return status, getattr(results, "result", None), getattr(results, "annotations", None)


SCHEMA_LEAK = re.compile(r"""^\s*\{.*['"]enum['"]\s*:\s*\[\s*['"](.+?)['"]\s*[\],]""", re.S)


def unwrap_translation(text: str) -> str | None:
    if not text.lstrip().startswith("{"):
        return text
    leaked = SCHEMA_LEAK.match(text)
    return leaked.group(1).strip() if leaked else None


class SarvamTranslator(_SarvamClient):
    DEFAULT_MODEL = TRANSLATE_MODEL

    def __init__(self, api_key: str, model: str = TRANSLATE_MODEL, timeout: float = TIMEOUT_SECONDS):
        super().__init__(api_key, model, timeout)
        self.cache: OrderedDict[tuple[str, str, str], str] = OrderedDict()

    def translate(self, text: str, source: str, target: str) -> str | None:
        key = (text, source, target)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        try:
            with watched(self.model, "translate", said=text, source=source, target=target):
                response = self.client.text.translate(
                    input=text, source_language_code=source, target_language_code=target, model=self.model
                )
        except Exception:
            return None
        translated = unwrap_translation((response.translated_text or "").strip())
        if not translated:
            record(self.model, "translate", "empty", said=text, source=source, target=target)
            return None
        self.cache[key] = translated
        if len(self.cache) > TRANSLATE_CACHE:
            self.cache.popitem(last=False)
        return translated


class SarvamDecider(_SarvamClient):
    DEFAULT_MODEL = "sarvam-prism"
    DEFAULT_TIMEOUT = 3

    def decide(self, state: str, questions: dict) -> dict[str, tuple[str, float]] | None:
        try:
            with watched(self.model, "decide", said=state):
                response = self.client.decisions.create(
                    model=self.model, state=state, questions=questions
                )
        except Exception:
            return None
        return {key: (answer.choice, float(answer.confidence)) for key, answer in (response.answers or {}).items() if getattr(answer, "choice", None)}


class SarvamIdentifier(_SarvamClient):
    def __init__(self, api_key: str, timeout: float = 3):
        super().__init__(api_key, None, timeout)
        self.cache: OrderedDict[str, str | None] = OrderedDict()

    def identify(self, text: str) -> str | None:
        if text in self.cache:
            return self.cache[text]
        try:
            with watched("sarvam-lid", "identify", said=text):
                found = self.client.text.identify_language(
                    input=text[:500]
                ).language_code
        except Exception:
            return None
        self.cache[text] = found
        if len(self.cache) > TRANSLATE_CACHE:
            self.cache.popitem(last=False)
        return found


class SarvamRewriter(_SarvamClient):
    DEFAULT_MODEL = PLANNER_MODEL

    def rewrite(self, text: str, language: str) -> str | None:
        system = (
            f"Rewrite a grandmother's memory as a short, warm card for a child, in the language with code {language}. "
            "At most three short sentences, simple words, plain text only, keep every fact the same, add nothing new. "
            "Call write_card with the card."
        )
        function, finish = self._required_tool("kid_card", system, text, CARD_TOOL, 1600, language=language)
        try:
            content = str(json.loads(function.arguments).get("card", "")).strip() if function else ""
        except (ValueError, AttributeError):
            content = ""
        if not content:
            record(self.model, "kid_card", "empty", said=text, finish=finish)
        return content or None


def configure() -> bool:
    load_env()
    key = os.environ.get("SARVAM_API_KEY", "")
    enabled = bool(key) and os.environ.get("SARVAM_AGENT", "1") == "1"
    set_planner(SarvamPlanner(key) if enabled else NullPlanner())
    set_decider(SarvamDecider(key) if enabled else NullDecider())
    set_companion(SarvamCompanion(key) if enabled else NullCompanion())
    set_identifier(SarvamIdentifier(key) if enabled else NullIdentifier())
    set_transcriber(SarvamTranscriber(key) if enabled else NullTranscriber())
    set_speaker(SarvamSpeaker(key) if enabled else NullSpeaker())
    set_extractor(SarvamExtractor(key) if enabled else NullExtractor())
    set_translator(SarvamTranslator(key) if enabled else NullTranslator())
    set_rewriter(SarvamRewriter(key) if enabled else NullRewriter())
    set_reader(SarvamSetupReader(key) if enabled else NullReader())
    set_doc_reader(SarvamDocReader(key) if enabled else NullDocReader())
    return enabled
