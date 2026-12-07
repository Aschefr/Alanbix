"""Web Push: notifications that reach a browser with the page closed (HTTPS only, e.g. behind a tunnel).

The server signs with its own VAPID key (made on first use, kept next to the database), so no
account or relay of ours is needed. The message is encrypted for the browser (RFC 8291): the push
service of the browser (Google, Mozilla, Apple, Microsoft) only carries it.
Ported from Sesterix (app/services/web_push.py), with an allow-list of push services instead of a
private-address check: a player could otherwise make the server post to any address of the LAN.
"""
import asyncio
import base64
import json
import logging
import os
import struct
import threading
import time
from typing import Optional
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from . import database, models
from .clock import utcnow

logger = logging.getLogger(__name__)

KEYS_PATH = os.path.join(os.path.dirname(database.DB_PATH), "vapid_keys.json")
# The `sub` claim must be a mailto: or https: address; Apple refuses made-up local ones
VAPID_SUBJECT = os.getenv("ALANBIX_VAPID_SUBJECT", "https://github.com/Aschefr/Alanbix")
# Push services of the browsers, the only hosts the server will post to
PUSH_HOSTS = ("fcm.googleapis.com", "android.googleapis.com", "push.services.mozilla.com",
              "push.apple.com", "notify.windows.com")
SEND_TIMEOUT = 10.0
MAX_FAILURES = 20

_keys_lock = threading.Lock()
_keys: Optional[tuple] = None
_tasks: set = set()  # running sends, kept so they are not collected before they finish
session_factory = database.SessionLocal


def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(data: str) -> bytes:
    data = (data or "").strip()
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _public_bytes(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def _load_keys() -> tuple:
    """(private key, public key in base64url), made once and kept in KEYS_PATH."""
    global _keys
    with _keys_lock:
        if _keys and _keys[2] == KEYS_PATH:
            return _keys[0], _keys[1]
        key = None
        if os.path.exists(KEYS_PATH):
            try:
                with open(KEYS_PATH, encoding="utf-8") as f:
                    private = int.from_bytes(b64url_decode(json.load(f)["private_key"]), "big")
                key = ec.derive_private_key(private, ec.SECP256R1())
            except Exception as e:
                logger.warning("[WebPush] unreadable VAPID keys, making new ones: %s", e)
        if key is None:
            key = ec.generate_private_key(ec.SECP256R1())
            os.makedirs(os.path.dirname(KEYS_PATH) or ".", exist_ok=True)
            with open(KEYS_PATH, "w", encoding="utf-8") as f:
                json.dump({"private_key": b64url_encode(key.private_numbers().private_value.to_bytes(32, "big")),
                           "public_key": b64url_encode(_public_bytes(key))}, f)
            if os.name != "nt":
                try:
                    os.chmod(KEYS_PATH, 0o600)
                except OSError:
                    pass
        _keys = (key, b64url_encode(_public_bytes(key)), KEYS_PATH)
        return _keys[0], _keys[1]


def public_key() -> str:
    return _load_keys()[1]


def vapid_header(endpoint: str) -> str:
    """Authorization header: a JWT signed ES256 for the push service (RFC 8292)."""
    key, pub = _load_keys()
    url = urlparse(endpoint)
    header = b64url_encode(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = {"aud": f"{url.scheme}://{url.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": VAPID_SUBJECT}
    payload = b64url_encode(json.dumps(claims, separators=(",", ":")).encode())
    r, s = utils.decode_dss_signature(key.sign(f"{header}.{payload}".encode(), ec.ECDSA(hashes.SHA256())))
    return f"vapid t={header}.{payload}.{b64url_encode(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}, k={pub}"


def check_subscription(endpoint: str, p256dh: str, auth: str) -> None:
    """Raises ValueError unless the endpoint is a known push service and the keys are well formed."""
    url = urlparse((endpoint or "").strip())
    host = (url.hostname or "").lower()
    if url.scheme != "https" or len(endpoint) > 2048 or not any(host == h or host.endswith("." + h) for h in PUSH_HOSTS):
        raise ValueError("unknown push service")
    try:
        raw = b64url_decode(p256dh)
        if len(raw) != 65 or raw[0] != 4:
            raise ValueError
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)
        if len(b64url_decode(auth)) != 16:
            raise ValueError
    except Exception:
        raise ValueError("bad subscription keys")


def encrypt(plaintext: bytes, p256dh: str, auth: str) -> bytes:
    """Content-Encoding aes128gcm, RFC 8291 / RFC 8188."""
    ua_public = b64url_decode(p256dh)
    ephemeral = ec.generate_private_key(ec.SECP256R1())
    as_public = _public_bytes(ephemeral)
    shared = ephemeral.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public))
    ikm = HKDF(hashes.SHA256(), 32, b64url_decode(auth), b"WebPush: info\x00" + ua_public + as_public).derive(shared)
    salt = os.urandom(16)
    cek = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(ikm)
    return salt + struct.pack(">IB", 4096, len(as_public)) + as_public + AESGCM(cek).encrypt(nonce, plaintext + b"\x02", None)


