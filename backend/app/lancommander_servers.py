"""
Game servers of LANCommander for the matches of Alanbix (optional, part of the LANCommander link).

LANCommander knows how to run the dedicated servers of a game. Alanbix gives one of them to a match: it
starts it, tells it the name of the match and how many players come (commands the organisers wrote for
that game), shows the players where to join, and stops it once the score is in.

LANCommander only lets administrators run servers: Alanbix's own account there must be given that role.
"""
import asyncio
import datetime
import logging
from typing import List, Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from . import lancommander as lc
from . import models
from .clock import utcnow
from .visibility import visible_tournaments

logger = logging.getLogger(__name__)

# What LANCommander answers for a server's state (ServerProcessStatus)
STATUSES = {0: "unknown", 1: "stopped", 2: "starting", 3: "stopping", 4: "running", 5: "error"}
# A start answers after a few seconds at most; a server that is still not running after this long is given up
START_TIMEOUT = 20.0
START_WAIT = 30.0
# A server still "starting" after this long was left so by a restart of Alanbix in the middle of its launch
STARTING_MAX = datetime.timedelta(minutes=3)
# A command the server does not take yet (its console is not up) is tried again a few times
COMMAND_TRIES = 5
COMMAND_PAUSE = 3.0
# Characters a name may carry into a server's console: no quote, no separator, nothing a console reads as a command
_SAFE_PUNCTUATION = " -_.#()[]!?+,:@"

# One launch or release at a time: two would pick the same free server
_lock = asyncio.Lock()


class ServerError(Exception):
    """code: 'forbidden' (Alanbix's account is not an administrator there), 'no_server', 'not_ready',
    'unknown_server', or one of LanCommanderError's."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


# ------------------------------------------------------------------ calls to LANCommander
async def _admin_call(db: Session, config: dict, method: str, path: str, body=None, timeout: Optional[float] = None):
    """A call only an administrator may make. A session opened before the role was given does not carry it,
    so a refusal is tried once more with a new session."""
    for fresh in (False, True):
        try:
            token = await lc.service_token(db, config, fresh=fresh)
            return await lc._call(method, config["url"], path, token, body, timeout)
        except lc.LanCommanderError as exc:
            # 401/403, or the redirect to the sign-in page LANCommander answers to a caller without the role
            if exc.code == "refused" and exc.status in (301, 302, 303, 307, 401, 403):
                if fresh:
                    raise ServerError("forbidden", exc.detail)
                continue
            raise ServerError(exc.code, exc.detail)


def _default_host(config: dict) -> str:
    """A server with no address of its own runs on LANCommander's machine."""
    return urlparse(config["url"]).hostname or ""


async def list_servers(db: Session, config: dict) -> List[dict]:
    """The game servers LANCommander knows, with the game each belongs to."""
    data = lc._json(await _admin_call(db, config, "GET", "/api/Server"), list)
    servers = []
    for item in data:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        servers.append({
            "id": str(item["id"]).lower(),
            "name": item.get("name") or "",
            "host": item.get("host") or _default_host(config),
            "port": int(item.get("port") or 0),
            "lc_game_id": str(item.get("gameId") or "").lower() or None,
        })
    return sorted(servers, key=lambda s: s["name"].lower())


async def server_statuses(db: Session, config: dict) -> dict:
    data = lc._json(await _admin_call(db, config, "GET", "/api/Server/Status"), dict)
    return {str(key).lower(): STATUSES.get(value, "unknown") for key, value in data.items()}


async def _send_command(db: Session, config: dict, server_id: str, text: str) -> str:
    """'' when the server took the command, else why not."""
    result = lc._json(await _admin_call(db, config, "POST", f"/api/Server/{server_id}/Command", {"text": text}), dict)
    return "" if result.get("sent") else str(result.get("error") or "not sent")


# ------------------------------------------------------------------ matches
def match_key(match: dict) -> tuple:
    mid = match.get("id") or {}
    return (int(mid.get("s") or 0), int(mid.get("r") or 0), int(mid.get("m") or 0))


