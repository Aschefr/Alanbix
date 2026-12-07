"""Web Push: encryption, VAPID signature, subscriptions, filtering and sending (app/web_push.py)."""
import asyncio
import json
import struct
from unittest.mock import AsyncMock, patch

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app import models, web_push
from app.web_push import b64url_decode, b64url_encode
from sqlalchemy.orm import sessionmaker

FCM = "https://fcm.googleapis.com/fcm/send/abc123"


@pytest.fixture(autouse=True)
def vapid_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(web_push, "KEYS_PATH", str(tmp_path / "vapid_keys.json"))


@pytest.fixture()
def push_db(db_session, monkeypatch):
    """The sends record their results in the test database."""
    monkeypatch.setattr(web_push, "session_factory", sessionmaker(bind=db_session.get_bind()))
    return db_session


def browser_keys():
    """What a browser holds: its key pair and auth secret, and the p256dh/auth it hands out."""
    key = ec.generate_private_key(ec.SECP256R1())
    public = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    auth = b"0123456789abcdef"
    return key, b64url_encode(public), b64url_encode(auth)


def decrypt(body: bytes, key, p256dh: str, auth: str) -> bytes:
    """The browser side of RFC 8291, to check what the server sends."""
    salt, rs, idlen = body[:16], *struct.unpack(">IB", body[16:21])
    as_public, ciphertext = body[21:21 + idlen], body[21 + idlen:]
    shared = key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public))
    ikm = HKDF(hashes.SHA256(), 32, b64url_decode(auth), b"WebPush: info\x00" + b64url_decode(p256dh) + as_public).derive(shared)
    cek = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(ikm)
    plain = AESGCM(cek).decrypt(nonce, ciphertext, None)
    assert rs == 4096 and plain.endswith(b"\x02")
    return plain[:-1]


def test_payload_decrypts_on_the_browser_side():
    key, p256dh, auth = browser_keys()
    message = json.dumps({"title": "Match prêt", "body": "Contre Zorg"}).encode()
    assert decrypt(web_push.encrypt(message, p256dh, auth), key, p256dh, auth) == message


def test_vapid_header_is_signed_with_the_kept_key():
    header = web_push.vapid_header(FCM)
    token, k = header[len("vapid t="):].split(", k=")
    head, payload, sig = token.split(".")
    claims = json.loads(b64url_decode(payload))
    assert claims["aud"] == "https://fcm.googleapis.com" and claims["sub"].startswith(("https://", "mailto:"))
    assert k == web_push.public_key()  # same key on every call, kept in the file
    public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b64url_decode(k))
    raw = b64url_decode(sig)
    der = utils.encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    public.verify(der, f"{head}.{payload}".encode(), ec.ECDSA(hashes.SHA256()))


def test_keys_survive_a_restart():
    first = web_push.public_key()
    web_push._keys = None  # as after a restart
    assert web_push.public_key() == first


