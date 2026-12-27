import base64
import json
import os
import secrets
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.languages import BN, EN, GU, HI, KN, ML, MR, OD, PA, TA, TE
from app.models import Alert, AlertLevel, FamilyMembership, PushSubscription, UserAccount
from app.scheduler import register_periodic

PUSH_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", ".push.apple.com", ".notify.windows.com")
RECENT = timedelta(days=1)
GONE = (404, 410)
RECORD = 4096

URGENT = {
    EN: "Raag: someone in the family needs you now.",
    HI: "राग: परिवार में किसी को अभी आपकी ज़रूरत है।",
    BN: "রাগ: পরিবারের কারও এখনই আপনাকে দরকার।",
    GU: "રાગ: પરિવારમાં કોઈને અત્યારે તમારી જરૂર છે.",
    KN: "ರಾಗ: ಕುಟುಂಬದಲ್ಲಿ ಯಾರಿಗೋ ಈಗ ನಿಮ್ಮ ಅಗತ್ಯವಿದೆ.",
    ML: "രാഗ്: കുടുംബത്തിൽ ഒരാൾക്ക് ഇപ്പോൾ നിങ്ങളെ ആവശ്യമുണ്ട്.",
    MR: "राग: कुटुंबातील कोणाला तरी आत्ता तुमची गरज आहे.",
    OD: "ରାଗ: ପରିବାରରେ କାହାକୁ ଏବେ ଆପଣଙ୍କ ଦରକାର।",
    PA: "ਰਾਗ: ਪਰਿਵਾਰ ਵਿੱਚ ਕਿਸੇ ਨੂੰ ਹੁਣੇ ਤੁਹਾਡੀ ਲੋੜ ਹੈ।",
    TA: "ராக்: குடும்பத்தில் ஒருவருக்கு இப்போது நீங்கள் தேவை.",
    TE: "రాగ్: కుటుంబంలో ఒకరికి ఇప్పుడు మీ అవసరం ఉంది.",
}
OPEN = {
    EN: "Open Raag to see what happened.",
    HI: "क्या हुआ, देखने के लिए राग खोलें।",
    BN: "কী হয়েছে দেখতে রাগ খুলুন।",
    GU: "શું થયું તે જોવા રાગ ખોલો.",
    KN: "ಏನಾಯಿತು ಎಂದು ನೋಡಲು ರಾಗ ತೆರೆಯಿರಿ.",
    ML: "എന്ത് സംഭവിച്ചു എന്നറിയാൻ രാഗ് തുറക്കൂ.",
    MR: "काय झाले ते पाहण्यासाठी राग उघडा.",
    OD: "କଣ ହେଲା ଦେଖିବାକୁ ରାଗ ଖୋଲନ୍ତୁ।",
    PA: "ਕੀ ਹੋਇਆ ਵੇਖਣ ਲਈ ਰਾਗ ਖੋਲ੍ਹੋ।",
    TA: "என்ன நடந்தது என்று பார்க்க ராக்-ஐத் திறக்கவும்.",
    TE: "ఏమి జరిగిందో చూడటానికి రాగ్ తెరవండి.",
}

WEEK_TITLE = {
    EN: "Raag: your week with the family",
    HI: "राग: परिवार के साथ आपका हफ़्ता",
    BN: "রাগ: পরিবারের সঙ্গে আপনার সপ্তাহ",
    GU: "રાગ: પરિવાર સાથે તમારું અઠવાડિયું",
    KN: "ರಾಗ: ಕುಟುಂಬದೊಂದಿಗೆ ನಿಮ್ಮ ವಾರ",
    ML: "രാഗ്: കുടുംബത്തോടൊപ്പം നിങ്ങളുടെ ആഴ്ച",
    MR: "राग: कुटुंबासोबत तुमचा आठवडा",
    OD: "ରାଗ: ପରିବାର ସହ ଆପଣଙ୍କ ସପ୍ତାହ",
    PA: "ਰਾਗ: ਪਰਿਵਾਰ ਨਾਲ ਤੁਹਾਡਾ ਹਫ਼ਤਾ",
    TA: "ராக்: குடும்பத்துடன் உங்கள் வாரம்",
    TE: "రాగ్: కుటుంబంతో మీ వారం",
}
WEEK_BODY = {
    EN: "See how she was this week.",
    HI: "देखें इस हफ़्ते वे कैसी रहीं।",
    BN: "দেখুন এই সপ্তাহে উনি কেমন ছিলেন।",
    GU: "જુઓ આ અઠવાડિયે તેઓ કેવાં રહ્યાં.",
    KN: "ಈ ವಾರ ಅವರು ಹೇಗಿದ್ದರು ನೋಡಿ.",
    ML: "ഈ ആഴ്ച അമ്മ എങ്ങനെയായിരുന്നു എന്ന് കാണൂ.",
    MR: "या आठवड्यात त्या कशा होत्या ते पाहा.",
    OD: "ଏହି ସପ୍ତାହ ସେ କେମିତି ଥିଲେ ଦେଖନ୍ତୁ।",
    PA: "ਵੇਖੋ ਇਸ ਹਫ਼ਤੇ ਉਹ ਕਿਵੇਂ ਰਹੇ।",
    TA: "இந்த வாரம் அவர் எப்படி இருந்தார் என்று பாருங்கள்.",
    TE: "ఈ వారం వారు ఎలా ఉన్నారో చూడండి.",
}


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def public_key() -> str | None:
    return os.environ.get("VAPID_PUBLIC_KEY") or None


