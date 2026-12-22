"""Link with a LANCommander server: admin settings, the player's preparation, the setup script, the webhook."""
import datetime
import hashlib
import json
import re
import secrets
import time as _time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import auth, database, models
from .. import lancommander as lc
from .. import lancommander_check
from .. import lancommander_share
from .. import pilote
from ..clock import utcnow
from ..websockets import manager as ws_manager

router = APIRouter(prefix="/lancommander", tags=["LANCommander"])

# Codes the setup script trades for a player's session. In memory: a restart only asks for a new code.
PAIRING_TTL = 10 * 60
PAIRING_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I
_pairing_codes: dict[str, tuple[int, float]] = {}  # code -> (user id, expiry)
# Wrong codes from one address: after a few, that address waits
_PAIRING_MAX_FAILURES = 8
_pairing_failures: dict[str, list[float]] = {}
# Codes that were handed out and are used up, replaced or too old. A downloaded file started again sends one:
# that is no guess, and does not count against its address (which may be a whole LAN behind one proxy).
_SPENT_KEPT = 5000
_spent_codes: dict[str, float] = {}   # code -> when it stopped working
# A PC without a valid code asks for the player's agreement instead: Alanbix Pilote opens the player's page with
# the request's id, the page shows the word the window shows, the signed-in player agrees. In memory too.
APPROVAL_WORD_LENGTH = 4
# Wrong words typed on the player's page before the request is refused
APPROVAL_WORD_TRIES = 5
_APPROVAL_MAX_PER_ADDRESS = 60   # a whole LAN may come through one proxy address
_APPROVAL_MAX = 3000
_approvals: dict[str, dict] = {}   # request id -> {word, expiry, address, state: pending/approved/refused, user_id}
# A PC that was set up keeps a token and comes back without a code (table lancommander_pc_links)
LINK_DAYS = 30
_LINKS_PER_PLAYER = 5
# What Alanbix Pilote says it is doing, shown live on the player's page. In memory, like the codes.
PILOTE_STEPS = ("network", "launcher", "games")
PILOTE_STATES = ("running", "done", "failed", "skipped", "removed")   # removed: taken back by the cleaning after the LAN
_pilote_tokens: dict[str, int] = {}   # report token -> user id


def forget_pilote_tokens(user_id: int):
    """End the Pilote report tokens of an account (password reset)."""
    for token in [t for t, uid in _pilote_tokens.items() if uid == user_id]:
        _pilote_tokens.pop(token, None)
_pilote_progress: dict[int, dict] = {}  # user id -> {steps, updated_at}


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


