"""
Link with a LANCommander server (optional).

LANCommander distributes, installs and launches the games; Alanbix stays the site of the LAN
and tells each player what is left to do. Off until an administrator gives the server address.

- Each player gets an account on LANCommander, opened by Alanbix with a password Alanbix
  generates. The player never types it: the setup script receives a session token instead.
- A game of Alanbix is tied to its LANCommander game (games.lancommander_id).
- LANCommander reports installs through a signed webhook.
"""
import asyncio
import datetime
import hashlib
import hmac
import logging
import re
import secrets
import string
import time
from typing import List, Optional

import httpx
from sqlalchemy.orm import Session

from . import models
from .clock import utcnow
from .visibility import visible_tournaments

logger = logging.getLogger(__name__)

CONFIG_KEY = "lancommander_config"
TIMEOUT = 8.0
SERVICE_USERNAME = "alanbix-service"
# A session is renewed when it has less than this left
RENEW_BEFORE = datetime.timedelta(days=1)
# A webhook older or newer than this is refused (replayed, or clocks far apart)
WEBHOOK_MAX_AGE = 300

INSTALL_EVENTS = {
    "launcher.game.install.completed": "installed",
    "launcher.game.install.failed": "failed",
    "launcher.game.uninstall.completed": "removed",
}


class LanCommanderError(Exception):
    """code: 'unreachable' (no answer, or a server error) or 'refused' (it answered no)."""

    def __init__(self, code: str, detail: str = "", status: int = 0):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail
        self.status = status  # the HTTP status of a refusal


# ------------------------------------------------------------------ settings
# off: every game comes from the server. verified: the games Alanbix Pilote installs may come from a PC of the
# LAN, with the archive's hash checked (its relay). full: also the games installed from the LANCommander client,
# through the frontal, without that hash check (app/lancommander_frontal.py).
SHARE_MODES = ("off", "verified", "full")


def get_config(db: Session) -> dict:
    row = db.query(models.SystemConfig).filter(models.SystemConfig.key == CONFIG_KEY).first()
    value = row.value if row and isinstance(row.value, dict) else {}
    return {
        "enabled": bool(value.get("enabled")),
        "url": value.get("url") or "",
        "webhook_secret": value.get("webhook_secret") or "",
        "service": value.get("service") or None,
        # Game sharing between the PCs of the LAN, chosen by the organiser (see SHARE_MODES)
        "share_mode": value.get("share_mode") if value.get("share_mode") in SHARE_MODES else "verified",
        # The frontal before LANCommander that sends the client's own game downloads to PCs of the LAN ("full")
        "frontal_url": value.get("frontal_url") or "",
    }


def launcher_url(config: dict) -> str:
    """The address the launchers keep: the frontal when it is on, else LANCommander."""
    return config["frontal_url"] if config.get("share_mode") == "full" and config.get("frontal_url") else config["url"]


def save_config(db: Session, config: dict) -> None:
    row = db.query(models.SystemConfig).filter(models.SystemConfig.key == CONFIG_KEY).first()
    if row:
        row.value = dict(config)  # a new object, so the JSON column is seen as changed
    else:
        db.add(models.SystemConfig(key=CONFIG_KEY, value=dict(config)))
    db.commit()


def is_enabled(config: dict) -> bool:
    return bool(config.get("enabled") and config.get("url"))


def clean_url(url: str) -> str:
    """'http://host:1337', or '' when it is not an http(s) address."""
    url = (url or "").strip().rstrip("/")
    return url if re.match(r"^https?://[^\s/]+", url) else ""


# ------------------------------------------------------------------ calls to LANCommander
def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT)


