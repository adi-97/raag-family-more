import sys
import time
from datetime import datetime
from pathlib import Path

from app import sarvam
from app.model_log import recent, work_slip

REPORT = Path(__file__).resolve().parent.parent / "reports" / "sarvam-check.txt"
SAID = "என் மகளிடம் பேசணும்"


def run(name: str, step):
    start = time.perf_counter()
    try:
        detail = step()
        ok = bool(detail)
    except Exception as error:
        detail, ok = f"{type(error).__name__}: {error}", False
    return name, ok, round((time.perf_counter() - start) * 1000), str(detail)[:70]


def main() -> int:
    sarvam.configure()
    key = sarvam.os.environ.get("SARVAM_API_KEY", "")
    if not key:
        print("SARVAM_API_KEY is not set in backend/.env")
        return 1
    speaker, transcriber = sarvam.SarvamSpeaker(key), sarvam.SarvamTranscriber(key)
    planner, translator = sarvam.SarvamPlanner(key), sarvam.SarvamTranslator(key)
    audio: dict[str, bytes | None] = {}

    def speak():
        audio["wav"] = speaker.speak(SAID, "ta-IN")
        return f"{len(audio['wav'] or b'')} bytes of Tamil speech"

    def hear():
        return transcriber.transcribe(audio["wav"], "ta-IN") if audio.get("wav") else None

    def plan():
        tools = [{"type": "function", "function": {"name": "call_family", "description": "Phone her daughter Priya.", "parameters": {"type": "object", "properties": {"her_words": {"type": "string"}}, "required": ["her_words"]}}}]
        call = planner.plan("You help an elderly Tamil woman call her family. Use exactly one tool.", SAID, tools)
        return f"{call.name} {call.args}" if call else None

    def translate():
        return translator.translate("சின்ன வயசுல நாங்க ஆத்துல நீச்சல் அடிப்போம்", "ta-IN", "en-IN")

    with work_slip():
        rows = [
            run(f"{sarvam.TTS_MODEL} (Bulbul speaks)", speak),
            run(f"{sarvam.STT_MODEL} (Saaras listens)", hear),
            run(f"{sarvam.PLANNER_MODEL} (understands, picks a tool)", plan),
            run(f"{sarvam.TRANSLATE_MODEL} (Tamil to English)", translate),
        ]
    width = max(len(r[0]) for r in rows)
    lines = [f"Raag Sarvam check  {datetime.now():%Y-%m-%d %H:%M}", ""]
    lines += [f"{'OK ' if ok else 'FAIL'} {name.ljust(width)}  {ms:>6} ms  {detail}" for name, ok, ms, detail in rows]
    passed = sum(r[1] for r in rows)
    lines += ["", f"{passed}/{len(rows)} Sarvam products answered", f"calls timed: {len(recent())}"]
    text = "\n".join(lines)
    print(text)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(text + "\n", encoding="utf-8")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