# Same rules as shouldNotify() in frontend/src/lib/push.ts and the Android service
def _category_allowed(category: str, prefs: dict) -> bool:
    cats = prefs.get("categories") or {}
    if category in ("match_ready", "match_called", "score_dispute"):
        return cats.get("match_ready") is not False
    if category in ("private_message", "team_message", "ai_reply", "tournaments"):
        return cats.get(category) is not False
    if category == "public_mention":
        return cats.get("public_mention", "mentions") != "none"
    if category in ("admin_message", "announcement"):
        return cats.get("admin_message") is not False
    if category in ("tournament_closed", "tournament_started"):
        return cats.get("tournaments") is not False
    return True


def _quiet_now(prefs: dict, tz_offset: int, now_utc_minutes: int) -> bool:
    if not prefs.get("dnd_enabled"):
        return False

    def minutes(value: str, default: str) -> int:
        try:
            h, m = (value or default).split(":")
            return int(h) * 60 + int(m)
        except ValueError:
            h, m = default.split(":")
            return int(h) * 60 + int(m)

    local = (now_utc_minutes - (tz_offset or 0)) % 1440
    start, end = minutes(prefs.get("dnd_start"), "02:00"), minutes(prefs.get("dnd_end"), "09:00")
    return start <= local < end if start <= end else (local >= start or local < end)


def wanted(category: str, prefs: Optional[dict], tz_offset: int = 0, now_utc_minutes: Optional[int] = None) -> bool:
    """Whether this device asked for this kind of notification now."""
    prefs = prefs or {}
    if prefs.get("enabled") is False:
        return False
    if now_utc_minutes is None:
        now = utcnow()
        now_utc_minutes = now.hour * 60 + now.minute
    if _quiet_now(prefs, tz_offset, now_utc_minutes):
        bypass = (category in ("match_ready", "match_called", "score_dispute") and prefs.get("dnd_bypass_matches", True)) \
            or (category in ("admin_message", "announcement") and prefs.get("dnd_bypass_admin", True))
        if not bypass:
            return False
    return _category_allowed(category, prefs)


async def _post(client: httpx.AsyncClient, sub: dict, body: bytes, urgency: str) -> int:
    try:
        resp = await client.post(sub["endpoint"], content=encrypt(body, sub["p256dh"], sub["auth"]), headers={
            "Authorization": vapid_header(sub["endpoint"]), "Content-Encoding": "aes128gcm",
            "Content-Type": "application/octet-stream", "TTL": "43200", "Urgency": urgency})
        return resp.status_code
    except Exception as e:
        logger.debug("[WebPush] send failed: %s", e)
        return 0


async def _send_all(subs: list, payload: dict, urgency: str) -> None:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    async with httpx.AsyncClient(timeout=SEND_TIMEOUT) as client:
        results = await asyncio.gather(*(_post(client, s, body, urgency) for s in subs))
    db = session_factory()
    try:
        for sub, status in zip(subs, results):
            row = db.query(models.PushSubscription).filter(models.PushSubscription.id == sub["id"]).first()
            if not row:
                continue
            if 200 <= status < 300:
                row.failures, row.last_success_at = 0, utcnow()
            elif status in (404, 410):  # the browser dropped this subscription
                db.delete(row)
            else:
                row.failures = (row.failures or 0) + 1
                if row.failures >= MAX_FAILURES:
                    db.delete(row)
        db.commit()
    except Exception as e:
        logger.debug("[WebPush] could not record results: %s", e)
        db.rollback()
    finally:
        db.close()


def send_to_user(db, user_id: int, event: dict) -> None:
    """Queues the push event for the user's subscribed browsers; returns at once."""
    category = event.get("category") or "system"
    is_test = bool((event.get("data") or {}).get("is_test"))
    rows = db.query(models.PushSubscription).filter(models.PushSubscription.user_id == user_id).all()
    subs = [{"id": r.id, "endpoint": r.endpoint, "p256dh": r.p256dh, "auth": r.auth}
            for r in rows if is_test or wanted(category, r.prefs, r.tz_offset or 0)]
    if not subs:
        return
    payload = {k: event.get(k) for k in ("id", "category", "title", "body", "link")}
    urgency = "high" if category in ("match_ready", "match_called", "admin_message", "announcement") else "normal"
    task = asyncio.get_running_loop().create_task(_send_all(subs, payload, urgency))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def push_to_user(db, user_id: int, event: dict) -> None:
    """A 'push' event: to the user's open apps and background service (WebSocket), and to their browsers."""
    from .websockets import manager
    await manager.send_to_user(user_id, event)
    try:
        send_to_user(db, user_id, event)
    except Exception as e:
        logger.warning("[WebPush] not queued: %s", e)
