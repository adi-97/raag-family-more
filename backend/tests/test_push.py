import base64
import json

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import select

from app.alerts import create_alert
from app.models import Alert, AlertLevel, PushSubscription
from app.services import push
from tests.conftest import ist

ENDPOINT = "https://fcm.googleapis.com/fcm/send/abc123"


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def raw_public(key):
    return key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


@pytest.fixture
def vapid(monkeypatch):
    key = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setenv("VAPID_PUBLIC_KEY", b64(raw_public(key)))
    monkeypatch.setenv("VAPID_PRIVATE_KEY", b64(key.private_numbers().private_value.to_bytes(32, "big")))
    return key


@pytest.fixture
def browser():
    key = ec.generate_private_key(ec.SECP256R1())
    secret = b"0123456789abcdef"
    return key, {"p256dh": b64(raw_public(key)), "auth": b64(secret)}, secret


@pytest.fixture
def sent(monkeypatch):
    out = []
    monkeypatch.setattr(push, "SENDER", lambda sub, payload: out.append((sub.endpoint, payload)) or 201)
    return out


def account(client, demo):
    fam, _ = demo
    reg = client.post("/v1/auth/register", json={"name": "Priya", "email": "priya@example.com", "password": "tulip-garden-77", "claim_family_id": fam}).json()
    return fam, {"Authorization": f"Bearer {reg['token']}"}


def test_push_is_off_without_keys(client, demo, monkeypatch):
    monkeypatch.delenv("VAPID_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
    fam, headers = account(client, demo)
    assert client.get("/v1/push/key").json() == {"key": None}
    body = {"endpoint": ENDPOINT, "keys": {"p256dh": "x" * 30, "auth": "y" * 10}}
    assert client.post("/v1/push/subscribe", json=body, headers=headers).status_code == 409


def test_subscribe_needs_sign_in_and_a_known_push_service(client, demo, vapid, browser):
    fam, headers = account(client, demo)
    body = {"endpoint": ENDPOINT, "keys": browser[1]}
    assert client.post("/v1/push/subscribe", json=body).status_code == 401
    evil = {**body, "endpoint": "https://127.0.0.1/steal"}
    assert client.post("/v1/push/subscribe", json=evil, headers=headers).status_code == 422
    assert client.post("/v1/push/subscribe", json={**body, "endpoint": "http://fcm.googleapis.com/x"}, headers=headers).status_code == 422
    assert client.post("/v1/push/subscribe", json=body, headers=headers).status_code == 201
    assert client.post("/v1/push/subscribe", json=body, headers=headers).status_code == 201
    assert client.post("/v1/push/unsubscribe", json={"endpoint": ENDPOINT}, headers=headers).status_code == 204


def test_an_urgent_alert_is_pushed_once_without_details(session, family, vapid, sent, browser):
    from app.models import FamilyMembership, UserAccount

    user = UserAccount(email="p@example.com", name="Priya", password_hash="x", language="ta-IN")
    session.add(user)
    session.flush()
    session.add(FamilyMembership(family_id=family["family"].id, user_id=user.id, member_id=family["priya"].id, role="owner"))
    push.subscribe(session, user.id, ENDPOINT, browser[1]["p256dh"], browser[1]["auth"], ist(2026, 12, 25, 10))
    now = ist(2026, 12, 25, 10, 5)
    create_alert(session, family["family"].id, family["amma"].id, AlertLevel.URGENT, "emergency", "chest pain, BP 190", "e1", now)
    push.push_urgent(session, now)
    push.push_urgent(session, now)
    assert len(sent) == 1
    payload = sent[0][1]
    assert payload["title"] == push.URGENT["ta-IN"] and payload["url"] == "/family"
    assert "chest" not in json.dumps(payload) and "190" not in json.dumps(payload)


def test_a_gone_subscription_is_deleted(session, family, vapid, monkeypatch, browser):
    from app.models import FamilyMembership, UserAccount

    user = UserAccount(email="p@example.com", name="Priya", password_hash="x")
    session.add(user)
    session.flush()
    session.add(FamilyMembership(family_id=family["family"].id, user_id=user.id, role="owner"))
    push.subscribe(session, user.id, ENDPOINT, browser[1]["p256dh"], browser[1]["auth"], ist(2026, 12, 25, 10))
    monkeypatch.setattr(push, "SENDER", lambda sub, payload: 410)
    now = ist(2026, 12, 25, 10, 5)
    create_alert(session, family["family"].id, family["amma"].id, AlertLevel.URGENT, "emergency", "x", "e2", now)
    push.push_urgent(session, now)
    assert session.scalars(select(PushSubscription)).all() == []
    assert session.scalar(select(Alert)).pushed_at is not None


def test_deleting_the_account_removes_its_subscriptions(client, demo, vapid, browser):
    fam, headers = account(client, demo)
    client.post("/v1/push/subscribe", json={"endpoint": ENDPOINT, "keys": browser[1]}, headers=headers)
    assert client.delete("/v1/auth/me", headers=headers).status_code == 204
    factory = client.app.state.factory
    with factory() as s:
        assert s.scalars(select(PushSubscription)).all() == []


def test_the_payload_decrypts_with_the_browser_keys(browser):
    key, keys, secret = browser
    blob = push.encrypt(b'{"title":"hi"}', keys["p256dh"], keys["auth"])
    salt, rs, idlen = blob[:16], int.from_bytes(blob[16:20], "big"), blob[20]
    sender = blob[21 : 21 + idlen]
    assert rs == 4096 and idlen == 65
    shared = key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), sender))
    hk = lambda s, ikm, info, n: HKDF(algorithm=hashes.SHA256(), length=n, salt=s, info=info).derive(ikm)
    ikm = hk(secret, shared, b"WebPush: info\x00" + raw_public(key) + sender, 32)
    cek = hk(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = hk(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    assert AESGCM(cek).decrypt(nonce, blob[21 + idlen :], None) == b'{"title":"hi"}\x02'


def test_the_vapid_token_verifies_with_the_public_key(vapid):
    header = push.vapid_header(ENDPOINT, now=1_800_000_000)
    token = header.split("t=")[1].split(",")[0]
    head, claims, sig = token.split(".")
    raw = unb64(sig)
    der = encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    vapid.public_key().verify(der, f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
    assert json.loads(unb64(claims))["aud"] == "https://fcm.googleapis.com"
