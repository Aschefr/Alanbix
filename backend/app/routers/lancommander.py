"""Link with a LANCommander server: admin settings, the player's preparation, the setup script, the webhook."""
import datetime
import json
import os
import re
import secrets
import time as _time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import auth, database, models
from .. import lancommander as lc
from ..websockets import manager as ws_manager

router = APIRouter(prefix="/lancommander", tags=["LANCommander"])

# Codes the setup script trades for a player's session. In memory: a restart only asks for a new code.
PAIRING_TTL = 10 * 60
PAIRING_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I
_pairing_codes: dict[str, tuple[int, float]] = {}  # code -> (user id, expiry)
# Wrong codes from one address: after a few, that address waits
_PAIRING_MAX_FAILURES = 8
_pairing_failures: dict[str, list[float]] = {}
# What Alanbix Pilote says it is doing, shown live on the player's page. In memory, like the codes.
PILOTE_STEPS = ("network", "launcher", "games")
PILOTE_STATES = ("running", "done", "failed", "skipped", "removed")   # removed: taken back by the cleaning after the LAN
_pilote_tokens: dict[str, int] = {}   # report token -> user id
_pilote_progress: dict[int, dict] = {}  # user id -> {steps, updated_at}
PILOTE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static", "pilote")


async def _notify(db: Session, user_id: int, **extra) -> None:
    """Tells the player's own pages, and the administrators' board, that this player's preparation moved."""
    admins = [row[0] for row in db.query(models.User.id).filter(models.User.is_admin == True)]  # noqa: E712
    message = {"type": "lancommander_updated", "user_id": user_id}
    await ws_manager.send_to_users([a for a in admins if a != user_id], message)
    await ws_manager.send_to_user(user_id, {**message, **extra})


def _enabled_config(db: Session) -> dict:
    config = lc.get_config(db)
    if not lc.is_enabled(config):
        raise HTTPException(status_code=404, detail="LANCommander link is off")
    return config


def _failure(exc: lc.LanCommanderError) -> HTTPException:
    status = 502 if exc.code == "unreachable" else 409
    return HTTPException(status_code=status, detail={"code": f"lancommander_{exc.code}", "message": exc.detail})


# ------------------------------------------------------------------ administrators
def _admin_view(config: dict) -> dict:
    return {
        "enabled": config["enabled"],
        "url": config["url"],
        "webhook_secret": config["webhook_secret"],
        "webhook_path": "/lancommander/webhook",
        "webhook_events": sorted(lc.INSTALL_EVENTS),
    }


