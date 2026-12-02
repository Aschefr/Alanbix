"""LANCommander game servers for the matches: the organisers' board, the players' "join" links, and the
loop that gives and frees the servers by itself."""
import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import auth, database, models
from .. import lancommander as lc
from .. import lancommander_servers as servers
from .. import match_score_reader as score_reader
from ..visibility import visible_tournaments
from ..websockets import manager as ws_manager
from .notifications import localized_text, notify_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/lancommander", tags=["LANCommander"])

LOOP_EVERY = 10


def _enabled_config(db: Session) -> dict:
    config = lc.get_config(db)
    if not lc.is_enabled(config):
        raise HTTPException(status_code=404, detail="LANCommander link is off")
    return config


def _failure(exc: servers.ServerError) -> HTTPException:
    status = 502 if exc.code == "unreachable" else 422 if exc.code == "bad_address" else 409
    return HTTPException(status_code=status, detail={"code": f"lancommander_{exc.code}", "message": exc.detail})


async def _changed() -> None:
    await ws_manager.broadcast({"type": "lancommander_servers_updated"})


async def _announce(db: Session, row: models.LanCommanderMatchServer) -> None:
    """Tells the players of a match that its server runs."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
    match = servers.find_match(tournament, (row.section, row.round, row.number)) if tournament else None
    if not match or row.status != "running" or tournament.is_hidden:
        return
    where = row.name or (f"{row.host}:{row.port}" if row.port else row.host)   # a typed address has no name
    title, body, meta = localized_text(db, "notif_match_server_title", "notif_match_server_body",
                                       {"tournament": tournament.name or "", "server": where}, icon="🎮")
    for user_id in servers.match_facts(db, tournament, match)["user_ids"]:
        await notify_user(db, user_id, "match_ready", title, body, link="/dashboard",
                          data={**meta, "tournament_id": tournament.id, "server": where})


# ------------------------------------------------------------------ players
@router.get("/match-servers")
def match_servers(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """The servers matches are played on, with what a "join" link needs."""
    if not lc.is_enabled(lc.get_config(db)):
        return {"enabled": False, "servers": []}
    rows = db.query(models.LanCommanderMatchServer).order_by(models.LanCommanderMatchServer.id).all()
    # Players do not see the servers of a tournament hidden from them
    tournaments = db.query(models.Tournament) if user.is_admin else visible_tournaments(db)
    games = {t.id: (t.game.lancommander_id if t.game else None) for t in tournaments.filter(
        models.Tournament.id.in_([row.tournament_id for row in rows])).all()} if rows else {}
    # A failure's wording and LANCommander's own ids are the organisers' business
    hidden = () if user.is_admin else ("detail", "server_id")
    return {"enabled": True,
            "servers": [{**{k: v for k, v in servers.view(row).items() if k not in hidden},
                         "lancommander_id": games[row.tournament_id], "my_side": _my_side(db, row, user)}
                        for row in rows if row.tournament_id in games]}


def _my_side(db: Session, row: models.LanCommanderMatchServer, user: models.User):
    """Which side of the match's proposal this user plays on (None: not a player of it, or no proposal)."""
    if not row.proposal:
        return None
    tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
    match = servers.find_match(tournament, (row.section, row.round, row.number)) if tournament else None
    return servers.side_of(servers.match_slots(db, match), user.username) if match else None


