"""
The LANCommander link, looked over before the LAN: what an organiser would otherwise find out with the
first player. Each line is {key, state, params}; the texts are the interface's (lc_check_<key>_<state>).

state: ok, warn (works, but something will bite), fail (does not work), info (nothing to do yet).
"""
import ipaddress
from typing import List
from urllib.parse import urlparse

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import lancommander as lc
from . import lancommander_frontal as frontal
from . import lancommander_servers as servers
from . import models


def _line(key: str, state: str, **params) -> dict:
    return {"key": key, "state": state, "params": params}


def _only_this_machine(url: str) -> bool:
    """An address players' PCs would read as themselves."""
    host = urlparse(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


async def _launcher_source(url: str, platform: str) -> str:
    """'stored' on the LANCommander server, 'internet' (it sends players to fetch it elsewhere) or 'missing'."""
    try:
        async with lc._client() as client:
            async with client.stream("GET", f"{url}/api/Launcher/Download", timeout=lc.TIMEOUT,
                                     params={"platform": platform, "architecture": "x64"}) as response:
                if response.status_code == 200:
                    return "stored"
                return "internet" if 300 <= response.status_code < 400 else "missing"
    except httpx.HTTPError:
        return "missing"


async def _has_join_action(url: str, token: str, lc_game_id: str) -> bool:
    game = lc._json(await lc._call("GET", url, f"/api/Games/{lc_game_id}", token), dict)
    return any(isinstance(a, dict) and a.get("type") == 3 and "{ServerHost}" in (a.get("arguments") or "")
               for a in game.get("actions") or [])


async def _check_frontal(frontal_url: str) -> dict:
    """Send a session-less GET for a sentinel game download through the frontal:
    Caddy matches @download, forwards X-Alanbix-Probe to /lancommander/frontal/check (which replies 204),
    and relays to LANCommander (which replies 401 immediately, zero bytes transferred)."""
    token = frontal.begin_probe()
    try:
        async with lc._client() as client:
            async with client.stream(
                "GET",
                f"{frontal_url}/api/Games/{frontal.PROBE_UUID}/Download",
                headers={frontal.PROBE_HEADER: token},
                follow_redirects=False,
                timeout=lc.TIMEOUT,
            ) as response:
                status = response.status_code
    except httpx.HTTPError:
        return _line("frontal", "fail", reason="unreachable", url=frontal_url)
    finally:
        seen = frontal.end_probe(token)
    if not seen:
        return _line("frontal", "fail", reason="not_checking", url=frontal_url)
    if status >= 500:
        return _line("frontal", "fail", reason="upstream", url=frontal_url)
    return _line("frontal", "ok", url=frontal_url)


async def check(db: Session, config: dict) -> List[dict]:
    url = config["url"]
    try:
        token = await lc.service_token(db, config)
        available = {g["id"] for g in await lc.list_games(url, token)}
    except lc.LanCommanderError as exc:
        # Nothing else can be looked at without the server
        return [_line("server", "fail", reason=exc.code)]
    lines = [_line("server", "ok")]
    if _only_this_machine(url):
        lines.append(_line("address", "warn", url=url))

    for platform in ("Windows", "Linux"):
        source = await _launcher_source(url, platform)
        lines.append(_line("launcher", {"stored": "ok", "internet": "warn", "missing": "warn"}[source],
                           platform=platform, source=source))

    # Games: the ones tournaments need, tied or not, and ties to a game LANCommander no longer has
    used = db.query(models.Game).join(models.Tournament).filter(
        models.Tournament.status.in_(("OPEN", "RUNNING"))).distinct().order_by(models.Game.name).all()
    linked = db.query(models.Game).filter(models.Game.lancommander_id.isnot(None)).order_by(models.Game.name).all()
    unlinked = [g.name for g in used if not g.lancommander_id]
    gone = [g.name for g in linked if g.lancommander_id.lower() not in available]
    if gone:
        lines.append(_line("games_gone", "fail", games=", ".join(gone)))
    if unlinked:
        lines.append(_line("games", "warn", games=", ".join(unlinked)))
    elif not linked:
        lines.append(_line("games", "info"))
    else:
        lines.append(_line("games", "ok", count=len(linked)))

    # The webhook: seen working once an install has been reported
    last = db.query(func.max(models.LanCommanderInstall.updated_at)).scalar()
    lines.append(_line("webhook", "ok", when=last.replace(microsecond=0).isoformat() + "Z") if last else _line("webhook", "info"))

    # The frontal (Full sharing level): probe it before the servers block (which may return early)
    if config.get("share_mode") == "full" and config.get("frontal_url"):
        frontal_url = config["frontal_url"]
        if _only_this_machine(frontal_url):
            lines.append(_line("address", "warn", url=frontal_url))
        lines.append(await _check_frontal(frontal_url))

    # Game servers for the matches
    try:
        pool = await servers.list_servers(db, config)
    except servers.ServerError as exc:
        lines.append(_line("servers", "info" if exc.code == "forbidden" else "warn",
                           reason=exc.code, account=(config.get("service") or {}).get("username") or lc.SERVICE_USERNAME))
        return lines
    served = [g for g in linked if any(s["lc_game_id"] == g.lancommander_id.lower() for s in pool)]
    if not served:
        lines.append(_line("servers", "info", reason="none"))
        return lines
    lines.append(_line("servers", "ok", count=sum(1 for s in pool if any(s["lc_game_id"] == g.lancommander_id.lower() for g in served)),
                       games=", ".join(g.name for g in served)))
    token = await lc.service_token(db, config)
    without_join = []
    for game in served:
        try:
            if not await _has_join_action(url, token, game.lancommander_id.lower()):
                without_join.append(game.name)
        except lc.LanCommanderError:
            without_join.append(game.name)
    lines.append(_line("join", "warn", games=", ".join(without_join)) if without_join else _line("join", "ok"))
    return lines