@router.get("/check")
async def check_link(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """The link looked over before the LAN, line by line: server, launchers, games, webhook, game servers."""
    return {"lines": await lancommander_check.check(db, _enabled_config(db))}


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
    # The other games of the LAN, with the player's finished tournaments on them
    mine = {g["game_id"] for g in games}
    finished = lc.finished_games(db, user)
    other_games = [{
        "game_id": game.id,
        "name": game.name,
        "lancommander_id": game.lancommander_id.lower(),
        "finished_tournaments": finished.get(game.id, []),
        "status": statuses.get(game.lancommander_id.lower(), "missing"),
    } for game in lc.lan_games(db) if game.id not in mine]
    return {
        "enabled": True,
        "server_url": config["url"],
        "account": {"username": account.lc_username} if account else None,
        # Alanbix Pilote opens on this PC from an alanbix-pilote:// link: the page may offer direct buttons
        "pilote_link": bool(account and account.pilote_link),
        "games": games,
        "other_games": other_games,
        "pilote": _pilote_progress.get(user.id),
        # Game sharing between PCs: per game where this player's copy came from and what they share,
        # how many PCs share it right now; and the games disk Alanbix Pilote saw
        "share": lancommander_share.page_view(db, user.id),
        "disk": {"total": account.disk_total, "free": account.disk_free,
                 "at": account.disk_at.isoformat() + "Z" if account.disk_at else None} if account and account.disk_total else None,
    }


@router.get("/me/sizes")
async def my_game_sizes(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Download and installed size of every game of the LAN, from LANCommander. Apart from /me: a slow
    LANCommander must not hold the page."""
    config = lc.get_config(db)
    if not lc.is_enabled(config):
        return {"sizes": {}}
    ids = [g.lancommander_id.lower() for g in lc.lan_games(db)]
    try:
        token = await lc.service_token(db, config)
        return {"sizes": await lc.game_sizes(config["url"], token, ids)}
    except lc.LanCommanderError:
        return {"sizes": {}}


@router.post("/pairing")
async def new_pairing_code(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """A short code for the setup script. Opens the player's LANCommander account if needed."""
    config = _enabled_config(db)
    try:
        await lc.player_account(db, config, user)
    except lc.LanCommanderError as exc:
        raise _failure(exc)
    return {"code": _new_code(user.id), "expires_in": PAIRING_TTL}


def _spend(code: str) -> None:
    _spent_codes[code] = _time.monotonic()
    while len(_spent_codes) > _SPENT_KEPT:
        _spent_codes.pop(next(iter(_spent_codes)))


def _new_code(user_id: int) -> str:
    """A fresh code for this player; their previous one stops working."""
    now = _time.monotonic()
    for code in [c for c, (uid, expiry) in _pairing_codes.items() if uid == user_id or expiry < now]:
        _pairing_codes.pop(code, None)
        _spend(code)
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
    platform = data.get("platform")
    if platform not in pilote.PLATFORMS:
        raise HTTPException(status_code=400, detail={"code": "pilote_platform_unknown"})
    try:
        await lc.player_account(db, config, user)
    except lc.LanCommanderError as exc:
        raise _failure(exc)
    filename, content = pilote.build(platform, origin, _new_code(user.id), lang or "fr")
    return {"filename": filename, "content": content, "expires_in": PAIRING_TTL}


def _link_hash(token) -> str:
    return hashlib.sha256(str(token or "").encode("utf-8")).hexdigest()


def _live_approvals() -> dict:
    now = _time.monotonic()
    for request_id in [r for r, a in _approvals.items() if a["expiry"] < now]:
        _approvals.pop(request_id, None)
    return _approvals


def _new_link(db: Session, user_id: int) -> str:
    """The token this PC keeps. A player's oldest PCs give way past a few."""
    token = secrets.token_urlsafe(32)
    db.add(models.LanCommanderPcLink(user_id=user_id, token_hash=_link_hash(token)))
    db.commit()
    rows = db.query(models.LanCommanderPcLink).filter(models.LanCommanderPcLink.user_id == user_id) \
        .order_by(models.LanCommanderPcLink.used_at.desc(), models.LanCommanderPcLink.id.desc()).all()
    for row in rows[_LINKS_PER_PLAYER:]:
        db.delete(row)
    db.commit()
    return token


@router.post("/approval")
async def ask_approval(request: Request, db: Session = Depends(database.get_db)):
    """Called by the setup script, without a login, when it holds no valid code: the id of a request the
    signed-in player will agree to on their page, and the word both sides show."""
    _enabled_config(db)
    address = request.client.host if request.client else "unknown"
    live = _live_approvals()
    if len(live) >= _APPROVAL_MAX or sum(1 for a in live.values() if a["address"] == address) >= _APPROVAL_MAX_PER_ADDRESS:
        raise HTTPException(status_code=429, detail={"code": "too_many_attempts"})
    request_id = secrets.token_urlsafe(24)
    word = "".join(secrets.choice(PAIRING_ALPHABET) for _ in range(APPROVAL_WORD_LENGTH))
    live[request_id] = {"word": word, "expiry": _time.monotonic() + PAIRING_TTL, "address": address, "state": "pending", "user_id": None}
    return {"request": request_id, "word": word, "expires_in": PAIRING_TTL}


@router.get("/approval/{request_id}")
async def read_approval(request_id: str, db: Session = Depends(database.get_db),
                        user: models.User = Depends(auth.get_current_user)):
    """Whether the request still waits. The word is never sent to the page: the player types the one
    Alanbix Pilote's window shows, so a request started on someone else's PC cannot be approved by a click."""
    _enabled_config(db)
    approval = _live_approvals().get(request_id)
    if not approval or approval["state"] != "pending":
        raise HTTPException(status_code=404, detail={"code": "approval_unknown"})
    return {"pending": True, "word_length": APPROVAL_WORD_LENGTH}


@router.post("/approval/{request_id}")
async def answer_approval(request_id: str, data: dict, db: Session = Depends(database.get_db),
                          user: models.User = Depends(auth.get_current_user)):
    """The signed-in player agrees (or not) to the PC that shows this request's word."""
    config = _enabled_config(db)
    approval = _live_approvals().get(request_id)
    if not approval or approval["state"] != "pending":
        raise HTTPException(status_code=404, detail={"code": "approval_unknown"})
    if not data.get("approve"):
        approval["state"] = "refused"
        return {"state": "refused"}
    typed = str(data.get("word") or "").strip().upper()
    if not secrets.compare_digest(typed.encode(), approval["word"].encode()):
        approval["tries"] = approval.get("tries", 0) + 1
        left = APPROVAL_WORD_TRIES - approval["tries"]
        if left <= 0:
            approval["state"] = "refused"
            raise HTTPException(status_code=404, detail={"code": "approval_unknown"})
        raise HTTPException(status_code=400, detail={"code": "approval_word_wrong", "left": left})
    try:
        await lc.player_account(db, config, user)
    except lc.LanCommanderError as exc:
        raise _failure(exc)
    approval["state"], approval["user_id"] = "approved", user.id
    return {"state": "approved"}


@router.post("/unlink")
async def forget_pc(data: dict, db: Session = Depends(database.get_db)):
    """Called by the setup script when its cleaning removes the launcher: this PC's token stops working, and its
    alanbix-pilote:// links, removed with the launcher, are no longer offered on the player's page."""
    rows = db.query(models.LanCommanderPcLink).filter(models.LanCommanderPcLink.token_hash == _link_hash(data.get("link")))
    for row in rows.all():
        db.query(models.LanCommanderAccount).filter(models.LanCommanderAccount.user_id == row.user_id) \
            .update({models.LanCommanderAccount.pilote_link: False})
    rows.delete()
    db.commit()
    return {"ok": True}


@router.post("/setup")
async def redeem_pairing_code(data: dict, request: Request, db: Session = Depends(database.get_db)):
    """Called by the setup script, without a login. What stands for the player is one of: the code of the
    downloaded file (once), the token of a PC already set up ("link"), a request the player agreed to on
    their page ("request": the answer is {"pending": true} until they do)."""
    config = _enabled_config(db)
    client_ip = request.client.host if request.client else "unknown"
    now = _time.monotonic()
    failures = [t for t in _pairing_failures.get(client_ip, []) if now - t < PAIRING_TTL]
    code, expiry, link, approval = "", 0, None, None
    user_id = None
    if data.get("link"):
        link = db.query(models.LanCommanderPcLink).filter(models.LanCommanderPcLink.token_hash == _link_hash(data["link"])).first()
        if link and link.used_at and (utcnow() - link.used_at).days >= LINK_DAYS:
            db.delete(link)
            db.commit()
            link = None
        user_id = link.user_id if link else None
    elif data.get("request"):
        approval = _live_approvals().get(str(data["request"]))
        if approval and approval["state"] == "pending":
            return {"pending": True}
        if approval and approval["state"] == "refused":
            _approvals.pop(str(data["request"]), None)
            raise HTTPException(status_code=403, detail={"code": "pairing_refused"})
        user_id = approval["user_id"] if approval else None
    else:
        # Only the short code can be guessed: the wait after wrong ones guards it, and nothing else
        if len(failures) >= _PAIRING_MAX_FAILURES:
            raise HTTPException(status_code=429, detail={"code": "too_many_attempts"})
        code = "".join(ch for ch in str(data.get("code") or "").upper() if ch in PAIRING_ALPHABET)
        user_id, expiry = _pairing_codes.pop(code, (None, 0))
        if user_id and expiry < now:
            _spend(code)
            user_id = None
    user = db.query(models.User).filter(models.User.id == user_id).first() if user_id else None
    if not user:
        if code and code not in _spent_codes:
            _pairing_failures[client_ip] = failures + [now]
        raise HTTPException(status_code=404, detail={"code": "pairing_code_spent" if code in _spent_codes else "pairing_code_unknown"})

    try:
        account = await lc.player_account(db, config, user)
        games = [g for g in lc.needed_games(db, user) if g["lancommander_id"]]
        for game in games:
            # LANCommander only hands the launcher the games of the player's library
            await lc.add_to_library(config["url"], account.access_token, game["lancommander_id"])
    except lc.LanCommanderError as exc:
        if code:
            _pairing_codes[code] = (user.id, expiry)  # the script may try again with the same code
        raise _failure(exc)
    if code:
        _spend(code)
    if approval:
        _approvals.pop(str(data["request"]), None)   # agreed to once, used once
    if link:
        link.used_at = utcnow()
        db.commit()
        link_token = str(data["link"])
    else:
        link_token = _new_link(db, user.id)
    for token in [t for t, uid in _pilote_tokens.items() if uid == user.id]:
        _pilote_tokens.pop(token, None)
    report_token = secrets.token_urlsafe(24)
    _pilote_tokens[report_token] = user.id
    # A run opened from an alanbix-pilote:// link (one game to install, room to free) leaves the steps of the
    # PC's last full run on the player's page
    if data.get("purpose") != "request" or user.id not in _pilote_progress:
        _pilote_progress[user.id] = {"steps": {}, "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    await _notify(db, user.id, paired=True)
    # Every game of the LAN: what a link may ask to install, and, on "Free up space", the games whose
    # tournaments are over for this player come first
    mine = {g["game_id"] for g in lc.needed_games(db, user)}
    finished = lc.finished_games(db, user)
    return {
        "server_url": config["url"],
        # The address the launcher keeps: the frontal when the organiser runs one (its own game downloads may then
        # come from a PC of the LAN), else LANCommander. Alanbix Pilote itself always talks to LANCommander.
        "launcher_url": lc.launcher_url(config),
        # The organiser turned game sharing between PCs off: Alanbix Pilote does not offer it
        "sharing": config["share_mode"] != "off",
        "username": user.username,
        "report_token": report_token,
        "link": link_token,   # kept by this PC: with it, it comes back without a code
        "token": {
            "access_token": account.access_token,
            "refresh_token": account.refresh_token,
            "expiration": account.expires_at.replace(tzinfo=datetime.timezone.utc).isoformat() if account.expires_at else None,
        },
        "games": [{"id": g["lancommander_id"], "name": g["name"]} for g in games],
        "lan_games": [{"id": g.lancommander_id.lower(), "name": g.name, "finished": g.id in finished and g.id not in mine}
                      for g in lc.lan_games(db)],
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


@router.post("/pilote-link")
async def pilote_link(data: dict, db: Session = Depends(database.get_db)):
    """Alanbix Pilote declared its alanbix-pilote:// links on the player's PC, or took them back. Only the token
    it received with the player's session is accepted, as for its progress."""
    user_id = _pilote_tokens.get(str(data.get("token") or ""))
    if not user_id:
        raise HTTPException(status_code=404, detail={"code": "pilote_token_unknown"})
    account = db.query(models.LanCommanderAccount).filter(models.LanCommanderAccount.user_id == user_id).first()
    if account:
        account.pilote_link = bool(data.get("declared"))
        db.commit()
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