def _signature(match: dict) -> str:
    return ",".join(str(p) for p in (match.get("p") or []))


def is_played(match: dict) -> bool:
    """The score is in. Same reading as the players' page: 0-0 is a match still to play."""
    players, score = match.get("p") or [], match.get("score") or []
    if len(players) > 2:
        return len(score) >= len(players) and all(s is not None and s > 0 for s in score)
    return len(score) >= 2 and score[0] is not None and score[1] is not None and bool(score[0] or score[1])


def is_ready(match: dict) -> bool:
    """Every opponent is known and the match is still to play."""
    players = match.get("p") or []
    return len(players) >= 2 and 0 not in players and not is_played(match)


def find_match(tournament: models.Tournament, key: tuple) -> Optional[dict]:
    for match in tournament.bracket if isinstance(tournament.bracket, list) else []:
        if isinstance(match, dict) and match_key(match) == key:
            return match
    return None


def _safe(text: str) -> str:
    """A name as it may be written inside a server command."""
    return "".join(ch for ch in str(text or "") if ch.isalnum() or ch in _SAFE_PUNCTUATION).strip()


def match_facts(db: Session, tournament: models.Tournament, match: dict) -> dict:
    """What the commands of a game may name: {tournament}, {match}, {players}, {teams}, {team1}, {team2}."""
    team_map = (tournament.config or {}).get("_team_map") or {}
    names, players, user_ids = [], 0, []
    for slot in match.get("p") or []:
        if slot < 0:
            members = [m.user_id for m in db.query(models.TournamentTeamMember).filter(
                models.TournamentTeamMember.team_id == abs(slot)).all()]
            team = db.query(models.TournamentTeam).filter(models.TournamentTeam.id == abs(slot)).first()
            names.append((team.name if team else "") or team_map.get(str(slot)) or f"Team {abs(slot)}")
            players += len(members)
            user_ids += members
        elif slot > 0:
            user = db.query(models.User).filter(models.User.id == slot).first()
            names.append(user.username if user else f"Player {slot}")
            players += 1
            user_ids.append(slot)
    label = " vs ".join(names) if len(names) <= 2 else ", ".join(names)
    if len(label) > 80:
        label = label[:77] + "..."
    return {
        "tournament": tournament.name or "",
        "match": label,
        "players": players,
        "teams": len(names),
        "team1": names[0] if names else "",
        "team2": names[1] if len(names) > 1 else "",
        "user_ids": user_ids,
    }


