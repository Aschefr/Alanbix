"""
Downloads started from the LANCommander client itself, taken from a PC of the LAN (optional, off by default).

The organiser puts a frontal (Caddy) before LANCommander and gives its address to Alanbix: the launchers set up by
Alanbix Pilote then talk to the frontal. It passes everything to LANCommander as it comes, but asks Alanbix first
about each game download (Caddy's forward_auth). Alanbix answers:
- 2xx: go on to LANCommander (nobody shares the game, the frontal is off, the caller has no LANCommander session,
  or this PC already tried a PC of the LAN for this game a moment ago);
- 302 to a PC of the LAN that shares a verified copy of the current archive, with a one-use ticket in the address
  (the launcher does not send its session to another address). Its sender counts it until it says it is done.

Learnt on the bench (2.2.1 launcher): a PC that does not answer makes the launcher give up at once and still
report the install as done, so the PC is checked first (1 s); a transfer cut halfway makes the launcher retry
through the frontal's address, so a second try from the same PC for the same game goes to the server.
No hash check on this path: only the launcher's own check of the zip entries. That is why it is a level of its own
(share_mode "full"), off by default, that the organiser turns on knowingly.

To be removed when LANCommander shares games between its clients itself (its issue #150, planned for 2.3): the
frontal then has no use, and Alanbix Pilote's relay (the "verified" level) is to be looked at again.
"""
import asyncio
import re
import secrets
import time
from typing import Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from . import lancommander as lc
from . import lancommander_share as share

DOWNLOAD = re.compile(r"^/api/Games/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})/Download/?(?:\?.*)?$")
PROBE_HEADER = "X-Alanbix-Probe"
PROBE_UUID = "00000000-0000-0000-0000-000000000000"
RETRY_WINDOW = 10 * 60
PEER_CHECK = 1.0
TRIES = 3          # PCs of the LAN checked, at most, before the server

_tried: dict[tuple[str, str], tuple[float, str]] = {}   # (client address, game) -> (when, transfer id)
_probes: dict[str, bool] = {}                           # one-shot self-check token -> seen by /check


def reset() -> None:
    _tried.clear()
    _probes.clear()


def begin_probe() -> str:
    """Register a one-shot token used by lancommander_check to verify that the frontal calls Alanbix."""
    token = secrets.token_urlsafe(18)
    _probes[token] = False
    return token


def record_probe(token: str) -> bool:
    """Mark a live probe token as received by /lancommander/frontal/check."""
    if not token or token not in _probes:
        return False
    _probes[token] = True
    return True


def end_probe(token: str) -> bool:
    """Close an active probe and return whether /lancommander/frontal/check received it."""
    return bool(_probes.pop(token, False))


async def _answers(url: str) -> bool:
    """A PC that does not answer would make the launcher give up at once: check it does first."""
    where = urlparse(url)
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(where.hostname, where.port or 80), PEER_CHECK)
    except (OSError, asyncio.TimeoutError):
        return False
    writer.close()
    return True


async def where_from(db: Session, config: dict, method: str, uri: str, client: str, authorization: str,
                     background=None) -> Optional[str]:
    """The address to send this download to, or None for LANCommander itself."""
    found = DOWNLOAD.match(uri or "")
    if (not found or method.upper() != "GET" or config.get("share_mode") != "full" or not config.get("frontal_url")
            or not lc.is_enabled(config)):
        return None
    game = found.group(1).lower()
    token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    if not token:
        return None
    try:
        await lc.profile(config["url"], token)   # a LANCommander session: what the server itself asks for
        service = await lc.service_token(db, config)
        archive = ((await lc.game_sizes(config["url"], service, [game])).get(game) or {}).get("archive")
    except lc.LanCommanderError:
        return None
    ref = share.reference(db, game, archive)
    if not ref:
        if archive and background is not None:
            background.add_task(share.compute_reference, config["url"], [service], game, archive)
        return None

    now = time.monotonic()
    key = (client, game)
    earlier = _tried.pop(key, None)
    if earlier and now - earlier[0] < RETRY_WINDOW:
        # The launcher tries again through the frontal: the PC it was sent to failed it
        transfer = share._transfers.pop(earlier[1], None)
        if transfer:
            share._tickets.pop(transfer["ticket"] or "", None)
        return None

    choices = [row for row in share.holders(db, game, ref["sha256"])
               if urlparse(share._online.get(row.user_id, "")).hostname != client
               and share._sending(row.user_id) < share.MAX_UPLOADS]
    choices.sort(key=lambda row: (share._sending(row.user_id), row.uploads or 0, secrets.randbits(8)))
    for row in choices[:TRIES]:
        url = share._online.get(row.user_id)
        if not url:
            continue
        if not await _answers(url):
            share._online.pop(row.user_id, None)   # gone from the LAN, or its window closed: until it says otherwise
            continue
        tid, ticket = secrets.token_urlsafe(12), secrets.token_urlsafe(24)
        share._transfers[tid] = {"user": None, "game": game, "source": row.user_id, "ticket": ticket,
                                 "started": time.monotonic(), "client": client}
        share._tickets[ticket] = tid
        _tried[key] = (now, tid)
        return f"{url}/archives/{game}?ticket={ticket}"
    return None


def sent(db: Session, user_id: int, ticket: str, ok: bool) -> bool:
    """The PC that sent a copy to a launcher sent by the frontal says it is done: its slot is free again."""
    for tid, transfer in list(share._transfers.items()):
        if transfer["ticket"] == ticket and transfer["source"] == user_id and transfer["user"] is None:
            share._transfers.pop(tid)
            if ok:
                # Sent whole: the next download of this game by that PC is a new one, not a retry after a cut
                for key in [k for k, (_, t) in _tried.items() if t == tid]:
                    _tried.pop(key)
                sender = share._copy(db, user_id, transfer["game"], create=True)
                sender.uploads = (sender.uploads or 0) + 1
                db.commit()
            return True
    return False


def caddyfile(lancommander_url: str, alanbix_url: str, listen: str = ":1337") -> str:
    """What the organiser puts in Caddy: everything to LANCommander, game downloads asked to Alanbix first."""
    return (
        f"{listen} {{\n"
        "\t@download {\n"
        "\t\tmethod GET\n"
        "\t\tpath_regexp ^/api/Games/[0-9a-fA-F-]{36}/Download/?$\n"
        "\t}\n"
        f"\tforward_auth @download {alanbix_url} {{\n"
        "\t\turi /lancommander/frontal/check\n"
        "\t}\n"
        f"\treverse_proxy {lancommander_url}\n"
        "}\n"
    )
