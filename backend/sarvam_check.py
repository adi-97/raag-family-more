import os
from pathlib import Path

from sarvamai import SarvamAI


def api_key() -> str:
    env = Path(__file__).with_name(".env")
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() and value.strip():
                os.environ.setdefault(name.strip(), value.strip())
    key = os.environ.get("SARVAM_API_KEY", "")
    if not key:
        raise SystemExit("SARVAM_API_KEY is not set in backend/.env")
    return key


client = SarvamAI(api_subscription_key=api_key())
response = client.chat.completions(
    model="sarvam-105b-conversations",
    messages=[{"role": "user", "content": "Say hello to Amma in Tamil, in one short sentence."}],
)
print(response.choices[0].message.content)