def _message(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return response.text[:200] or f"HTTP {response.status_code}"
    if not isinstance(data, dict):
        return f"HTTP {response.status_code}"
    details = [m for m in (data.get("detailsMessages") or []) if m]
    return " ".join(details) or data.get("message") or f"HTTP {response.status_code}"


async def _call(method: str, url: str, path: str, token: Optional[str] = None, body=None,
                timeout: Optional[float] = None) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        async with _client() as client:
            response = await client.request(method, f"{url}{path}", headers=headers, json=body, timeout=timeout or TIMEOUT)
    except httpx.HTTPError as exc:
        raise LanCommanderError("unreachable", str(exc))
    if response.status_code >= 500:
        raise LanCommanderError("unreachable", _message(response))
    # 3xx: LANCommander sends a caller it does not accept to its sign-in page
    if response.status_code >= 300:
        raise LanCommanderError("refused", _message(response), response.status_code)
    return response


def _json(response: httpx.Response, kind: type):
    """The body, when it has the shape LANCommander gives. Anything else comes from another kind of server
    (a wrong address that still answers 200): said as such, not as a crash."""
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, kind):
        raise LanCommanderError("unreachable", "the answer is not one of a LANCommander server")
    return data


def _token(data: dict) -> dict:
    expires = None
    try:
        expires = datetime.datetime.fromisoformat(str(data.get("expiration")).replace("Z", "+00:00"))
        expires = expires.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    except ValueError:
        pass
    return {
        "access_token": data.get("accessToken") or "",
        "refresh_token": data.get("refreshToken") or "",
        "expires_at": expires,
    }


async def register(url: str, username: str, password: str) -> dict:
    r = await _call("POST", url, "/api/Auth/Register", body={"UserName": username, "Password": password})
    return _token(_json(r, dict))


async def login(url: str, username: str, password: str) -> dict:
    r = await _call("POST", url, "/api/Auth/Login", body={"UserName": username, "Password": password})
    return _token(_json(r, dict))


async def profile(url: str, token: str) -> dict:
    return _json(await _call("GET", url, "/api/Profile", token), dict)


async def list_games(url: str, token: str) -> List[dict]:
    games = _json(await _call("GET", url, "/api/Games", token), list)
    return sorted(
        ({"id": str(g.get("id")).lower(), "title": g.get("title") or ""} for g in games if isinstance(g, dict) and g.get("id")),
        key=lambda g: g["title"].lower(),
    )


_sizes: dict = {}  # LANCommander game id -> (when read, sizes or None)
SIZES_TTL = 600


async def game_sizes(url: str, token: str, lc_ids: List[str]) -> dict:
    """Download and installed size of each game's latest archive, read from LANCommander (kept 10 minutes).
    A game LANCommander has no archive for, or could not answer about, gets None."""
    now = time.monotonic()

    async def one(lc_id: str):
        game = _json(await _call("GET", url, f"/api/Games/{lc_id}", token), dict)
        archives = [a for a in game.get("archives") or [] if isinstance(a, dict)]
        if not archives:
            return None
        latest = max(archives, key=lambda a: str(a.get("createdOn") or ""))
        return {"download": int(latest.get("compressedSize") or 0), "installed": int(latest.get("uncompressedSize") or 0),
                "archive": str(latest.get("id") or "").lower() or None}

    wanted = [i for i in lc_ids if i not in _sizes or now - _sizes[i][0] > SIZES_TTL]
    for lc_id, found in zip(wanted, await asyncio.gather(*(one(i) for i in wanted), return_exceptions=True)):
        if not isinstance(found, BaseException):
            _sizes[lc_id] = (now, found)
    return {i: _sizes[i][1] if i in _sizes else None for i in lc_ids}


async def add_to_library(url: str, token: str, lc_game_id: str) -> None:
    await _call("POST", url, f"/api/Library/AddToLibrary/{lc_game_id}", token)


# ------------------------------------------------------------------ accounts
def _new_password() -> str:
    # One of each kind first: LANCommander's default rules ask for them
    return "Aa1!" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(28))


def _usernames(base: str, fallback: str) -> List[str]:
    """Names to try on LANCommander: the player's own, then two that cannot be taken by someone else."""
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", base or "").strip("_")
    names = [clean, f"{clean}-{fallback}", f"alanbix-{fallback}"] if clean else [f"alanbix-{fallback}"]
    return list(dict.fromkeys(names))


