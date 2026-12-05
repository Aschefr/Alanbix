"""
Game servers of LANCommander for the matches of Alanbix (optional, part of the LANCommander link).

LANCommander knows how to run the dedicated servers of a game. Alanbix gives one of them to a match: it
starts it, tells it the name of the match and how many players come (commands the organisers wrote for
that game), shows the players where to join, and stops it once the score is in.

LANCommander only lets administrators run servers: Alanbix's own account there must be given that role.

A match can also be given an address typed by an organiser (a server LANCommander does not run): its row
has no lc_server_id, nothing is started nor stopped, the players only get where to join.
"""
import asyncio
import datetime
import logging
import re
import time
from typing import List, Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from . import lancommander as lc
from . import match_score_reader as score_reader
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
# (nor @ and #, which some consoles read as "everybody" or as a player number)
_SAFE_PUNCTUATION = " -_.()[]!?+,:"
# A host typed by an organiser ends up in a launcher link and in a game's command line: a name or an IPv4
# address, nothing else
_HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")

# One launch or release at a time: two would pick the same free server
_lock = asyncio.Lock()
# After LANCommander refused Alanbix's account, the loop waits this long before trying a launch again
AUTO_PAUSE = 120.0
_auto_pause_until = 0.0


class ServerError(Exception):
    """code: 'forbidden' (Alanbix's account is not an administrator there), 'no_server', 'not_ready',
    'unknown_server', 'bad_address', or one of LanCommanderError's."""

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


async def _admin_json(db: Session, config: dict, kind: type, method: str, path: str, body=None):
    """The same, with the answer read: one that is not LANCommander's is an error of the same family."""
    try:
        return lc._json(await _admin_call(db, config, method, path, body), kind)
    except lc.LanCommanderError as exc:
        raise ServerError(exc.code, exc.detail)


def _default_host(config: dict) -> str:
    """A server with no address of its own runs on LANCommander's machine."""
    return urlparse(config["url"]).hostname or ""


async def list_servers(db: Session, config: dict) -> List[dict]:
    """The game servers LANCommander knows, with the game each belongs to."""
    data = await _admin_json(db, config, list, "GET", "/api/Server")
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
    data = await _admin_json(db, config, dict, "GET", "/api/Server/Status")
    return {str(key).lower(): STATUSES.get(value, "unknown") for key, value in data.items()}


NO_ANSWER = "no answer from LANCommander"


async def _send_command(db: Session, config: dict, server_id: str, text: str) -> str:
    """'' when the server took the command, else why not."""
    try:
        result = await _admin_json(db, config, dict, "POST", f"/api/Server/{server_id}/Command", {"text": text})
    except ServerError as exc:
        if exc.code == "forbidden":
            raise
        # LANCommander was just asked for this server's state and answered: what fails here is this command
        # (seen with an RCON console whose server never ends its answer, the call then never returns)
        return NO_ANSWER
    return "" if result.get("sent") else str(result.get("error") or "not sent")


# ------------------------------------------------------------------ matches
def match_key(match: dict) -> tuple:
    mid = match.get("id") or {}
    return (int(mid.get("s") or 0), int(mid.get("r") or 0), int(mid.get("m") or 0))


def _signature(match: dict) -> str:
    return ",".join(str(p) for p in (match.get("p") or []))


def is_played(match: dict, bracket=None) -> bool:
    """The score is in. For two opponents, the reading of the players' page: 0-0 is a match still to play.
    A free-for-all is over once every score is in (a 0 counts: someone who did not show up), or once the
    organisers moved on to the next round (bracket: the tournament's, to see that)."""
    players, score = match.get("p") or [], match.get("score") or []
    if len(players) > 2:
        if len(score) >= len(players) and all(s is not None for s in score):
            return True
        section, round_number, _ = match_key(match)
        return any(isinstance(m, dict) and match_key(m)[0] == section and match_key(m)[1] > round_number
                   for m in (bracket if isinstance(bracket, list) else []))
    return len(score) >= 2 and score[0] is not None and score[1] is not None and bool(score[0] or score[1])


def is_ready(match: dict, bracket=None) -> bool:
    """Every opponent is known and the match is still to play."""
    players = match.get("p") or []
    return len(players) >= 2 and 0 not in players and not is_played(match, bracket)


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


