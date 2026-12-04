"""
Game sharing between the PCs of the LAN (optional, through Alanbix Pilote).

While Alanbix Pilote installs games, the launcher downloads through a small relay on the same PC. The relay asks
Alanbix where to take the archive from: another PC of the LAN that keeps a copy of it, else the LANCommander
server. Alanbix is the tracker. A PC is the one Alanbix Pilote set up for a player (its link, LanCommanderPcLink): a
player may have two, each with its own report token, and both may share.
- it knows which PC keeps a verified copy of which game, and which of them are sharing right now (their
  Alanbix Pilote window is open with sharing ticked);
- it hands out at most MAX_UPLOADS transfers per PC at a time, never a PC that sent a bad copy, and never, to a PC
  that asks again for the same game, the PC its last try was taking it from (the launcher retries on its own
  before the failed try is reported);
- it computes once, from the server, the SHA-256 of each game's archive: a relay withholds the last part of a
  copy taken from a PC until its hash matches;
- a PC serves a copy only to whoever shows a ticket Alanbix handed out for it, short-lived and used once.

What is live (sharing PCs, transfers, tickets) stays in memory, like the rest of Alanbix Pilote's reports: a
restart only sends the next downloads to the server. What the player's page shows (where a game came from, the
copies a PC keeps, how often it sent them) is kept in the database.

To hand a game out from elsewhere (another route than the relay), choose with pick_source(db, None, game, ref):
it gives a sharing PC with a one-time ticket, or no source, and counts the transfer until finish() or TRANSFER_STALE.
"""
import asyncio
import hashlib
import logging
import re
import secrets
import time
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from . import lancommander as lc
from . import models
from .clock import utcnow

logger = logging.getLogger(__name__)

MAX_UPLOADS = 2
TICKET_TTL = 10 * 60
TRANSFER_STALE = 30 * 60   # a transfer never reported for this long no longer holds its sender's slot
DROP_REASONS = ("space", "freed", "cleaning")
LAN_URL = re.compile(r"^http://\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}$")
HASH_TIMEOUT = httpx.Timeout(30.0, read=120.0)

_online: dict[int, str] = {}        # PC -> address its relay serves copies on
_owners: dict[int, int] = {}        # PC -> its player (user id)
_transfers: dict[str, dict] = {}    # transfer id -> {pc, user, game, source, ticket, started}
_tickets: dict[str, str] = {}       # ticket -> transfer id
_refused: set[tuple[str, int]] = set()   # (game, PC): that PC sent a copy that did not match
_avoid: dict[tuple[int, str], set[int]] = {}   # (PC, game) -> PCs its earlier tries were taking it from
_references: dict[str, dict] = {}   # game -> {archive, sha256, size}, until written to the database
_hashing: set[str] = set()


def reset() -> None:
    """Forgets everything live (tests)."""
    for store in (_online, _owners, _transfers, _tickets, _avoid, _references):
        store.clear()
    _refused.clear()
    _hashing.clear()


# ------------------------------------------------------------------ the reference hash of an archive
def reference(db: Session, game: str, archive: Optional[str]) -> Optional[dict]:
    """The SHA-256 of the game's current archive, when Alanbix has computed it."""
    if not archive:
        return None
    found = _references.get(game)
    if found and found["archive"] == archive:
        row = db.query(models.LanCommanderArchiveHash).filter(models.LanCommanderArchiveHash.lc_game_id == game).first()
        if not row:
            row = models.LanCommanderArchiveHash(lc_game_id=game)
            db.add(row)
        row.archive_id, row.sha256, row.size, row.computed_at = archive, found["sha256"], found["size"], utcnow()
        db.commit()
        _references.pop(game, None)
    row = db.query(models.LanCommanderArchiveHash).filter(models.LanCommanderArchiveHash.lc_game_id == game).first()
    if row and row.archive_id == archive:
        return {"sha256": row.sha256, "size": row.size}
    return None