async def _open_account(url: str, usernames: List[str]) -> dict:
    """Registers the first free name. Returns username, password and the session."""
    refusal = ""
    for username in usernames:
        password = _new_password()
        try:
            token = await register(url, username, password)
        except LanCommanderError as exc:
            if exc.code != "refused":
                raise
            refusal = exc.detail
            continue
        return {"username": username, "password": password, **token}
    raise LanCommanderError("refused", refusal)


def _expired(expires_at: Optional[datetime.datetime]) -> bool:
    return not expires_at or expires_at - utcnow() < RENEW_BEFORE


async def player_account(db: Session, config: dict, user: models.User) -> models.LanCommanderAccount:
    """The player's LANCommander account with a session that still holds, opened on first use."""
    url = config["url"]
    account = db.query(models.LanCommanderAccount).filter(models.LanCommanderAccount.user_id == user.id).first()
    if account:
        if _expired(account.expires_at):
            token = await login(url, account.lc_username, account.password)
            account.access_token, account.refresh_token = token["access_token"], token["refresh_token"]
            account.expires_at = token["expires_at"]
            db.commit()
        return account

    opened = await _open_account(url, _usernames(user.username, str(user.id)))
    who = await profile(url, opened["access_token"])
    # The alias is the name games show. Without one the launcher shows "Player" for everybody,
    # so it is always set, to the player's Alanbix name whatever the account is called.
    try:
        await _call("PUT", url, "/api/Profile/ChangeAlias", opened["access_token"], {"Alias": user.username})
    except LanCommanderError as exc:
        logger.info("LANCommander alias not set for user %s: %s", user.id, exc.detail)
    account = models.LanCommanderAccount(
        user_id=user.id,
        lc_user_id=str(who.get("id") or "").lower(),
        lc_username=opened["username"],
        password=opened["password"],
        access_token=opened["access_token"],
        refresh_token=opened["refresh_token"],
        expires_at=opened["expires_at"],
    )
    db.add(account)
    db.commit()
    return account


async def service_token(db: Session, config: dict, fresh: bool = False) -> str:
    """Session of Alanbix's own LANCommander account, used to read the list of games and to run game servers.
    fresh: sign in again, as a session keeps the rights the account had when it was opened."""
    url = config["url"]
    service = config.get("service")
    if service and not fresh and not _expired(_parse(service.get("expires_at"))):
        return service["access_token"]
    if service:
        token = await login(url, service["username"], service["password"])
        service = {**service, **token}
    else:
        service = await _open_account(url, [SERVICE_USERNAME, f"{SERVICE_USERNAME}-{secrets.token_hex(3)}"])
    service["expires_at"] = service["expires_at"].isoformat() if service.get("expires_at") else None
    config["service"] = service
    save_config(db, config)
    return service["access_token"]


def _parse(value) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


# ------------------------------------------------------------------ what a player needs
def needed_games(db: Session, user: models.User) -> List[dict]:
    """Games of the open or running tournaments the player is in, with the tournaments' names."""
    solo = db.query(models.TournamentParticipant.tournament_id).filter(
        models.TournamentParticipant.user_id == user.id)
    in_team = db.query(models.TournamentTeam.tournament_id).join(models.TournamentTeamMember).filter(
        models.TournamentTeamMember.user_id == user.id)
    tournaments = visible_tournaments(db).filter(
        models.Tournament.status.in_(("OPEN", "RUNNING")),
        models.Tournament.game_id.isnot(None),
        models.Tournament.id.in_(solo.union(in_team)),
    ).order_by(models.Tournament.id).all()
    games: dict = {}
    for tournament in tournaments:
        game = tournament.game
        if not game:
            continue
        entry = games.setdefault(game.id, {
            "game_id": game.id,
            "name": game.name,
            "lancommander_id": (game.lancommander_id or "").lower() or None,
            "tournaments": [],
        })
        entry["tournaments"].append(tournament.name)
    return list(games.values())