def render_commands(template: str, facts: dict, server_name: str = "") -> List[str]:
    """The game's commands, one per line, with their {names} filled in. Lines starting with # are notes."""
    values = {key: (str(value) if isinstance(value, int) else _safe(value))
              for key, value in facts.items() if key != "user_ids"}
    values["server"] = _safe(server_name)
    commands = []
    for line in (template or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for key, value in values.items():
            line = line.replace("{" + key + "}", value)
        commands.append(line)
    return commands


def view(row: models.LanCommanderMatchServer) -> dict:
    return {
        "id": row.id, "tournament_id": row.tournament_id,
        "s": row.section, "r": row.round, "m": row.number,
        "server_id": row.lc_server_id, "name": row.name, "host": row.host, "port": row.port,
        "label": row.label, "status": row.status, "detail": row.detail or "",
    }


def servers_of_player(db: Session, user_id: int) -> List[dict]:
    """The servers of the matches this player is in: [{match, name, address, status}]."""
    mine = []
    for row in db.query(models.LanCommanderMatchServer).order_by(models.LanCommanderMatchServer.id).all():
        tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
        match = find_match(tournament, (row.section, row.round, row.number)) if tournament else None
        if not match or user_id not in match_facts(db, tournament, match)["user_ids"]:
            continue
        mine.append({"match": row.label, "name": row.name, "status": row.status,
                     "address": f"{row.host}:{row.port}" if row.port else row.host})
    return mine


def row_for(db: Session, tournament_id: int, key: tuple) -> Optional[models.LanCommanderMatchServer]:
    return db.query(models.LanCommanderMatchServer).filter(
        models.LanCommanderMatchServer.tournament_id == tournament_id,
        models.LanCommanderMatchServer.section == key[0],
        models.LanCommanderMatchServer.round == key[1],
        models.LanCommanderMatchServer.number == key[2],
    ).first()


# ------------------------------------------------------------------ giving a server to a match
async def _configure(db: Session, config: dict, row: models.LanCommanderMatchServer, commands: List[str]) -> None:
    """Waits for the server to run, then sends it the game's commands. Leaves the outcome on the row."""
    waited = 0.0
    while True:
        state = (await server_statuses(db, config)).get(row.lc_server_id, "unknown")
        if state == "running":
            break
        if state == "error" or waited >= START_WAIT:
            row.status, row.detail = "failed", "not running" if state != "error" else "error"
            db.commit()
            return
        await asyncio.sleep(1.0)
        waited += 1.0
    problem = ""
    for command in commands:
        for attempt in range(COMMAND_TRIES):
            problem = await _send_command(db, config, row.lc_server_id, command)
            if not problem:
                break
            await asyncio.sleep(COMMAND_PAUSE)
        if problem:
            break
    # A server that runs without its settings can still be joined: said, not hidden
    row.status, row.detail = "running", (f"command not taken: {problem}"[:200] if problem else "")
    db.commit()


async def launch(db: Session, config: dict, tournament: models.Tournament, match: dict,
                 server_id: Optional[str] = None) -> models.LanCommanderMatchServer:
    """Gives the match a free server of its game, starts it and sends it the game's commands."""
    game = tournament.game
    if not game or not game.lancommander_id:
        raise ServerError("no_server", "the game is not tied to LANCommander")
    if not is_ready(match):
        raise ServerError("not_ready", "the match is not ready, or already played")
    key = match_key(match)
    async with _lock:
        existing = row_for(db, tournament.id, key)
        if existing:
            return existing
        pool = [s for s in await list_servers(db, config) if s["lc_game_id"] == game.lancommander_id.lower()]
        taken = {row[0] for row in db.query(models.LanCommanderMatchServer.lc_server_id)}
        states = await server_statuses(db, config)
        if server_id:
            chosen = next((s for s in pool if s["id"] == server_id.lower()), None)
            if not chosen:
                raise ServerError("unknown_server", "not a server of this game")
            if chosen["id"] in taken:
                raise ServerError("no_server", "this server already has a match")
        else:
            # A server someone started by hand is in use: it is left alone
            chosen = next((s for s in pool if s["id"] not in taken and states.get(s["id"]) == "stopped"), None)
            if not chosen:
                raise ServerError("no_server", "no free server for this game")
        facts = match_facts(db, tournament, match)
        row = models.LanCommanderMatchServer(
            tournament_id=tournament.id, section=key[0], round=key[1], number=key[2], players=_signature(match),
            lc_server_id=chosen["id"], name=chosen["name"], host=chosen["host"], port=chosen["port"],
            label=facts["match"], status="starting", detail="",
        )
        db.add(row)
        db.commit()
        try:
            if states.get(chosen["id"]) != "running":
                await _admin_call(db, config, "POST", f"/api/Server/{chosen['id']}/Start", timeout=START_TIMEOUT)
            await _configure(db, config, row, render_commands(game.lancommander_commands, facts, chosen["name"]))
        except (ServerError, lc.LanCommanderError) as exc:
            row.status, row.detail = "failed", (exc.detail or exc.code)[:200]
            db.commit()
        return row


async def resend_commands(db: Session, config: dict, row: models.LanCommanderMatchServer) -> None:
    tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
    match = find_match(tournament, (row.section, row.round, row.number)) if tournament else None
    if not tournament or not match or not tournament.game:
        raise ServerError("not_ready", "the match is gone")
    facts = match_facts(db, tournament, match)
    try:
        await _configure(db, config, row, render_commands(tournament.game.lancommander_commands, facts, row.name))
    except lc.LanCommanderError as exc:
        raise ServerError(exc.code, exc.detail)


async def release(db: Session, config: dict, row: models.LanCommanderMatchServer) -> None:
    """Stops the match's server and frees it for another match. The match is freed even when the stop fails."""
    async with _lock:
        server_id = row.lc_server_id
        db.delete(row)
        db.commit()
        try:
            await _admin_call(db, config, "POST", f"/api/Server/{server_id}/Stop", timeout=START_TIMEOUT)
        except (ServerError, lc.LanCommanderError) as exc:
            logger.info("LANCommander server %s not stopped: %s", server_id, exc.detail)


# ------------------------------------------------------------------ what there is to do
def waiting_matches(db: Session) -> List[dict]:
    """Ready matches of running tournaments whose game is tied to LANCommander, without a server, in playing order."""
    given = {(row.tournament_id, row.section, row.round, row.number)
             for row in db.query(models.LanCommanderMatchServer).all()}
    waiting = []
    # Not the hidden ones (paused, being prepared, cancelled): their players are not called to play either
    tournaments = visible_tournaments(db).join(models.Game).filter(
        models.Tournament.status == "RUNNING", models.Game.lancommander_id.isnot(None)).order_by(models.Tournament.id).all()
    for tournament in tournaments:
        matches = [m for m in (tournament.bracket if isinstance(tournament.bracket, list) else [])
                   if isinstance(m, dict) and is_ready(m) and (tournament.id, *match_key(m)) not in given]
        for match in sorted(matches, key=lambda m: (match_key(m)[1], match_key(m)[0], match_key(m)[2])):
            waiting.append({"tournament": tournament, "match": match})
    return waiting


def stale_rows(db: Session) -> List[models.LanCommanderMatchServer]:
    """Servers whose match is played, gone, changed, or whose tournament no longer runs."""
    stale = []
    for row in db.query(models.LanCommanderMatchServer).all():
        tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
        match = find_match(tournament, (row.section, row.round, row.number)) if tournament else None
        if (not tournament or tournament.status != "RUNNING" or not match
                or _signature(match) != row.players or is_played(match)):
            stale.append(row)
    return stale


async def reconcile(db: Session) -> dict:
    """Frees the servers of finished matches, and gives one to each ready match of the games set to do so
    by themselves. Returns {changed, launched: the rows of the servers just given}."""
    config = lc.get_config(db)
    if not lc.is_enabled(config):
        return {"changed": False, "launched": []}
    changed, launched = False, []
    for row in stale_rows(db):
        await release(db, config, row)
        changed = True
    exhausted = set()   # games with no free server left, this round
    auto = db.query(models.Game.id).filter(models.Game.lancommander_auto_server == True,  # noqa: E712
                                           models.Game.lancommander_id.isnot(None)).first()
    for item in (waiting_matches(db) if auto else []):
        tournament = item["tournament"]
        game = tournament.game
        if not game.lancommander_auto_server or game.id in exhausted:
            continue
        try:
            launched.append(await launch(db, config, tournament, item["match"]))
            changed = True
        except ServerError as exc:
            if exc.code == "no_server":
                exhausted.add(game.id)
                continue
            logger.info("LANCommander servers: %s", exc.detail or exc.code)
            break   # LANCommander does not answer, or does not let Alanbix in: no use trying the other matches
    # A launch cut short by a restart of Alanbix would stay "starting" for ever
    for row in db.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.status == "starting").all():
        if row.created_at and utcnow() - row.created_at > STARTING_MAX:
            row.status, row.detail = "failed", "interrupted"
            changed = True
    db.commit()
    # A server that died under its match is said so
    rows = db.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.status == "running").all()
    if rows:
        try:
            states = await server_statuses(db, config)
        except (ServerError, lc.LanCommanderError):
            states = {}
        for row in rows:
            if states.get(row.lc_server_id) in ("stopped", "error"):
                row.status, row.detail = "failed", "stopped"
                changed = True
        db.commit()
    return {"changed": changed, "launched": launched}