# ------------------------------------------------------------------ administrators
@router.get("/servers")
async def board(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """For the organisers: each linked game with its LANCommander servers, the matches that have one and
    the ready matches that wait for one."""
    config = lc.get_config(db)
    if not lc.is_enabled(config):
        return {"enabled": False}
    games = db.query(models.Game).filter(models.Game.lancommander_id.isnot(None)).order_by(models.Game.name).all()
    # account: Alanbix's own on LANCommander, the one to make an administrator there
    # others: matches whose server is not in LANCommander's list (an address typed by hand, a server that went
    # away, or all of them while LANCommander does not answer)
    result = {"enabled": True, "error": None, "games": [], "waiting": [], "others": [],
              "account": (config.get("service") or {}).get("username") or lc.SERVICE_USERNAME,
              "score_readers": [{"id": key, "label": reader["label"]} for key, reader in score_reader.READERS.items()]}
    pool, states = [], {}
    try:
        pool = await servers.list_servers(db, config)
        states = await servers.server_statuses(db, config)
    except (servers.ServerError, lc.LanCommanderError) as exc:
        result["error"] = {"code": f"lancommander_{exc.code}", "message": exc.detail}
    every = db.query(models.LanCommanderMatchServer).order_by(models.LanCommanderMatchServer.id).all()
    rows = {row.lc_server_id: row for row in every if row.lc_server_id}
    tournaments = {t.id: t.name for t in db.query(models.Tournament).filter(
        models.Tournament.id.in_([row.tournament_id for row in every])).all()} if every else {}
    for game in games:
        mine = [s for s in pool if s["lc_game_id"] == game.lancommander_id.lower()]
        result["games"].append({
            "id": game.id, "name": game.name,
            "auto_server": bool(game.lancommander_auto_server), "commands": game.lancommander_commands or "",
            "score_reader": game.lancommander_score_reader or "",
            "servers": [{
                **s, "state": states.get(s["id"], "unknown"),
                "match": ({**servers.view(rows[s["id"]]), "tournament": tournaments.get(rows[s["id"]].tournament_id, "")}
                          if s["id"] in rows else None),
            } for s in mine],
        })
    listed = {s["id"] for s in pool}
    result["others"] = [{**servers.view(row), "tournament": tournaments.get(row.tournament_id, "")}
                        for row in every if row.lc_server_id not in listed]
    with_servers = {g["id"] for g in result["games"] if g["servers"]}
    for item in servers.waiting_matches(db):
        tournament, match = item["tournament"], item["match"]
        key = servers.match_key(match)
        result["waiting"].append({
            "tournament_id": tournament.id, "tournament": tournament.name, "game_id": tournament.game_id,
            "s": key[0], "r": key[1], "m": key[2], "label": servers.match_facts(db, tournament, match)["match"],
            # no LANCommander server for its game: only an address typed by hand can be given
            "has_servers": tournament.game_id in with_servers,
        })
    return result


@router.put("/games/{game_id}/servers")
async def game_servers_settings(game_id: int, data: dict, db: Session = Depends(database.get_db),
                                admin: models.User = Depends(auth.get_current_admin)):
    game = db.query(models.Game).filter(models.Game.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    if "auto_server" in data:
        game.lancommander_auto_server = bool(data["auto_server"])
    if "commands" in data:
        game.lancommander_commands = str(data["commands"] or "")[:4000] or None
    if "score_reader" in data:
        reader = str(data["score_reader"] or "")
        if reader and reader not in score_reader.READERS:
            raise HTTPException(status_code=422, detail="Unknown score reader")
        game.lancommander_score_reader = reader or None
    db.commit()
    await _changed()
    return {"id": game.id, "auto_server": bool(game.lancommander_auto_server), "commands": game.lancommander_commands or "",
            "score_reader": game.lancommander_score_reader or ""}


@router.post("/match-servers")
async def give_server(data: dict, db: Session = Depends(database.get_db),
                      admin: models.User = Depends(auth.get_current_admin)):
    """Gives a match a server of its game: a free one, the one named, or (address) one LANCommander does
    not run, whose host:port an organiser typed."""
    config = _enabled_config(db)
    tournament = db.query(models.Tournament).filter(models.Tournament.id == data.get("tournament_id")).first()
    try:
        key = (int(data.get("s")), int(data.get("r")), int(data.get("m")))
    except (TypeError, ValueError):
        key = None
    match = servers.find_match(tournament, key) if tournament and key else None
    if not match or tournament.status != "RUNNING":
        raise HTTPException(status_code=404, detail={"code": "lancommander_not_ready"})
    existing = servers.row_for(db, tournament.id, key)
    if existing:
        return servers.view(existing)   # asked twice: the same server, and the players are not told again
    try:
        if data.get("address"):
            row, given = await servers.give_address(db, tournament, match, data["address"])
        else:
            row, given = await servers.launch(db, config, tournament, match, str(data.get("server_id") or "") or None)
    except servers.ServerError as exc:
        raise _failure(exc)
    if given:
        await _announce(db, row)
    await _changed()
    return servers.view(row)


def _row(db: Session, row_id: int) -> models.LanCommanderMatchServer:
    row = db.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.id == row_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="No such match server")
    return row


@router.delete("/match-servers/{row_id}")
async def take_server_back(row_id: int, db: Session = Depends(database.get_db),
                           admin: models.User = Depends(auth.get_current_admin)):
    """Stops the server of a match and frees it."""
    config = _enabled_config(db)
    try:
        await servers.release(db, config, _row(db, row_id).id)
    except servers.ServerError as exc:
        await _changed()   # the row now says the stop failed
        raise _failure(exc)
    await _changed()
    return {"ok": True}


@router.post("/match-servers/{row_id}/commands")
async def send_commands_again(row_id: int, db: Session = Depends(database.get_db),
                              admin: models.User = Depends(auth.get_current_admin)):
    """Sends the game's commands to the match's server once more (a server that was not up yet, new commands)."""
    config = _enabled_config(db)
    try:
        row = await servers.resend_commands(db, config, _row(db, row_id).id)
    except servers.ServerError as exc:
        raise _failure(exc)
    await _changed()
    return servers.view(row)


@router.post("/match-servers/{row_id}/accept")
async def accept_proposed_score(row_id: int, db: Session = Depends(database.get_db),
                                user: models.User = Depends(auth.get_current_user)):
    """A player of the match, or an organiser, accepts the score read on the server. With two sides, the
    score goes in once a player of each side has accepted it (an organiser alone is enough): one side alone
    cannot keep the result of a match the other wants to play again. In a free-for-all it goes in at once,
    and a player only fixes their own line, as when typing a score."""
    row = _row(db, row_id)
    proposal = row.proposal or {}
    tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
    match = servers.find_match(tournament, (row.section, row.round, row.number)) if tournament else None
    if not match or not proposal.get("score"):
        raise HTTPException(status_code=409, detail={"code": "lancommander_no_proposal"})
    slots = servers.match_slots(db, match)
    side = servers.side_of(slots, user.username)
    if side is None and not user.is_admin:
        raise HTTPException(status_code=403, detail="Only the players of this match or an organiser can accept it")
    accepted = dict(proposal.get("accepted") or {})
    if side is not None:
        accepted[str(side)] = user.username
    complete = user.is_admin or len(slots) != 2 or all(str(i) in accepted for i in range(len(slots)))
    if not complete:
        row.proposal = {**proposal, "accepted": accepted}
        db.commit()
        await _changed()
        return {"entered": False, "accepted": accepted}
    # The same door as a typed score, with the same rights and the same checks
    from .tournaments import ScoreUpdate, update_match_score
    await update_match_score(tournament.id, ScoreUpdate(match_s=row.section, match_r=row.round, match_m=row.number,
                                                        score=proposal["score"]), db, user)
    await _changed()
    return {"entered": True, "accepted": accepted}


# ------------------------------------------------------------------ by itself
async def watch_once() -> None:
    db = database.SessionLocal()
    try:
        outcome = await servers.reconcile(db)
        for row in outcome["launched"]:
            await _announce(db, row)
        if outcome["changed"]:
            await _changed()
    finally:
        db.close()


async def watch_loop():
    """Started with the application: every LOOP_EVERY seconds, frees the servers of finished matches and
    gives one to the ready matches of the games set to do so. Does nothing while the link is off."""
    while True:
        await asyncio.sleep(LOOP_EVERY)
        try:
            await watch_once()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.warning("LANCommander servers: %s: %s", type(e).__name__, e)