def finished_games(db: Session, user: models.User) -> dict:
    """Games of the finished tournaments the player was in: game id -> the tournaments' names."""
    solo = db.query(models.TournamentParticipant.tournament_id).filter(
        models.TournamentParticipant.user_id == user.id)
    in_team = db.query(models.TournamentTeam.tournament_id).join(models.TournamentTeamMember).filter(
        models.TournamentTeamMember.user_id == user.id)
    tournaments = visible_tournaments(db).filter(
        models.Tournament.status.in_(("DONE", "CLOSED")),
        models.Tournament.game_id.isnot(None),
        models.Tournament.id.in_(solo.union(in_team)),
    ).order_by(models.Tournament.id).all()
    games: dict = {}
    for tournament in tournaments:
        games.setdefault(tournament.game_id, []).append(tournament.name)
    return games


def lan_games(db: Session) -> List[models.Game]:
    """Every game of the LAN that LANCommander hands out, except one only hidden tournaments use (a surprise)."""
    in_any = {i for (i,) in db.query(models.Tournament.game_id).filter(models.Tournament.game_id.isnot(None))}
    in_visible = {i for (i,) in visible_tournaments(db).with_entities(models.Tournament.game_id)}
    games = db.query(models.Game).filter(models.Game.lancommander_id.isnot(None), models.Game.lancommander_id != "")         .order_by(models.Game.name).all()
    return [g for g in games if g.id in in_visible or g.id not in in_any]


def needed_games_by_player(db: Session) -> dict:
    """The same as needed_games, for every player at once: user id -> their games."""
    tournaments = visible_tournaments(db).filter(
        models.Tournament.status.in_(("OPEN", "RUNNING")),
        models.Tournament.game_id.isnot(None),
    ).order_by(models.Tournament.id).all()
    players: dict = {}
    for tournament in tournaments:
        game = tournament.game
        if not game:
            continue
        user_ids = {p.user_id for p in tournament.participants}
        user_ids |= {m.user_id for team in tournament.teams for m in team.members}
        for user_id in user_ids:
            entry = players.setdefault(user_id, {}).setdefault(game.id, {
                "game_id": game.id,
                "name": game.name,
                "lancommander_id": (game.lancommander_id or "").lower() or None,
                "tournaments": [],
            })
            entry["tournaments"].append(tournament.name)
    return {user_id: list(games.values()) for user_id, games in players.items()}


def install_statuses(db: Session, user_id: int) -> dict:
    rows = db.query(models.LanCommanderInstall).filter(models.LanCommanderInstall.user_id == user_id).all()
    return {row.lc_game_id: row.status for row in rows}


# ------------------------------------------------------------------ webhook
def signature_ok(secret: str, timestamp: str, body: bytes, signature: str) -> bool:
    """LANCommander signs 'timestamp.body' with HMAC-SHA256 and sends 'sha256=<hex>'."""
    if not secret or not timestamp or not signature:
        return False
    try:
        if abs(utcnow().replace(tzinfo=datetime.timezone.utc).timestamp() - int(timestamp)) > WEBHOOK_MAX_AGE:
            return False
    except ValueError:
        return False
    expected = "sha256=" + hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip())


def record_install(db: Session, event: dict) -> Optional[int]:
    """Stores an install outcome. Returns the player's id, or None when the event is not for us."""
    status = INSTALL_EVENTS.get(event.get("eventType"))
    actor, game = str(event.get("actorId") or "").lower(), str(event.get("targetId") or "").lower()
    if not status or not actor or not game:
        return None
    account = db.query(models.LanCommanderAccount).filter(models.LanCommanderAccount.lc_user_id == actor).first()
    if not account:
        return None
    row = db.query(models.LanCommanderInstall).filter(
        models.LanCommanderInstall.user_id == account.user_id,
        models.LanCommanderInstall.lc_game_id == game,
    ).first()
    if row:
        row.status, row.updated_at = status, utcnow()
    else:
        db.add(models.LanCommanderInstall(user_id=account.user_id, lc_game_id=game, status=status))
    db.commit()
    return account.user_id