@router.get("/config")
def get_config(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    return _admin_view(lc.get_config(db))


@router.put("/config")
async def set_config(data: dict, db: Session = Depends(database.get_db),
                     admin: models.User = Depends(auth.get_current_admin)):
    """Saves the address and the switch, then tries the server. A server that does not answer
    does not block the save: the answer says so."""
    config = lc.get_config(db)
    url = lc.clean_url(data.get("url", ""))
    if data.get("url") and not url:
        raise HTTPException(status_code=400, detail={"code": "lancommander_bad_url", "message": "http(s)://host:port expected"})
    if url != config["url"]:
        config["service"] = None  # another server: Alanbix's account there is not this one
    config["url"] = url
    config["enabled"] = bool(data.get("enabled")) and bool(url)
    if not config["webhook_secret"]:
        config["webhook_secret"] = secrets.token_urlsafe(36)
    lc.save_config(db, config)

    result = {**_admin_view(config), "reachable": None, "error": None}
    if lc.is_enabled(config):
        try:
            await lc.service_token(db, config)
            result["reachable"] = True
        except lc.LanCommanderError as exc:
            result["reachable"], result["error"] = False, {"code": f"lancommander_{exc.code}", "message": exc.detail}
    await ws_manager.broadcast({"type": "config_updated"})
    return result


@router.get("/games")
async def list_games(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Alanbix's games with the LANCommander game each is tied to, and the games LANCommander offers."""
    config = _enabled_config(db)
    try:
        available = await lc.list_games(config["url"], await lc.service_token(db, config))
    except lc.LanCommanderError as exc:
        raise _failure(exc)
    games = db.query(models.Game).order_by(models.Game.name).all()
    return {
        "games": [{"id": g.id, "name": g.name, "lancommander_id": g.lancommander_id} for g in games],
        "lancommander_games": available,
    }


@router.put("/games/{game_id}")
async def link_game(game_id: int, data: dict, db: Session = Depends(database.get_db),
                    admin: models.User = Depends(auth.get_current_admin)):
    game = db.query(models.Game).filter(models.Game.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    game.lancommander_id = (str(data.get("lancommander_id") or "").strip().lower()) or None
    db.commit()
    await ws_manager.broadcast({"type": "lancommander_updated"})
    return {"id": game.id, "name": game.name, "lancommander_id": game.lancommander_id}


# A script that said "running" and then went silent for this long is taken as stopped
PILOTE_SILENT_AFTER = 15 * 60


@router.get("/overview")
def overview(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """For the organisers: every player with a linked game to install, and where they stand.
    blocked: an install or a step of Alanbix Pilote failed. running: Alanbix Pilote is at work.
    ready: every linked game is installed. todo: the rest."""
    config = lc.get_config(db)
    if not lc.is_enabled(config):
        return {"enabled": False}
    needed = lc.needed_games_by_player(db)
    installs: dict = {}
    for row in db.query(models.LanCommanderInstall).all():
        installs.setdefault(row.user_id, {})[row.lc_game_id] = row.status
    accounts = {row[0] for row in db.query(models.LanCommanderAccount.user_id)}
    now = datetime.datetime.now(datetime.timezone.utc)
    players = []
    for user in db.query(models.User).filter(models.User.id.in_(list(needed))).order_by(models.User.username).all():
        games = [g for g in needed[user.id] if g["lancommander_id"]]
        if not games:
            continue  # only games installed another way: nothing Alanbix can follow
        statuses = installs.get(user.id, {})
        for game in games:
            game["status"] = statuses.get(game["lancommander_id"], "missing")
        progress = _pilote_progress.get(user.id) or {}
        steps = progress.get("steps") or {}
        try:
            silent = (now - datetime.datetime.fromisoformat(progress["updated_at"])).total_seconds() > PILOTE_SILENT_AFTER
        except (KeyError, ValueError):
            silent = True
        installed = sum(1 for g in games if g["status"] == "installed")
        failed_games = [g["name"] for g in games if g["status"] == "failed"]
        failed_steps = [name for name in PILOTE_STEPS if steps.get(name, {}).get("state") == "failed"]
        # A failed step counts even with every game installed: without the network step, the others may not see them
        if failed_games or failed_steps:
            state = "blocked"
        elif installed == len(games):
            state = "ready"
        elif not silent and any(v.get("state") == "running" for v in steps.values()):
            state = "running"
        else:
            state = "todo"
        players.append({
            "user_id": user.id, "username": user.username, "seat_id": user.seat_id, "team_name": user.team_name,
            "state": state, "account": user.id in accounts,
            "installed": installed, "total": len(games),
            "failed_games": failed_games, "failed_steps": failed_steps,
            "steps": steps,
            "games": [{"name": g["name"], "status": g["status"]} for g in games],
        })
    order = {"blocked": 0, "running": 1, "todo": 2, "ready": 3}
    players.sort(key=lambda p: (order[p["state"]], p["username"].lower()))
    return {"enabled": True, "players": players,
            "counts": {state: sum(1 for p in players if p["state"] == state) for state in order}}


# ------------------------------------------------------------------ players
@router.get("/me")
def my_preparation(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """What the player has left to do: their LANCommander account and the games of their tournaments."""
    config = lc.get_config(db)
    if not lc.is_enabled(config):
        return {"enabled": False}
    account = db.query(models.LanCommanderAccount).filter(models.LanCommanderAccount.user_id == user.id).first()
    statuses = lc.install_statuses(db, user.id)
    games = lc.needed_games(db, user)
    for game in games:
        # 'unlinked': the organisers have not tied this game to LANCommander, it is installed another way
        game["status"] = statuses.get(game["lancommander_id"], "missing") if game["lancommander_id"] else "unlinked"
    return {
        "enabled": True,
        "server_url": config["url"],
        "account": {"username": account.lc_username} if account else None,
        "games": games,
        "pilote": _pilote_progress.get(user.id),
    }


@router.post("/pairing")
async def new_pairing_code(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """A short code for the setup script. Opens the player's LANCommander account if needed."""
    config = _enabled_config(db)
    try:
        await lc.player_account(db, config, user)
    except lc.LanCommanderError as exc:
        raise _failure(exc)
    return {"code": _new_code(user.id), "expires_in": PAIRING_TTL}


def _new_code(user_id: int) -> str:
    """A fresh code for this player; their previous one stops working."""
    now = _time.monotonic()
    for code in [c for c, (uid, expiry) in _pairing_codes.items() if uid == user_id or expiry < now]:
        _pairing_codes.pop(code, None)
    code = "".join(secrets.choice(PAIRING_ALPHABET) for _ in range(8))
    _pairing_codes[code] = (user_id, now + PAIRING_TTL)
    return f"{code[:4]}-{code[4:]}"


@router.post("/pilote")
async def download_pilote(data: dict, db: Session = Depends(database.get_db),
                          user: models.User = Depends(auth.get_current_user)):
    """Alanbix Pilote for the player's system, already holding this server's address and a fresh code."""
    config = _enabled_config(db)
    origin = str(data.get("origin") or "").rstrip("/")
    lang = str(data.get("lang") or "")
    # Both values end up inside a script: nothing but an address and a language code may get in
    if not re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:\d{1,5})?", origin) or not re.fullmatch(r"[a-z]{2}", lang or "fr"):
        raise HTTPException(status_code=400, detail={"code": "lancommander_bad_url"})
    if data.get("platform") != "windows":
        raise HTTPException(status_code=400, detail={"code": "pilote_platform_unknown"})
    try:
        await lc.player_account(db, config, user)
    except lc.LanCommanderError as exc:
        raise _failure(exc)
    with open(os.path.join(PILOTE_DIR, "alanbix-pilote.ps1"), encoding="utf-8") as f:
        script = f.read()
    with open(os.path.join(PILOTE_DIR, "texts.ps1"), encoding="utf-8") as f:
        texts = f.read()
    # The texts are kept in their own file and go back in place of their marker line
    script = "\n".join(texts.rstrip("\n") if line.startswith("#__TEXTS__#") else line for line in script.splitlines()) + "\n"
    script = script.replace("__ALANBIX_URL__", origin).replace("__CODE__", _new_code(user.id)).replace("__LANG__", lang or "fr")
    with open(os.path.join(PILOTE_DIR, "windows-header.cmd"), encoding="utf-8") as f:
        header = f.read()
    # cmd.exe wants Windows line ends
    content = "\r\n".join((header + script).splitlines()) + "\r\n"
    return {"filename": "Alanbix-Pilote.cmd", "content": content, "expires_in": PAIRING_TTL}


@router.post("/setup")
async def redeem_pairing_code(data: dict, request: Request, db: Session = Depends(database.get_db)):
    """Called by the setup script, without a login: the code stands for the player, once."""
    config = _enabled_config(db)
    client_ip = request.client.host if request.client else "unknown"
    now = _time.monotonic()
    failures = [t for t in _pairing_failures.get(client_ip, []) if now - t < PAIRING_TTL]
    if len(failures) >= _PAIRING_MAX_FAILURES:
        raise HTTPException(status_code=429, detail={"code": "too_many_attempts"})
    code = "".join(ch for ch in str(data.get("code") or "").upper() if ch in PAIRING_ALPHABET)
    user_id, expiry = _pairing_codes.pop(code, (None, 0))
    user = db.query(models.User).filter(models.User.id == user_id).first() if user_id and expiry >= now else None
    if not user:
        _pairing_failures[client_ip] = failures + [now]
        raise HTTPException(status_code=404, detail={"code": "pairing_code_unknown"})

    try:
        account = await lc.player_account(db, config, user)
        games = [g for g in lc.needed_games(db, user) if g["lancommander_id"]]
        for game in games:
            # LANCommander only hands the launcher the games of the player's library
            await lc.add_to_library(config["url"], account.access_token, game["lancommander_id"])
    except lc.LanCommanderError as exc:
        _pairing_codes[code] = (user.id, expiry)  # the script may try again with the same code
        raise _failure(exc)
    for token in [t for t, uid in _pilote_tokens.items() if uid == user.id]:
        _pilote_tokens.pop(token, None)
    report_token = secrets.token_urlsafe(24)
    _pilote_tokens[report_token] = user.id
    _pilote_progress[user.id] = {"steps": {}, "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    await _notify(db, user.id, paired=True)
    return {
        "server_url": config["url"],
        "username": user.username,
        "report_token": report_token,
        "token": {
            "access_token": account.access_token,
            "refresh_token": account.refresh_token,
            "expiration": account.expires_at.replace(tzinfo=datetime.timezone.utc).isoformat() if account.expires_at else None,
        },
        "games": [{"id": g["lancommander_id"], "name": g["name"]} for g in games],
    }


@router.post("/progress")
async def pilote_progress(data: dict, db: Session = Depends(database.get_db)):
    """Alanbix Pilote tells where it is. Only the token it received with the player's session is accepted."""
    user_id = _pilote_tokens.get(str(data.get("token") or ""))
    if not user_id:
        raise HTTPException(status_code=404, detail={"code": "pilote_token_unknown"})
    step, state = data.get("step"), data.get("state")
    if step not in PILOTE_STEPS or state not in PILOTE_STATES:
        raise HTTPException(status_code=400, detail={"code": "pilote_progress_invalid"})
    progress = _pilote_progress.setdefault(user_id, {"steps": {}})
    progress["steps"][step] = {"state": state, "detail": str(data.get("detail") or "")[:120]}
    progress["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    await _notify(db, user_id)
    return {"ok": True}


# ------------------------------------------------------------------ LANCommander
@router.post("/webhook")
async def webhook(request: Request, db: Session = Depends(database.get_db)):
    """Install outcomes reported by LANCommander. Only its signature lets a call in."""
    config = _enabled_config(db)
    body = await request.body()
    if not lc.signature_ok(config["webhook_secret"], request.headers.get("X-LANCommander-Timestamp", ""),
                           body, request.headers.get("X-LANCommander-Signature", "")):
        raise HTTPException(status_code=401, detail="Bad signature")
    try:
        event = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="Not JSON")
    user_id = lc.record_install(db, event) if isinstance(event, dict) else None
    if user_id:
        await _notify(db, user_id)
    return {"ok": True}
