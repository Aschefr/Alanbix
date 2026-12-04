"""Game sharing between the PCs of the LAN: the calls of Alanbix Pilote's relay (see app/lancommander_share.py).
Each one carries the report token Alanbix Pilote received with the player's session, as /lancommander/progress:
it names the player and the PC."""
import re

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import database, models
from .. import lancommander as lc
from .. import lancommander_share as share
from ..websockets import manager as ws_manager
from .lancommander import _enabled_config, _notify, _pilote_pcs, _pilote_tokens

router = APIRouter(prefix="/lancommander/share", tags=["LANCommander"])

GAME_ID = re.compile(r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$")


def _pilote(data: dict) -> tuple:
    """The player and the PC of this report token."""
    token = str(data.get("token") or "")
    user_id, pc = _pilote_tokens.get(token), _pilote_pcs.get(token)
    if not user_id or not pc:
        raise HTTPException(status_code=404, detail={"code": "pilote_token_unknown"})
    return user_id, pc


def _game(data: dict, db: Session) -> str:
    game = str(data.get("game") or "").lower()
    if not GAME_ID.match(game) or game not in {g.lancommander_id.lower() for g in lc.lan_games(db)}:
        raise HTTPException(status_code=404, detail={"code": "share_game_unknown"})
    return game


async def _changed() -> None:
    """The sharing PCs changed: every player's page counts them again."""
    await ws_manager.broadcast({"type": "lancommander_updated"})


@router.post("/source")
async def source(data: dict, background: BackgroundTasks, db: Session = Depends(database.get_db)):
    """The relay is about to hand the launcher a game: where from (a PC of the LAN with its ticket, or the server),
    the size, and the hash the archive must have. No hash yet: Alanbix computes it now, meanwhile the server."""
    config = _enabled_config(db)
    user_id, pc = _pilote(data)
    game = _game(data, db)
    token = await lc.service_token(db, config)
    known = (await lc.game_sizes(config["url"], token, [game])).get(game) or {}
    ref = share.reference(db, game, known.get("archive"))
    if not ref and known.get("archive"):
        account = db.query(models.LanCommanderAccount).filter(models.LanCommanderAccount.user_id == user_id).first()
        tokens = [token] + ([account.access_token] if account and account.access_token else [])
        background.add_task(share.compute_reference, config["url"], tokens, game, known["archive"])
    picked = share.pick_source(db, pc, game, ref, user_id)
    peer = None
    if picked["source"]:
        who = db.query(models.User.username).filter(models.User.id == picked["source_user"]).first()
        peer = {"name": who[0] if who else "?", "url": picked["url"], "ticket": picked["ticket"]}
    return {
        "transfer": picked["transfer"],
        "peer": peer,
        "sha256": ref["sha256"] if ref else None,
        "size": (ref or {}).get("size") or known.get("download") or None,
        "installed": known.get("installed") or None,
    }


@router.post("/ticket")
async def ticket(data: dict, db: Session = Depends(database.get_db)):
    """Asked by the relay that is to send its copy: may it, to whoever shows this ticket?"""
    _user_id, pc = _pilote(data)
    if not share.check_ticket(pc, str(data.get("ticket") or ""), str(data.get("game") or "").lower()):
        raise HTTPException(status_code=403, detail={"code": "share_ticket_refused"})
    return {"ok": True}


@router.post("/done")
async def done(data: dict, db: Session = Depends(database.get_db)):
    """A transfer ended, with the archive's hash right (ok) or not; reason: unreachable, mismatch, cancelled."""
    user_id, pc = _pilote(data)
    ended = share.finish(db, pc, str(data.get("transfer") or ""), bool(data.get("ok")), str(data.get("reason") or ""))
    if not ended:
        raise HTTPException(status_code=404, detail={"code": "share_transfer_unknown"})
    await _notify(db, user_id)
    if ended["source_user"] and data.get("ok"):
        await _notify(db, ended["source_user"])   # their "shared with" count
    if ended["holders_changed"]:
        await _changed()
    return {"ok": True}


@router.post("/state")
async def state(data: dict, db: Session = Depends(database.get_db)):
    """What this PC keeps and shares now ("url": where its relay serves copies, none when it does not), the copies
    it dropped and why, and the room on its games disk."""
    user_id, pc = _pilote(data)
    changed = share.set_state(db, pc, user_id, data)
    await _notify(db, user_id)
    if changed:
        await _changed()
    return {"ok": True}