def game_commands(game: models.Game, facts: dict, server_name: str) -> List[str]:
    """What a match's server is sent: what the score reader of the game needs printed, then the game's own."""
    reader = score_reader.READERS.get(game.lancommander_score_reader or "")
    return (list(reader["commands"]) if reader else []) + render_commands(game.lancommander_commands, facts, server_name)


def view(row: models.LanCommanderMatchServer) -> dict:
    return {
        "id": row.id, "tournament_id": row.tournament_id,
        "s": row.section, "r": row.round, "m": row.number,
        "server_id": row.lc_server_id, "name": row.name, "host": row.host, "port": row.port,
        "label": row.label, "status": row.status, "detail": row.detail or "",
        "manual": not row.lc_server_id,
        "proposal": row.proposal or None,
    }


def servers_of_player(db: Session, user_id: int) -> List[dict]:
    """The servers of the matches this player is in: [{match, name, address, status}]."""
    mine = []
    for row in db.query(models.LanCommanderMatchServer).order_by(models.LanCommanderMatchServer.id).all():
        tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
        match = find_match(tournament, (row.section, row.round, row.number)) if tournament else None
        # Not for a tournament hidden from the players: its page does not show them the server either
        if not match or tournament.is_hidden or user_id not in match_facts(db, tournament, match)["user_ids"]:
            continue
        address = f"{row.host}:{row.port}" if row.port else row.host
        mine.append({"match": row.label, "name": row.name or address, "status": row.status, "address": address})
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
            if not problem or problem == NO_ANSWER:   # a call that got no answer already took its time: not again
                break
            await asyncio.sleep(COMMAND_PAUSE)
        if problem:
            break
    # A server that runs without its settings can still be joined: said, not hidden
    row.status, row.detail = "running", (f"command not taken: {problem}"[:200] if problem else "")
    db.commit()


async def launch(db: Session, config: dict, tournament: models.Tournament, match: dict,
                 server_id: Optional[str] = None) -> tuple:
    """Gives the match a free server of its game, starts it and sends it the game's commands.
    Returns (the match's server, whether this call gave it): a match that already has one keeps it."""
    game = tournament.game
    if not game or not game.lancommander_id:
        raise ServerError("no_server", "the game is not tied to LANCommander")
    key = match_key(match)
    async with _lock:
        # The match as it is now: a score may have come in while this call waited for its turn
        db.refresh(tournament)
        match = find_match(tournament, key)
        if not match or tournament.status != "RUNNING" or not is_ready(match, tournament.bracket):
            raise ServerError("not_ready", "the match is not ready, or already played")
        existing = row_for(db, tournament.id, key)
        if existing:
            return existing, False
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
            await _configure(db, config, row, game_commands(game, facts, chosen["name"]))
        except ServerError as exc:
            row.status, row.detail = "failed", (exc.detail or exc.code)[:200]
            db.commit()
        return row, True


def parse_address(text) -> tuple:
    """'host:port' as an organiser types it -> (host, port)."""
    host, _, port = str(text or "").strip().rpartition(":")
    if not _HOST.match(host) or not (port.isascii() and port.isdigit()) or not 0 < int(port) < 65536:
        raise ServerError("bad_address", "expected host:port")
    return host, int(port)


async def give_address(db: Session, tournament: models.Tournament, match: dict, address) -> tuple:
    """Gives the match the address of a server LANCommander does not run. Same answer as launch()."""
    game = tournament.game
    if not game or not game.lancommander_id:
        raise ServerError("no_server", "the game is not tied to LANCommander")
    host, port = parse_address(address)
    key = match_key(match)
    async with _lock:
        db.refresh(tournament)
        match = find_match(tournament, key)
        if not match or tournament.status != "RUNNING" or not is_ready(match, tournament.bracket):
            raise ServerError("not_ready", "the match is not ready, or already played")
        existing = row_for(db, tournament.id, key)
        if existing:
            return existing, False
        row = models.LanCommanderMatchServer(
            tournament_id=tournament.id, section=key[0], round=key[1], number=key[2], players=_signature(match),
            lc_server_id=None, name="", host=host, port=port,
            label=match_facts(db, tournament, match)["match"], status="running", detail="",
        )
        db.add(row)
        db.commit()
        return row, True


