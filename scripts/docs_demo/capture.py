"""Takes the documentation screenshots from a demo server started with run.py.

    python scripts/docs_demo/capture.py fr            # all of them, into screenshots/fr/
    python scripts/docs_demo/capture.py en dashboard  # only one

Light theme, 1440x900 on desktop. Needs `pip install playwright pillow` and a browser
(`playwright install chromium`, or point CHROMIUM_PATH at an existing one).

The screenshots of the optional LANCommander link come last: the link is switched on for them (against the
stand-in server run.py starts) and off again. They leave notifications behind: start run.py again before
taking the other screenshots anew.

The Alanbix Pilote window pictures (pilote_*.png) are not taken here: they come from a real window on Windows,
run with -Simulation -NetworkAnswer skip -ShareOn 127.0.0.1 against a test LANCommander and invented accounts.
"""
import hashlib
import hmac
import io
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from PIL import Image
from playwright.sync_api import Error as PlaywrightError, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PORTS = {"fr": 41590, "en": 41591}
PASSWORD = "demo-only-password"
DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 412, "height": 892}
# The stand-in LANCommander of the demo (mock_lancommander.py, inside the demo container)
LC_URL = "http://lancommander.lan:1337"
LC_GAMES = {"Iron Arena": "6f1c2a10-0000-4000-8000-000000000001", "Neon Drift": "6f1c2a10-0000-4000-8000-000000000002",
            "Goal Rush": "6f1c2a10-0000-4000-8000-000000000003", "Kart Frenzy": "6f1c2a10-0000-4000-8000-000000000004"}
LC_SHOTS = {"lancommander_preparation", "lancommander_join", "lancommander_settings", "lancommander_regie",
            "spectator_matches", "mobile_lancommander_preparation", "lancommander_share_level"}
# Game sharing between the PCs: who keeps a copy of what (invented LAN addresses, never shown in the pictures)
SHARERS = {"PixelHunter": ("10.0.0.21", ["Iron Arena", "Neon Drift"]), "LaserCat": ("10.0.0.22", ["Iron Arena", "Kart Frenzy"]),
           "ShadowNinja": ("10.0.0.23", ["Iron Arena", "Kart Frenzy"]), "IcePhoenix": ("10.0.0.24", ["Goal Rush"])}
GB = 1024 ** 3
# Where PixelHunter's copies came from and how often he sent them on: what only the relays' transfers write
SHARE_ROWS = """
from app import database, models
db = database.SessionLocal()
uid = lambda name: db.query(models.User.id).filter(models.User.username == name).scalar()
for game, via, source, uploads in %s:
    row = db.query(models.LanCommanderCopy).filter(models.LanCommanderCopy.user_id == uid("PixelHunter"),
                                                   models.LanCommanderCopy.lc_game_id == game).first()
    row.via, row.source_user_id, row.uploads = via, uid(source) if source else None, uploads
db.commit()
"""


def token(base, name):
    data = urllib.parse.urlencode({"username": name, "password": PASSWORD}).encode()
    req = urllib.request.Request(base + "/token", data=data, headers={"Accept": "application/json"})
    return json.load(urllib.request.urlopen(req))["access_token"]


def api(base, tok, path):
    req = urllib.request.Request(base + path, headers={"Accept": "application/json", "Authorization": "Bearer " + tok})
    return json.load(urllib.request.urlopen(req))


def call(base, tok, method, path, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method, headers={
        "Accept": "application/json", "Content-Type": "application/json",
        **({"Authorization": "Bearer " + tok} if tok else {}), **(headers or {})})
    with urllib.request.urlopen(req) as res:
        raw = res.read()
    return json.loads(raw) if raw else None