async def compute_reference(url: str, tokens: list, game: str, archive: str) -> None:
    """Reads the game's archive from LANCommander once and keeps its SHA-256. Runs after the answer that asked
    for it: meanwhile the PCs download from the server, which needs no check."""
    if game in _hashing:
        return
    _hashing.add(game)
    started = time.monotonic()
    try:
        for token in tokens:
            digest, size = hashlib.sha256(), 0
            try:
                async with lc._client() as client:
                    async with client.stream("GET", f"{url}/api/Games/{game}/Download", timeout=HASH_TIMEOUT,
                                             headers={"Authorization": f"Bearer {token}"}) as response:
                        if response.status_code != 200:
                            continue   # this account may not download it: the next one
                        async for chunk in response.aiter_bytes(4 << 20):
                            await asyncio.to_thread(digest.update, chunk)
                            size += len(chunk)
            except httpx.HTTPError as exc:
                logger.info("Archive of %s not read for its hash: %s", game, exc)
                return
            _references[game] = {"archive": archive, "sha256": digest.hexdigest(), "size": size}
            logger.info("Hash of the archive of %s computed in %.1f s", game, time.monotonic() - started)
            return
    finally:
        _hashing.discard(game)


# ------------------------------------------------------------------ who holds what
def _copy(db: Session, pc: int, user_id: int, game: str, create: bool = False) -> Optional[models.LanCommanderCopy]:
    row = db.query(models.LanCommanderCopy).filter(models.LanCommanderCopy.pc_link_id == pc,
                                                   models.LanCommanderCopy.user_id == user_id,
                                                   models.LanCommanderCopy.lc_game_id == game).first()
    if not row and create:
        row = models.LanCommanderCopy(user_id=user_id, pc_link_id=pc, lc_game_id=game, shared=False, uploads=0, dropped="")
        db.add(row)
    return row


def _live_transfers() -> dict:
    now = time.monotonic()
    for tid in [t for t, v in _transfers.items() if now - v["started"] > TRANSFER_STALE]:
        _tickets.pop(_transfers.pop(tid)["ticket"] or "", None)
    return _transfers


def _sending(pc: int) -> int:
    return sum(1 for t in _live_transfers().values() if t["source"] == pc)


def holders(db: Session, game: str, sha256: Optional[str] = None) -> list:
    """The PCs sharing a copy of this game right now (with the right hash, when it is known)."""
    rows = db.query(models.LanCommanderCopy).filter(models.LanCommanderCopy.lc_game_id == game,
                                                    models.LanCommanderCopy.shared == True)  # noqa: E712
    return [row for row in rows if row.pc_link_id in _online and (game, row.pc_link_id) not in _refused
            and (sha256 is None or row.sha256 == sha256)]


def pick_source(db: Session, pc: Optional[int], game: str, ref: Optional[dict], user_id: Optional[int] = None) -> dict:
    """Where this PC takes the archive from: a transfer, with a PC of the LAN (source, its player source_user,
    its address and a ticket), or the server (source None). pc None: asked for a download that is not a
    relay's, which then gets no memory of its earlier tries."""
    avoid = _avoid.setdefault((pc, game), set()) if pc else set()
    # The PCs its earlier tries (not reported yet) were taking it from: the launcher retried, so they failed
    if pc:
        avoid |= {t["source"] for t in _live_transfers().values() if t["pc"] == pc and t["game"] == game and t["source"]}
    source = None
    if ref:
        choices = [row for row in holders(db, game, ref["sha256"])
                   if row.pc_link_id != pc and row.pc_link_id not in avoid and _sending(row.pc_link_id) < MAX_UPLOADS]
        if choices:
            source = min(choices, key=lambda row: (_sending(row.pc_link_id), row.uploads or 0, secrets.randbits(8))).pc_link_id
    tid = secrets.token_urlsafe(12)
    ticket = secrets.token_urlsafe(24) if source else None
    _transfers[tid] = {"pc": pc, "user": user_id, "game": game, "source": source, "ticket": ticket, "started": time.monotonic()}
    if ticket:
        _tickets[ticket] = tid
    return {"transfer": tid, "source": source, "source_user": _owners.get(source) if source else None,
            "url": _online.get(source) if source else None, "ticket": ticket}


def check_ticket(pc: int, ticket: str, game: str) -> bool:
    """Asked by the PC that is to send a copy: the ticket was handed out for this copy, from this PC. Used once."""
    tid = _tickets.get(ticket)
    transfer = _live_transfers().get(tid) if tid else None
    if not transfer or transfer["source"] != pc or transfer["game"] != game:
        return False
    if time.monotonic() - transfer["started"] > TICKET_TTL:
        return False
    _tickets.pop(ticket, None)
    return True