async def resend_commands(db: Session, config: dict, row_id: int) -> models.LanCommanderMatchServer:
    """Sends the game's commands to the match's server again. Under the same lock as the launches: the
    server must not go to another match while its commands are on their way."""
    async with _lock:
        row = db.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.id == row_id).first()
        tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first() if row else None
        match = find_match(tournament, (row.section, row.round, row.number)) if tournament else None
        if not match or not tournament.game:
            raise ServerError("not_ready", "the match is gone")
        if not row.lc_server_id:
            raise ServerError("unknown_server", "an address typed by hand takes no command")
        facts = match_facts(db, tournament, match)
        await _configure(db, config, row, game_commands(tournament.game, facts, row.name))
        return row


async def release(db: Session, config: dict, row_id: int) -> None:
    """Stops the match's server and frees it for another match. A server that could not be stopped keeps
    its row: forgotten while it runs, it would be taken for one started by hand and never used again."""
    async with _lock:
        row = db.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.id == row_id).first()
        if not row:
            return
        if not row.lc_server_id:   # an address typed by hand: nothing of LANCommander's to stop
            db.delete(row)
            db.commit()
            return
        try:
            await _admin_call(db, config, "POST", f"/api/Server/{row.lc_server_id}/Stop", timeout=START_TIMEOUT)
        except ServerError as exc:
            logger.info("LANCommander server %s not stopped: %s", row.lc_server_id, exc.detail or exc.code)
            row.status, row.detail = "failed", "stop failed"
            db.commit()
            raise
        db.delete(row)
        db.commit()


# ------------------------------------------------------------------ the result read on the server
def _log_time(value) -> Optional[datetime.datetime]:
    """LANCommander's timestamps (UTC, up to 7 decimals) as Alanbix stores times (naive UTC)."""
    match = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?", str(value or ""))
    if not match:
        return None
    return datetime.datetime.fromisoformat(match.group(1) + (match.group(2) or "")[:7])


def side_of(slots: List[dict], username: str) -> Optional[int]:
    """The side of a match this Alanbix user plays on, or None."""
    for index, slot in enumerate(slots):
        if username in slot["names"]:
            return index
    return None


def match_slots(db: Session, match: dict) -> List[dict]:
    """The sides of a match with the Alanbix names of their players: [{"names": [...]}]."""
    slots = []
    for slot in match.get("p") or []:
        if slot < 0:
            ids = [m.user_id for m in db.query(models.TournamentTeamMember).filter(
                models.TournamentTeamMember.team_id == abs(slot)).all()]
        else:
            ids = [slot]
        names = [u.username for u in db.query(models.User).filter(models.User.id.in_(ids)).all()] if ids else []
        slots.append({"names": names})
    return slots


async def read_scores(db: Session, config: dict) -> bool:
    """For the running servers of games that have a score reader: reads what the server printed since it was
    given to its match, and proposes the score of its last complete final table. True when a proposal changed."""
    changed = False
    rows = db.query(models.LanCommanderMatchServer).filter(
        models.LanCommanderMatchServer.status == "running", models.LanCommanderMatchServer.lc_server_id.isnot(None)).all()
    for row in rows:
        tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
        match = find_match(tournament, (row.section, row.round, row.number)) if tournament else None
        reader = (tournament.game.lancommander_score_reader or "") if tournament and tournament.game else ""
        if not match or reader not in score_reader.READERS:
            continue
        try:
            page = await _admin_json(db, config, dict, "GET", f"/api/Server/{row.lc_server_id}/Log")
        except ServerError:
            continue   # read again at the next round
        lines = []
        for item in page.get("lines") or []:
            line = item.get("line") if isinstance(item, dict) else None
            when = _log_time(line.get("timestamp")) if isinstance(line, dict) else None
            # Only what the server printed for this match, not for one played before on the same server
            if when and row.created_at and when >= row.created_at:
                lines.append(str(line.get("message") or ""))
        table = score_reader.read_table(reader, lines)
        if not table:
            continue
        config_t = tournament.config or {}
        bracket_type = config_t.get("bracket_type", "single_elim")
        proposal = score_reader.propose(
            match_slots(db, match), table, bool(config_t.get("boolean_mode")),
            bool(config_t.get("lower_score_is_better")),
            draws_allowed=bracket_type not in ("single_elim", "double_elim") and bool(config_t.get("allow_draws")))
        proposal["source"] = score_reader.READERS[reader]["label"]
        # A new table replaces the proposal and the agreements given to the old one
        if proposal != {k: v for k, v in (row.proposal or {}).items() if k not in ("read_at", "accepted")}:
            row.proposal = {**proposal, "read_at": utcnow().isoformat(), "accepted": {}}
            changed = True
    db.commit()
    return changed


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
        bracket = tournament.bracket if isinstance(tournament.bracket, list) else []
        matches = [m for m in bracket
                   if isinstance(m, dict) and is_ready(m, bracket) and (tournament.id, *match_key(m)) not in given]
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
                or _signature(match) != row.players or is_played(match, tournament.bracket)):
            stale.append(row)
    return stale