def enabled() -> bool:
    return bool(public_key() and os.environ.get("VAPID_PRIVATE_KEY"))


def allowed_endpoint(endpoint: str) -> bool:
    parts = urlsplit(endpoint)
    host = parts.hostname or ""
    return parts.scheme == "https" and any(host == h or (h.startswith(".") and host.endswith(h)) for h in PUSH_HOSTS)


def _signing_key() -> ec.EllipticCurvePrivateKey:
    return ec.derive_private_key(int.from_bytes(_unb64(os.environ["VAPID_PRIVATE_KEY"]), "big"), ec.SECP256R1())


def vapid_header(endpoint: str, now: float | None = None) -> str:
    parts = urlsplit(endpoint)
    claims = {"aud": f"{parts.scheme}://{parts.netloc}", "exp": int((now or time.time()) + 12 * 3600), "sub": os.environ.get("VAPID_SUBJECT", "mailto:admin@localhost")}
    signing_input = f"{_b64(json.dumps({'typ': 'JWT', 'alg': 'ES256'}).encode())}.{_b64(json.dumps(claims).encode())}"
    r, s = decode_dss_signature(_signing_key().sign(signing_input.encode(), ec.ECDSA(hashes.SHA256())))
    token = f"{signing_input}.{_b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"
    return f"vapid t={token}, k={public_key()}"


def _hkdf(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(ikm)


def encrypt(payload: bytes, p256dh: str, auth: str, salt: bytes | None = None, server_key: ec.EllipticCurvePrivateKey | None = None) -> bytes:
    receiver = _unb64(p256dh)
    server_key = server_key or ec.generate_private_key(ec.SECP256R1())
    sender = server_key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    shared = server_key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), receiver))
    ikm = _hkdf(_unb64(auth), shared, b"WebPush: info\x00" + receiver + sender, 32)
    salt = salt or secrets.token_bytes(16)
    key = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    body = AESGCM(key).encrypt(nonce, payload + b"\x02", None)
    return salt + RECORD.to_bytes(4, "big") + bytes([len(sender)]) + sender + body


def send(sub: PushSubscription, payload: dict) -> int | None:
    request = urllib.request.Request(
        sub.endpoint,
        data=encrypt(json.dumps(payload).encode(), sub.p256dh, sub.auth),
        method="POST",
        headers={
            "Authorization": vapid_header(sub.endpoint),
            "Content-Encoding": "aes128gcm",
            "Content-Type": "application/octet-stream",
            "TTL": "86400",
            "Urgency": "high",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


SENDER = send


def subscribe(session: Session, user_id: int, endpoint: str, p256dh: str, auth: str, now: datetime) -> PushSubscription:
    sub = session.scalar(select(PushSubscription).where(PushSubscription.endpoint == endpoint))
    if sub is None:
        sub = PushSubscription(endpoint=endpoint, created_at=now, user_id=user_id, p256dh=p256dh, auth=auth)
        session.add(sub)
    sub.user_id, sub.p256dh, sub.auth = user_id, p256dh, auth
    session.flush()
    return sub


def unsubscribe(session: Session, user_id: int, endpoint: str) -> None:
    session.execute(delete(PushSubscription).where(PushSubscription.user_id == user_id, PushSubscription.endpoint == endpoint))


def push_to_family(session: Session, family_id: int, texts: tuple[dict, dict], url: str = "/family") -> int:
    rows = session.execute(
        select(PushSubscription, UserAccount.language)
        .join(UserAccount, UserAccount.id == PushSubscription.user_id)
        .join(FamilyMembership, FamilyMembership.user_id == PushSubscription.user_id)
        .where(FamilyMembership.family_id == family_id)
    ).all()
    return push_rows(session, rows, texts, url)


def push_rows(session: Session, rows, texts: tuple[dict, dict], url: str) -> int:
    title, body = texts
    sent = 0
    for sub, language in rows:
        status = SENDER(sub, {"title": title.get(language, title[EN]), "body": body.get(language, body[EN]), "url": url})
        if status in GONE:
            session.delete(sub)
        elif status is not None and status < 300:
            sent += 1
    session.flush()
    return sent


def push_urgent(session: Session, now: datetime) -> None:
    if not enabled():
        return
    alerts = session.scalars(
        select(Alert).where(Alert.level == AlertLevel.URGENT, Alert.handled_at.is_(None), Alert.pushed_at.is_(None), Alert.created_at >= now - RECENT)
    ).all()
    for alert in alerts:
        alert.pushed_at = now
        session.flush()
        push_to_family(session, alert.family_id, (URGENT, OPEN))


def register() -> None:
    register_periodic(push_urgent)