def finish(db: Session, pc: Optional[int], tid: str, ok: bool, reason: str) -> Optional[dict]:
    """A transfer ended. Returns {game, source, source_user, holders_changed} or None when it is not one of this
    PC's. The copy the receiving PC now has is written down only for a relay's transfer (pc given)."""
    transfer = _transfers.get(tid)
    if not transfer or transfer["pc"] != pc:
        return None
    _transfers.pop(tid)
    _tickets.pop(transfer["ticket"] or "", None)
    game, source = transfer["game"], transfer["source"]
    changed = False
    if source and not ok:
        if reason == "unreachable":
            changed = _online.pop(source, None) is not None   # gone from the LAN, or its window closed
        else:
            # The copy did not match, or the launcher let it go (its own zip check found a damaged entry)
            _refused.add((game, source))
            changed = True
    source_user = _owners.get(source) if source else None
    if ok:
        _avoid.pop((pc, game), None)
        if pc:
            row = _copy(db, pc, transfer["user"], game, create=True)
            row.source_user_id, row.via, row.updated_at = source_user, "lan" if source else "server", utcnow()
        if source and source_user:
            sender = _copy(db, source, source_user, game, create=True)
            sender.uploads = (sender.uploads or 0) + 1
        db.commit()
    return {"game": game, "source": source, "source_user": source_user, "holders_changed": changed}


def set_state(db: Session, pc: int, user_id: int, data: dict) -> bool:
    """What this PC's Alanbix Pilote keeps and shares now, and the room on its games disk.
    Returns whether the set of sharing PCs changed (every player's page then shows new counts)."""
    url = str(data.get("url") or "")
    was = _online.get(pc)
    _owners[pc] = user_id
    if url and LAN_URL.match(url):
        _online[pc] = url
    else:
        _online.pop(pc, None)
    changed = was != _online.get(pc)
    for item in data.get("copies") or []:
        game = str((item or {}).get("game") or "").lower()
        sha = str(item.get("sha256") or "").lower()
        if not re.fullmatch(r"[0-9a-f-]{36}", game) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            continue
        row = _copy(db, pc, user_id, game, create=True)
        changed |= not row.shared
        row.shared, row.sha256, row.dropped, row.updated_at = True, sha, "", utcnow()
        row.size = int(item.get("size") or 0) or row.size
    for item in data.get("dropped") or []:
        game = str((item or {}).get("game") or "").lower()
        row = _copy(db, pc, user_id, game)
        if row:
            changed |= bool(row.shared)
            row.shared, row.updated_at = False, utcnow()
            row.dropped = item.get("reason") if item.get("reason") in DROP_REASONS else "freed"
    disk = data.get("disk") or {}
    if isinstance(disk, dict) and disk.get("total"):
        account = db.query(models.LanCommanderAccount).filter(models.LanCommanderAccount.user_id == user_id).first()
        if account:
            account.disk_total, account.disk_free = int(disk["total"]), int(disk.get("free") or 0)
            account.disk_at = utcnow()
    db.commit()
    return changed


# ------------------------------------------------------------------ what the player's page shows
def page_view(db: Session, user_id: int) -> dict:
    """Per game: where this player's copy came from and what they share; how many PCs share it right now.
    A player with two PCs sees them as one: the latest install says where from, sharing and sends add up."""
    users = {}
    copies = {}
    rows = db.query(models.LanCommanderCopy).filter(models.LanCommanderCopy.user_id == user_id) \
        .order_by(models.LanCommanderCopy.updated_at)
    for row in rows:
        source_name = None
        if row.source_user_id:
            if row.source_user_id not in users:
                found = db.query(models.User.username).filter(models.User.id == row.source_user_id).first()
                users[row.source_user_id] = found[0] if found else "?"
            source_name = users[row.source_user_id]
        copy = copies.setdefault(row.lc_game_id, {"via": "", "source": None, "shared": False, "size": 0, "uploads": 0, "dropped": ""})
        if row.via:
            copy["via"], copy["source"] = row.via, source_name
        copy["shared"] = copy["shared"] or bool(row.shared)
        copy["size"] = row.size or copy["size"]
        copy["uploads"] += row.uploads or 0
        copy["dropped"] = "" if copy["shared"] else row.dropped or copy["dropped"]
    counts: dict = {}
    for row in db.query(models.LanCommanderCopy).filter(models.LanCommanderCopy.shared == True):  # noqa: E712
        if row.pc_link_id in _online and row.user_id != user_id and (row.lc_game_id, row.pc_link_id) not in _refused:
            counts[row.lc_game_id] = counts.get(row.lc_game_id, 0) + 1
    return {"copies": copies, "holders": counts,
            "sharing": any(owner == user_id for pc, owner in _owners.items() if pc in _online)}