def _busy_players(db: Session) -> set:
    """The players of the matches that have a server: they are playing, or about to."""
    busy = set()
    for row in db.query(models.LanCommanderMatchServer).all():
        tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
        match = find_match(tournament, (row.section, row.round, row.number)) if tournament else None
        if match:
            busy |= set(match_facts(db, tournament, match)["user_ids"])
    return busy


def playing_players(db: Session) -> set:
    """The players of the matches that have a working server (given by Alanbix or by hand) and are not played
    yet: they are playing, or about to. Their PC pauses its game sharing meanwhile (lancommander_share.py). A
    match without a server says nothing: in a championship every match is "ready" from the start."""
    stale = {row.id for row in stale_rows(db)}
    playing = set()
    for row in db.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.status != "failed"):
        if row.id in stale:
            continue
        tournament = db.query(models.Tournament).filter(models.Tournament.id == row.tournament_id).first()
        playing |= set(match_facts(db, tournament, find_match(tournament, (row.section, row.round, row.number)))["user_ids"])
    return playing


async def reconcile(db: Session) -> dict:
    """Frees the servers of finished matches, and gives one to each ready match of the games set to do so
    by themselves. Returns {changed, launched: the rows of the servers just given}."""
    global _auto_pause_until
    config = lc.get_config(db)
    if not lc.is_enabled(config):
        return {"changed": False, "launched": []}
    changed, launched = False, []
    for row in stale_rows(db):
        was = row.status
        try:
            await release(db, config, row.id)
            changed = True
        except ServerError:
            changed = changed or was != "failed"   # tried again at the next round, said once
    exhausted = set()   # games with no free server left, this round
    auto = db.query(models.Game.id).filter(models.Game.lancommander_auto_server == True,  # noqa: E712
                                           models.Game.lancommander_id.isnot(None)).first()
    if auto and time.monotonic() >= _auto_pause_until:
        # A player plays one match at a time: in a championship every match is "ready" from the start,
        # and serving them all would call the same players to several servers at once
        busy = _busy_players(db)
        for item in waiting_matches(db):
            tournament = item["tournament"]
            game = tournament.game
            if not game.lancommander_auto_server or game.id in exhausted:
                continue
            players = set(match_facts(db, tournament, item["match"])["user_ids"])
            if players & busy:
                continue
            try:
                row, given = await launch(db, config, tournament, item["match"])
            except ServerError as exc:
                if exc.code == "no_server":
                    exhausted.add(game.id)
                    continue
                if exc.code == "not_ready":
                    continue   # played or changed since the list was made
                if exc.code == "forbidden":
                    # Not an administrator there: asking again every ten seconds would sign in every ten seconds
                    _auto_pause_until = time.monotonic() + AUTO_PAUSE
                logger.info("LANCommander servers: %s", exc.detail or exc.code)
                break   # LANCommander does not answer, or does not let Alanbix in: no use trying the other matches
            busy |= players
            if given:
                launched.append(row)
                changed = True
    # A launch cut short by a restart of Alanbix would stay "starting" for ever
    for row in db.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.status == "starting").all():
        if row.created_at and utcnow() - row.created_at > STARTING_MAX:
            row.status, row.detail = "failed", "interrupted"
            changed = True
    db.commit()
    # A server that died under its match is said so
    running = [row.id for row in db.query(models.LanCommanderMatchServer).filter(
        models.LanCommanderMatchServer.status == "running", models.LanCommanderMatchServer.lc_server_id.isnot(None)).all()]
    if running:
        try:
            states = await server_statuses(db, config)
        except ServerError:
            states = {}
        # Read again: an organiser may have taken a server back while LANCommander was answering
        for row in db.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.id.in_(running)).all():
            if row.status == "running" and row.lc_server_id and states.get(row.lc_server_id) in ("stopped", "error"):
                row.status, row.detail = "failed", "stopped"
                changed = True
        db.commit()
        changed = await read_scores(db, config) or changed
    return {"changed": changed, "launched": launched}