@pytest.mark.parametrize("endpoint", [
    "http://fcm.googleapis.com/fcm/send/x",       # not HTTPS
    "https://192.168.1.10/push",                  # an address of the LAN
    "https://fcm.googleapis.com.evil.example/x",  # look-alike host
    "https://localhost/push",
])
def test_subscribe_refuses_anything_but_a_push_service(client, endpoint):
    _, p256dh, auth = browser_keys()
    res = client.post("/web-push/subscribe", json={"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}})
    assert res.status_code == 400


def test_subscribe_refuses_bad_keys(client):
    res = client.post("/web-push/subscribe", json={"endpoint": FCM, "keys": {"p256dh": "abc", "auth": "def"}})
    assert res.status_code == 400


def test_subscribe_then_resubscribe_updates_one_row(client, db_session):
    _, p256dh, auth = browser_keys()
    sub = {"endpoint": FCM, "keys": {"p256dh": p256dh, "auth": auth}}
    assert client.post("/web-push/subscribe", json={**sub, "tz_offset": -60}).status_code == 200
    assert client.post("/web-push/subscribe", json={**sub, "prefs": {"enabled": False}}).status_code == 200
    rows = db_session.query(models.PushSubscription).all()
    assert len(rows) == 1 and rows[0].prefs == {"enabled": False}
    assert rows[0].user_id == db_session.query(models.User).filter_by(username="admin").first().id
    assert client.get("/web-push/key").json()["public_key"] == web_push.public_key()


def test_unsubscribe_only_removes_ones_own(client, db_session):
    other = db_session.query(models.User).filter_by(username="Player1").first()
    db_session.add(models.PushSubscription(user_id=other.id, endpoint=FCM, p256dh="x", auth="y"))
    db_session.commit()
    client.post("/web-push/unsubscribe", json={"endpoint": FCM})
    assert db_session.query(models.PushSubscription).count() == 1


def test_wanted_follows_the_device_settings():
    assert web_push.wanted("private_message", None)
    assert not web_push.wanted("private_message", {"enabled": False})
    assert not web_push.wanted("team_message", {"categories": {"team_message": False}})
    assert not web_push.wanted("public_mention", {"categories": {"public_mention": "none"}})
    assert not web_push.wanted("tournament_started", {"categories": {"tournaments": False}})
    quiet = {"dnd_enabled": True, "dnd_start": "23:00", "dnd_end": "08:00"}
    # 23:30 in Paris in winter (UTC+1, getTimezoneOffset() = -60) is 22:30 UTC
    assert not web_push.wanted("private_message", quiet, -60, 22 * 60 + 30)
    assert web_push.wanted("match_ready", quiet, -60, 22 * 60 + 30)  # matches wake up by default
    assert web_push.wanted("private_message", quiet, -60, 12 * 60)


def _subscribe(db, username, prefs=None):
    user = db.query(models.User).filter_by(username=username).first()
    _, p256dh, auth = browser_keys()
    db.add(models.PushSubscription(user_id=user.id, endpoint=f"{FCM}-{username}", p256dh=p256dh, auth=auth, prefs=prefs))
    db.commit()
    return user


async def _sent():
    await asyncio.gather(*list(web_push._tasks))


@pytest.mark.asyncio
async def test_notify_user_sends_to_the_browsers(push_db):
    db_session = push_db
    from app.routers.notifications import notify_user
    user = _subscribe(db_session, "Player1")
    _subscribe(db_session, "Player2")
    with patch.object(web_push, "_post", AsyncMock(return_value=201)) as post:
        await notify_user(db_session, user.id, "match_ready", "Match prêt", "Contre Zorg", link="/dashboard")
        await _sent()
    assert post.await_count == 1  # Player2 gets nothing
    sub = post.await_args.args[1]
    assert sub["endpoint"].endswith("Player1")
    payload = json.loads(post.await_args.args[2])
    assert payload["title"] == "Match prêt" and payload["link"] == "/dashboard" and payload["category"] == "match_ready"
    assert post.await_args.args[3] == "high"
    db_session.expire_all()
    assert db_session.query(models.PushSubscription).filter_by(user_id=user.id).first().last_success_at is not None


@pytest.mark.asyncio
async def test_gone_subscription_is_dropped_and_muted_category_skipped(push_db):
    db_session = push_db
    from app.routers.notifications import notify_user
    user = _subscribe(db_session, "Player1")
    muted = _subscribe(db_session, "Player3", prefs={"categories": {"tournaments": False}})
    with patch.object(web_push, "_post", AsyncMock(return_value=410)) as post:
        await notify_user(db_session, muted.id, "tournament_started", "Tournoi lancé", "")
        await notify_user(db_session, user.id, "system", "Info", "")
        await _sent()
    assert post.await_count == 1
    db_session.expire_all()
    assert db_session.query(models.PushSubscription).filter_by(user_id=user.id).count() == 0
    assert db_session.query(models.PushSubscription).filter_by(user_id=muted.id).count() == 1


@pytest.mark.asyncio
async def test_test_notification_ignores_the_settings(push_db):
    db_session = push_db
    from app.routers.notifications import notify_user
    user = _subscribe(db_session, "Player1", prefs={"enabled": False})
    with patch.object(web_push, "_post", AsyncMock(return_value=201)) as post:
        await notify_user(db_session, user.id, "system", "Test", "", data={"is_test": True})
        await _sent()
    assert post.await_count == 1
