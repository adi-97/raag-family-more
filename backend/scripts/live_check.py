import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import sarvam
from app.services import documents, intake

SAMPLE_PDF = ROOT.parent / "web" / "samples" / "prescription-sample.pdf"
DEFAULT_CAP = "20"
DOC_POLLS = 8
DOC_WAIT_SECONDS = 3
SAID = "இன்னைக்கு BP 150/95, காலை மாத்திரை எடுத்துட்டேன்"
PLAN = [
    ("Bulbul v4", "bulbul:v4-flash", 1, "Speaks one Tamil line"),
    ("Saaras v4", "saaras:v4", 1, "Hears Bulbul's audio back, codemix mode"),
    ("Sarvam Prism", "sarvam-prism", 1, "Picks who 'Priya-ku phone pannu' means"),
    ("Language ID", "text.identify_language", 1, "Identifies a Tanglish line"),
    ("Sarvam-105B tools", "sarvam-105b", 1, "Picks one tool for a call request"),
    ("Sarvam-105B extraction", "sarvam-105b", 1, "Reads a BP reading and a dose from Tamil"),
    ("Sarvam Translate", "sarvam-translate:v1", 1, "English to Tamil"),
    ("Document AI", "sarvam-doc-ai", 3, f"Reads the sample prescription: start, status (1 to {DOC_POLLS}), results"),
]
CALL_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "call_family",
            "description": "Phone one family member now",
            "parameters": {"type": "object", "properties": {"name": {"type": "string", "enum": ["Priya", "Rahul"]}}, "required": ["name"]},
        },
    }
]


def estimate(skip_doc: bool) -> tuple[int, int]:
    rows = [row for row in PLAN if not (skip_doc and row[0] == "Document AI")]
    low = sum(row[2] for row in rows)
    return low, low + (0 if skip_doc else DOC_POLLS - 1)


def show_plan(skip_doc: bool) -> None:
    print("Raag live check: one call to each Sarvam product the app uses.\n")
    for name, model, calls, what in PLAN:
        if skip_doc and name == "Document AI":
            continue
        print(f"  {name:<24}{model:<24}{calls:>2} call{'s' if calls > 1 else ' '}  {what}")
    low, high = estimate(skip_doc)
    print(f"\nEstimated Sarvam calls: {low}" + (f" (up to {high} if Document AI is slow)" if high > low else ""))


def check_speak(key, state):
    audio = sarvam.SarvamSpeaker(key).speak("வணக்கம் அம்மா, மாத்திரை எடுத்தீங்களா?", "ta-IN")
    state["audio"] = audio
    return audio, f"{len(audio or b'')} bytes of audio"


def check_hear(key, state):
    text = sarvam.SarvamTranscriber(key).transcribe(state["audio"], "ta-IN")
    return text, repr(text)


def check_prism(key, state):
    answers = sarvam.SarvamDecider(key).decide(
        'An elderly person said: "Priya-ku phone pannu". Her family: Priya (daughter); Rahul (son-in-law).',
        {"who": {"type": "choice", "criteria": {"priya": "Priya, her daughter", "rahul": "Rahul, her son-in-law", "none": "no one"}}},
    )
    return answers, repr(answers)


def check_identify(key, state):
    found = sarvam.SarvamIdentifier(key).identify("Amma romba nalla irukkanga, naalaikku varen")
    return found, repr(found)


def check_tools(key, state):
    call = sarvam.SarvamPlanner(key).plan("You help an elderly woman call her family. Pick exactly one tool.", "Rahul ko phone lagao", CALL_TOOL)
    return call, repr(call)


def check_extract(key, state):
    result = sarvam.SarvamExtractor(key).extract(
        "Extract care data from what the elder said. Quote her exact words in every item.", SAID, intake.extractor_tools()
    )
    return result, repr(getattr(result, "proposals", result))[:200]


def check_translate(key, state):
    text = sarvam.SarvamTranslator(key).translate("Arjun says: Paati, medicine time! Love you!", "en-IN", "ta-IN")
    return text, repr(text)


def check_document(key, state):
    reader = sarvam.SarvamDocReader(key)
    job = reader.start(SAMPLE_PDF.read_bytes(), "application/pdf", SAMPLE_PDF.name, json.dumps(documents.SCHEMA))
    if not job:
        return None, "no job id"
    for _ in range(DOC_POLLS):
        time.sleep(DOC_WAIT_SECONDS)
        status, result, _ = reader.poll(job)
        if status in documents.STOP_STATES:
            ok = status in documents.DONE_STATES and result
            return ok, f"{status}: {json.dumps(result, ensure_ascii=False)[:200] if result else 'no result'}"
    return None, f"still {status} after {DOC_POLLS} checks"


CHECKS = [
    ("Bulbul v4", check_speak),
    ("Saaras v4", check_hear),
    ("Sarvam Prism", check_prism),
    ("Language ID", check_identify),
    ("Sarvam-105B tools", check_tools),
    ("Sarvam-105B extraction", check_extract),
    ("Sarvam Translate", check_translate),
    ("Document AI", check_document),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Call each Sarvam product once. Without --go it only prints the plan.")
    parser.add_argument("--go", action="store_true", help="make the live calls (spends Sarvam credits)")
    parser.add_argument("--skip-doc", action="store_true", help="leave out Document AI")
    args = parser.parse_args()
    show_plan(args.skip_doc)
    if not args.go:
        print("\nNothing was called. Run again with --go to make these calls.")
        return 0
    sarvam.load_env()
    key = os.environ.get("SARVAM_API_KEY", "")
    if not key:
        print("\nSARVAM_API_KEY is not set in backend/.env or the environment.")
        return 2
    os.environ.setdefault("SARVAM_DAILY_CAP", DEFAULT_CAP)
    print(f"\nCalling Sarvam (SARVAM_DAILY_CAP={os.environ['SARVAM_DAILY_CAP']}, no retries, stops at the first failure)\n")
    state: dict = {}
    for name, check in CHECKS:
        if args.skip_doc and name == "Document AI":
            continue
        started = time.monotonic()
        try:
            ok, detail = check(key, state)
        except Exception as error:
            ok, detail = None, f"{type(error).__name__}: {str(error)[:200]}"
        took = int((time.monotonic() - started) * 1000)
        print(f"  {'OK  ' if ok else 'FAIL'} {name:<24}{took:>6} ms  {detail}")
        if not ok:
            print("\nStopped at the first failure, as Raag never retries Sarvam. Nothing after it was called.")
            return 1
    print("\nEvery Sarvam product answered.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