def lancommander_on(base, lang):
    """Switches the LANCommander link on and plays a LAN under way: games tied, players at various stages
    of Alanbix Pilote, one match on a game server and one on an address typed by hand."""
    admin = token(base, "Admin")
    secret = call(base, admin, "PUT", "/lancommander/config", {"enabled": True, "url": LC_URL})["webhook_secret"]
    games = {g["name"]: g["id"] for g in api(base, admin, "/tournaments/games")}
    for name, lc_id in LC_GAMES.items():
        call(base, admin, "PUT", f"/lancommander/games/{games[name]}", {"lancommander_id": lc_id})
    call(base, admin, "PUT", f"/lancommander/games/{games['Iron Arena']}/servers",
         {"commands": 'hostname "{tournament} : {match}"\nmaxplayers {players}'})

    def installed(player, game):
        """What LANCommander reports once a game is installed, signed as it signs it."""
        body = json.dumps({"eventType": "launcher.game.install.completed", "targetId": LC_GAMES[game],
                           "actorId": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{player}.lancommander.demo"))}).encode()
        stamp = str(int(time.time()))
        signature = "sha256=" + hmac.new(secret.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
        req = urllib.request.Request(base + "/lancommander/webhook", data=body, method="POST", headers={
            "Content-Type": "application/json", "X-LANCommander-Timestamp": stamp, "X-LANCommander-Signature": signature})
        urllib.request.urlopen(req).read()

    # Alanbix Pilote, as each player's PC would report it: (network, launcher, games), then the games installed
    stages = {
        "PixelHunter": (("done", "done", "done"), "all"),
        "LaserCat": (("done", "done", "done"), "all"),
        "ShadowNinja": (("done", "done", "done"), "all"),
        "BlazeRunner": (("done", "done", "running"), "first"),
        "NightHawk": (("failed", None, None), None),
        "IcePhoenix": (("skipped", "done", "done"), "all"),
    }
    report = {}
    for player, (steps, games_done) in stages.items():
        tok = token(base, player)
        code = call(base, tok, "POST", "/lancommander/pairing")["code"]
        setup = call(base, None, "POST", "/lancommander/setup", {"code": code})
        report[player] = setup["report_token"]
        for step, state in zip(("network", "launcher", "games"), steps):
            if state:
                call(base, None, "POST", "/lancommander/progress", {"token": setup["report_token"], "step": step, "state": state})
        wanted = [g["name"] for g in setup["games"]]
        for game in (wanted if games_done == "all" else wanted[:1] if games_done == "first" else []):
            installed(player, game)

    # Their Alanbix Pilote windows report the copies they keep for the LAN, as the relay does
    for player, (address, kept) in SHARERS.items():
        copies = [{"game": LC_GAMES[g], "sha256": hashlib.sha256(g.encode()).hexdigest(), "size": (3 + i) * GB}
                  for i, g in enumerate(kept)]
        call(base, None, "POST", "/lancommander/share/state", {"token": report[player], "url": f"http://{address}:47200",
             "copies": copies, "disk": {"total": 1000 * GB, "free": 412 * GB}})
    rows = [(LC_GAMES["Iron Arena"], "lan", "LaserCat", 2), (LC_GAMES["Neon Drift"], "server", None, 0)]
    subprocess.run(["docker", "exec", "-i", "-w", "/app", "-e", "PYTHONPATH=/app", f"alanbix_docs_{lang}", "python", "-"],
                   input=(SHARE_ROWS % repr(rows)).encode(), check=True)

    # Game servers: PixelHunter's match on a LANCommander server, another one on an address typed by hand
    if api(base, admin, "/lancommander/match-servers")["servers"]:
        return   # already given by an earlier run of this script
    waiting = api(base, admin, "/lancommander/servers")["waiting"]
    mine = next((w for w in waiting if w["has_servers"] and "PixelHunter" in w["label"]), None)
    if mine:
        call(base, admin, "POST", "/lancommander/match-servers", {k: mine[k] for k in ("tournament_id", "s", "r", "m")})
    other = next((w for w in waiting if not w["has_servers"]), None)
    if other:
        call(base, admin, "POST", "/lancommander/match-servers",
             {**{k: other[k] for k in ("tournament_id", "s", "r", "m")}, "address": "192.168.1.60:7777"})


def lancommander_off(base):
    call(base, token(base, "Admin"), "PUT", "/lancommander/config", {"enabled": False, "url": LC_URL})


class Shots:
    def __init__(self, browser, base, lang, only):
        self.browser, self.base, self.lang, self.only = browser, base, lang, only
        self.out = ROOT / "screenshots" / lang
        self.out.mkdir(parents=True, exist_ok=True)
        self.failed = []
        admin = token(base, "Admin")
        self.tournaments = {t["name"]: t["id"] for t in api(base, admin, "/tournaments")}
        self.users = {u["username"]: u["id"] for u in api(base, admin, "/room/users")}

    def page(self, user="PixelHunter", viewport=DESKTOP, storage=None):
        scale = 2 if viewport is PHONE else 1.5
        ctx = self.browser.new_context(viewport=viewport, device_scale_factor=scale, color_scheme="light",
                                       locale="fr-FR" if self.lang == "fr" else "en-US", has_touch=viewport is PHONE)
        values = {"alanbix_lang": self.lang, "alanbix_theme": "light", **(storage or {})}
        if user:
            values["alanbix_token"] = token(self.base, user)
        ctx.add_init_script("for (const [k, v] of Object.entries(%s)) localStorage.setItem(k, v);"
                            "sessionStorage.setItem('alanbix_notif_banner_dismissed', 'true');" % json.dumps(values))
        return ctx.new_page()

    def save(self, page, name, full_page=False):
        raw = page.screenshot(full_page=full_page, animations="disabled")
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        # 256 colours keep the interface sharp and divide the file size by about three
        img.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(self.out / f"{name}.png", optimize=True)
        print(name, f"{(self.out / f'{name}.png').stat().st_size // 1024} KB", page.url.replace(self.base, ""))

    def shot(self, name, path, user="PixelHunter", viewport=DESKTOP, storage=None, wait=1800, then=None, full_page=False):
        if self.only and name not in self.only:
            return
        page = self.page(user, viewport, storage)
        try:
            page.goto(self.base + path, wait_until="networkidle")
            page.wait_for_timeout(wait)
            if then:
                then(page)
                page.wait_for_timeout(700)
            self.save(page, name, full_page)
        except PlaywrightError as e:  # One failed shot must not lose the others; the summary lists it
            self.failed.append(name)
            print(name, "FAILED", str(e).splitlines()[0])
        page.context.close()


def zoom_at(page, x, y, ticks=3):
    page.mouse.move(x, y)
    for _ in range(ticks):
        page.mouse.wheel(0, -240)
        page.wait_for_timeout(120)


def run(s):
    t = s.tournaments
    fr = s.lang == "fr"
    # Settings are pages since 1.50.0: the page to open is remembered under admin_settings_section
    admin_tab = lambda tab, section=None: {"admin_tab": tab, **({"admin_settings_section": section} if section else {})}
    tall = {"width": 1440, "height": 1200}

    def click_text(text, **kw):
        return lambda page: page.get_by_text(text, **kw).first.click()

    def scroll_to(selector):
        return lambda page: page.locator(selector).first.scroll_into_view_if_needed()

    def spectator(steps):
        def go(page):
            page.keyboard.press("Space")  # Pause, so the view does not move during the capture
            for _ in range(steps):
                page.keyboard.press("ArrowRight")
                page.wait_for_timeout(900)
        return go

    # Player pages
    s.shot("dashboard", "/dashboard")
    s.shot("info", "/dashboard/info", viewport=tall)
    s.shot("tournament_double_elim", f"/dashboard/tournaments/{t['Iron Arena Showdown']}", viewport=tall)
    s.shot("tournament_ffa", f"/dashboard/tournaments/{t['Neon Drift Grand Prix']}", viewport=tall)
    s.shot("tournament_round_robin", f"/dashboard/tournaments/{t['Goal Rush League']}", viewport=tall)
    s.shot("tournament_groups", f"/dashboard/tournaments/{t['Kart Frenzy Cup']}", viewport=tall)
    s.shot("tournament_teams", f"/dashboard/tournaments/{t['Rocket Duo']}", viewport=tall)
    s.shot("players", "/dashboard/players")
    s.shot("messages", f"/dashboard/players?chat={s.users['LaserCat']}")
    s.shot("notifications", "/dashboard/notifications")
    s.shot("profile", "/dashboard/profile")
    s.shot("room_plan", "/dashboard/map")
    s.shot("room_plan_zoom", "/dashboard/map", then=lambda p: zoom_at(p, 640, 430))
    # An admin clicks a seated player: the seat card, and the players to seat below the map
    s.shot("room_plan_card", "/dashboard/map", user="Admin", viewport=tall,
           then=lambda p: p.locator('[data-seat-id="T1_S2"]').click())
    s.shot("ai_assistant", "/dashboard/ai")
    s.shot("settings", "/dashboard/settings")

    # Projector
    s.shot("spectator_leaderboard", "/spectator", user="Admin", wait=2500, then=spectator(0))
    s.shot("spectator_map", "/spectator", user="Admin", wait=2500, then=spectator(2))
    s.shot("spectator_bracket", "/spectator", user="Admin", wait=2500, then=spectator(3))

    # Administration
    s.shot("admin_regie", "/dashboard/admin", user="Admin", storage=admin_tab("regie"))
    s.shot("admin_tournaments", "/dashboard/admin", user="Admin", storage=admin_tab("tournaments"))
    s.shot("admin_games", "/dashboard/admin", user="Admin", storage=admin_tab("tournaments"), then=scroll_to(".game-card"))
    s.shot("admin_players", "/dashboard/admin", user="Admin", storage=admin_tab("players"))
    s.shot("admin_settings", "/dashboard/admin", user="Admin", storage=admin_tab("settings", "gs-event"))
    s.shot("admin_ai_settings", "/dashboard/admin", user="Admin", storage=admin_tab("settings", "gi-servers"))
    s.shot("admin_knowledge", "/dashboard/admin", user="Admin", storage=admin_tab("settings", "gi-knowledge"))
    s.shot("admin_danger_zone", "/dashboard/admin", user="Admin", storage=admin_tab("settings", "gs-danger"))
    s.shot("admin_conversations", "/dashboard/admin", user="Admin", storage=admin_tab("conversations"),
           then=click_text("Le partage de fichiers ne répond pas" if fr else "The file share does not respond"))
    s.shot("admin_awards", "/dashboard/admin", user="Admin", storage=admin_tab("awards"))
    s.shot("admin_diagnostics", "/dashboard/admin", user="Admin", storage=admin_tab("diagnostics"))
    s.shot("admin_languages", "/dashboard/admin", user="Admin", storage=admin_tab("settings", "translations"))
    s.shot("room_plan_editor", "/dashboard/map", user="Admin",
           then=lambda p: p.locator("button.btn-secondary").filter(has_text="Éditer" if fr else "Edit").first.click())
    s.shot("setup", "/dashboard/setup", user="Admin", wait=3000, then=click_text("Jeux et tournois" if fr else "Games and tournaments"))

    # Phone
    s.shot("mobile_dashboard", "/dashboard", viewport=PHONE)
    s.shot("mobile_tournament", f"/dashboard/tournaments/{t['Iron Arena Showdown']}", viewport=PHONE)
    s.shot("mobile_messages", f"/dashboard/players?chat={s.users['LaserCat']}", viewport=PHONE, wait=2500)

    # The optional LANCommander link, last: it changes the menu and the home page of everyone
    if not s.only or s.only & LC_SHOTS:
        lancommander_on(s.base, s.lang)
        try:
            s.shot("lancommander_preparation", "/dashboard/games")
            s.shot("lancommander_join", "/dashboard")
            s.shot("lancommander_settings", "/dashboard/admin", user="Admin", storage=admin_tab("settings", "gs-services"), viewport=tall, wait=2500,
                   then=lambda p: (p.get_by_text("Vérifier le lien" if fr else "Check the link").first.click(), p.wait_for_timeout(2500),
                                   p.locator(".lc").first.scroll_into_view_if_needed()))
            s.shot("lancommander_regie", "/dashboard/admin", user="Admin", storage=admin_tab("regie"), viewport=tall, wait=2500,
                   then=scroll_to(".pb-counts"))
            # By its dot: the arrow key would first walk through every running tournament of the bracket view
            s.shot("spectator_matches", "/spectator", user="Admin", wait=2500,
                   then=lambda p: (p.keyboard.press("Space"), p.locator(".nav-dot").nth(4).click(), p.wait_for_timeout(900)))
            s.shot("mobile_lancommander_preparation", "/dashboard/games", viewport=PHONE)
            # How far sharing goes, the organiser's choice (Vérifié, the default)
            s.shot("lancommander_share_level", "/dashboard/admin", user="Admin", storage=admin_tab("settings", "gs-services"),
                   wait=2500, then=lambda p: p.locator(".lc-modes").first.evaluate("e => e.scrollIntoView({block: 'center'})"))
        finally:
            lancommander_off(s.base)


def main(lang, *only):
    base = f"http://127.0.0.1:{PORTS[lang]}"
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
        shots = Shots(browser, base, lang, set(only))
        run(shots)
        browser.close()
    if shots.failed:
        raise SystemExit("Failed: " + ", ".join(shots.failed))


if __name__ == "__main__":
    main(*sys.argv[1:])
