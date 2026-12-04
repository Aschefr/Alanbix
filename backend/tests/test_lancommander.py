"""Link with a LANCommander server: a fake server stands in for the real one."""
import ast
import datetime
import hashlib
import hmac
import json
import time

import httpx
import pytest

from app import lancommander as lc
from app import lancommander_share as lc_share
from app import models
from app.auth import get_current_user
from app.clock import utcnow
from app.main import app
from app.routers import lancommander as lc_router

URL = "http://lan-server.test:1337"
GAME_A = "0a000000-0000-4000-8000-00000000000a"
GAME_B = "0b000000-0000-4000-8000-00000000000b"


class FakeLanCommander:
    """Answers the calls Alanbix makes: accounts, sessions, profile, games, library."""

    def __init__(self):
        self.users = {}       # username -> {id, password, alias}
        self.sessions = {}    # access token -> username
        self.library = {}     # username -> set of game ids
        self.games = [{"id": GAME_B.upper(), "title": "Zeta Racer"}, {"id": GAME_A, "title": "Alpha Arena"}]
        self.archives = {}    # game id -> archives listed by /api/Games/{id}
        self.files = {}       # game id -> bytes of its archive, served by /api/Games/{id}/Download
        self.downloads = []   # (username, game id) of each download
        self.down = False
        self.logins = 0
        self.details_asked = 0

    def client(self):
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handle))

    def _session(self, username):
        token = f"session-{username}-{len(self.sessions)}"
        self.sessions[token] = username
        expiration = (utcnow() + datetime.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return httpx.Response(200, json={"accessToken": token, "refreshToken": "r-" + token, "expiration": expiration})

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("no route to host")
        path, body = request.url.path, json.loads(request.content or b"{}")
        if path == "/api/Auth/Register":
            name = body["UserName"]
            if name in self.users:
                return httpx.Response(400, json={"message": "User registration failed.",
                                                 "detailsMessages": [f"Username '{name}' is already taken."]})
            self.users[name] = {"id": f"AAAAAAAA-0000-4000-8000-{len(self.users):012d}", "password": body["Password"], "alias": None}
            return self._session(name)
        if path == "/api/Auth/Login":
            self.logins += 1
            user = self.users.get(body["UserName"])
            if not user or user["password"] != body["Password"]:
                return httpx.Response(400, json={"message": "User authentication failed."})
            return self._session(body["UserName"])
        name = self.sessions.get(request.headers.get("Authorization", "").removeprefix("Bearer "))
        if not name:
            return httpx.Response(401)
        if path == "/api/Profile":
            return httpx.Response(200, json={"id": self.users[name]["id"], "userName": name, "alias": self.users[name]["alias"]})
        if path == "/api/Profile/ChangeAlias":
            self.users[name]["alias"] = body["Alias"]
            return httpx.Response(200)
        if path == "/api/Games":
            return httpx.Response(200, json=self.games)
        if path.startswith("/api/Games/") and path.endswith("/Download"):
            game_id = path.split("/")[3]
            self.downloads.append((name, game_id))
            return httpx.Response(200, content=self.files[game_id]) if game_id in self.files else httpx.Response(404)
        if path.startswith("/api/Games/"):
            self.details_asked += 1
            game_id = path.rsplit("/", 1)[1]
            if game_id not in self.archives:
                return httpx.Response(404)
            return httpx.Response(200, json={"id": game_id, "archives": self.archives[game_id]})
        if path.startswith("/api/Library/AddToLibrary/"):
            self.library.setdefault(name, set()).add(path.rsplit("/", 1)[1])
            return httpx.Response(200, json=True)
        return httpx.Response(404)


@pytest.fixture()
def server(monkeypatch):
    fake = FakeLanCommander()
    monkeypatch.setattr(lc, "_client", fake.client)
    lc_router._pairing_codes.clear()
    lc_router._pairing_failures.clear()
    lc_router._approvals.clear()
    lc_router._spent_codes.clear()
    lc_router._pilote_tokens.clear()
    lc_router._pilote_pcs.clear()
    lc_router._pilote_progress.clear()
    lc._sizes.clear()
    lc_share.reset()
    return fake


def _player(db, name="Player1"):
    return db.query(models.User).filter(models.User.username == name).first()


def _as(user):
    app.dependency_overrides[get_current_user] = lambda: user


def _enable(client):
    res = client.put("/lancommander/config", json={"url": URL + "/", "enabled": True})
    assert res.status_code == 200, res.text
    return res.json()


def _tournament(db, user, game_name="Alpha Arena", lc_id=GAME_A, status="OPEN", hidden=False, name="Cup"):
    game = db.query(models.Game).filter(models.Game.name == game_name).first()
    if not game:
        game = models.Game(name=game_name, lancommander_id=lc_id)
        db.add(game)
        db.commit()
    tournament = models.Tournament(name=name, status=status, game_id=game.id, is_hidden=hidden)
    db.add(tournament)
    db.commit()
    db.add(models.TournamentParticipant(tournament_id=tournament.id, user_id=user.id))
    db.commit()
    return tournament


def _signed(secret, event, timestamp=None):
    body = json.dumps(event).encode()
    timestamp = str(int(timestamp if timestamp is not None else time.time()))
    signature = "sha256=" + hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return {"content": body, "headers": {"X-LANCommander-Timestamp": timestamp, "X-LANCommander-Signature": signature,
                                         "Content-Type": "application/json"}}


# ------------------------------------------------------------------ settings
def test_off_until_an_administrator_sets_it_up(client, db_session, server):
    assert client.get("/lancommander/config").json()["enabled"] is False
    _as(_player(db_session))
    assert client.get("/lancommander/me").json() == {"enabled": False}
    assert client.post("/lancommander/pairing").status_code == 404
    assert client.post("/lancommander/setup", json={"code": "ABCD-EFGH"}).status_code == 404
    assert client.post("/lancommander/webhook", content=b"{}").status_code == 404


def test_saving_the_address_tries_the_server_and_keeps_one_secret(client, server):
    saved = _enable(client)
    assert saved["enabled"] is True and saved["url"] == URL and saved["reachable"] is True
    assert len(saved["webhook_secret"]) >= 32
    assert lc.SERVICE_USERNAME in server.users

    again = _enable(client)
    assert again["webhook_secret"] == saved["webhook_secret"]
    assert len(server.users) == 1  # Alanbix's own account is opened once


def test_a_silent_server_is_reported_but_the_address_is_kept(client, server):
    server.down = True
    saved = _enable(client)
    assert saved["reachable"] is False and saved["error"]["code"] == "lancommander_unreachable"
    assert client.get("/lancommander/config").json()["url"] == URL


def test_another_kind_of_server_at_the_address_is_reported_not_a_crash(client, server, monkeypatch):
    # e.g. a web page, or a service that answers 200 with something else, behind the address typed
    for answer in (httpx.Response(200, json=True), httpx.Response(200, text="<html>hello</html>")):
        monkeypatch.setattr(lc, "_client", lambda answer=answer: httpx.AsyncClient(transport=httpx.MockTransport(lambda request: answer)))
        saved = client.put("/lancommander/config", json={"url": URL, "enabled": True}).json()
        assert saved["reachable"] is False and saved["error"]["code"] == "lancommander_unreachable"
        res = client.get("/lancommander/games")
        assert res.status_code == 502 and res.json()["detail"]["code"] == "lancommander_unreachable"


def test_an_address_that_is_not_http_is_refused(client, server):
    res = client.put("/lancommander/config", json={"url": "lan-server:1337", "enabled": True})
    assert res.status_code == 400
    assert client.get("/lancommander/config").json()["enabled"] is False


def test_administrator_ties_a_game_to_its_lancommander_game(client, db_session, server):
    _enable(client)
    game = models.Game(name="Alpha Arena")
    db_session.add(game)
    db_session.commit()

    listing = client.get("/lancommander/games").json()
    assert [g["title"] for g in listing["lancommander_games"]] == ["Alpha Arena", "Zeta Racer"]
    assert listing["games"] == [{"id": game.id, "name": "Alpha Arena", "lancommander_id": None}]

    assert client.put(f"/lancommander/games/{game.id}", json={"lancommander_id": GAME_A.upper()}).json()["lancommander_id"] == GAME_A
    assert client.put(f"/lancommander/games/{game.id}", json={"lancommander_id": ""}).json()["lancommander_id"] is None
    assert client.put("/lancommander/games/9999", json={"lancommander_id": GAME_A}).status_code == 404


# ------------------------------------------------------------------ a player's preparation
def test_preparation_lists_the_games_of_the_players_live_tournaments(client, db_session, server):
    _enable(client)
    player = _player(db_session)
    _tournament(db_session, player, name="Arena Cup")
    _tournament(db_session, player, name="Arena Night")
    _tournament(db_session, player, game_name="Board Game", lc_id=None, name="Table")
    _tournament(db_session, player, game_name="Old Game", lc_id=GAME_B, status="CLOSED", name="Finished")
    _tournament(db_session, player, game_name="Secret Game", lc_id=GAME_B, hidden=True, name="Hidden")
    _tournament(db_session, _player(db_session, "Player2"), game_name="Zeta Racer", lc_id=GAME_B, name="Not mine")

    _as(player)
    mine = client.get("/lancommander/me").json()
    assert mine["enabled"] is True and mine["account"] is None and mine["server_url"] == URL
    assert [(g["name"], g["status"], g["tournaments"]) for g in mine["games"]] == [
        ("Alpha Arena", "missing", ["Arena Cup", "Arena Night"]),
        ("Board Game", "unlinked", ["Table"]),
    ]
    # The rest of the LAN's games, the finished tournaments named; a game only a hidden tournament uses stays out
    assert [(g["name"], g["status"], g["finished_tournaments"]) for g in mine["other_games"]] == [
        ("Old Game", "missing", ["Finished"]),
        ("Zeta Racer", "missing", []),
    ]


def test_sizes_come_from_the_latest_archive_and_are_kept_a_while(client, db_session, server):
    _enable(client)
    player = _player(db_session)
    _tournament(db_session, player, name="Arena Cup")
    _tournament(db_session, player, game_name="Zeta Racer", lc_id=GAME_B, name="Race")
    server.archives[GAME_A] = [
        {"compressedSize": 100, "uncompressedSize": 250, "createdOn": "2026-11-01T10:00:00"},
        {"compressedSize": 300, "uncompressedSize": 700, "createdOn": "2026-12-01T10:00:00"},
    ]
    server.archives[GAME_B] = []
    _as(player)
    first = client.get("/lancommander/me/sizes").json()["sizes"]
    # Zeta Racer: LANCommander has no archive for it yet, its size stays unknown
    assert first == {GAME_A: {"download": 300, "installed": 700, "archive": None}, GAME_B: None}
    asked = server.details_asked
    assert client.get("/lancommander/me/sizes").json()["sizes"] == first
    assert server.details_asked == asked  # read once, then kept

    server.down = True
    lc._sizes.clear()
    assert client.get("/lancommander/me/sizes").json()["sizes"] == {GAME_A: None, GAME_B: None}


def test_team_members_get_the_game_too(client, db_session, server):
    _enable(client)
    player = _player(db_session)
    game = models.Game(name="Alpha Arena", lancommander_id=GAME_A)
    db_session.add(game)
    db_session.commit()
    tournament = models.Tournament(name="Team Cup", status="RUNNING", game_id=game.id)
    db_session.add(tournament)
    db_session.commit()
    team = models.TournamentTeam(tournament_id=tournament.id, name="Blue")
    db_session.add(team)
    db_session.commit()
    db_session.add(models.TournamentTeamMember(team_id=team.id, user_id=player.id))
    db_session.commit()

    _as(player)
    assert [g["name"] for g in client.get("/lancommander/me").json()["games"]] == ["Alpha Arena"]


# ------------------------------------------------------------------ the setup script
def test_code_gives_the_script_the_players_session_and_games_once(client, db_session, server):
    _enable(client)
    player = _player(db_session)
    _tournament(db_session, player)
    _as(player)

    code = client.post("/lancommander/pairing").json()["code"]
    assert len(code) == 9 and code[4] == "-"
    assert client.get("/lancommander/me").json()["account"] == {"username": "Player1"}
    assert server.users["Player1"]["alias"] == "Player1"  # else the launcher names everybody "Player"

    app.dependency_overrides.pop(get_current_user)  # the script has no Alanbix login
    res = client.post("/lancommander/setup", json={"code": code.lower()})
    assert res.status_code == 200, res.text
    setup = res.json()
    assert setup["server_url"] == URL and setup["username"] == "Player1"
    assert server.sessions[setup["token"]["access_token"]] == "Player1"
    assert setup["token"]["refresh_token"] and setup["token"]["expiration"].endswith("+00:00")
    assert setup["games"] == [{"id": GAME_A, "name": "Alpha Arena"}]
    assert server.library["Player1"] == {GAME_A}

    assert client.post("/lancommander/setup", json={"code": code}).status_code == 404


def test_a_new_code_cancels_the_players_previous_one(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    first = client.post("/lancommander/pairing").json()["code"]
    second = client.post("/lancommander/pairing").json()["code"]
    assert client.post("/lancommander/setup", json={"code": first}).status_code == 404
    assert client.post("/lancommander/setup", json={"code": second}).status_code == 200


def test_wrong_codes_make_that_address_wait(client, server):
    _enable(client)
    for _ in range(lc_router._PAIRING_MAX_FAILURES):
        assert client.post("/lancommander/setup", json={"code": "ZZZZ-ZZZZ"}).status_code == 404
    assert client.post("/lancommander/setup", json={"code": "ZZZZ-ZZZZ"}).status_code == 429


def test_a_name_already_taken_on_lancommander_gets_another_and_keeps_the_alias(client, db_session, server):
    _enable(client)
    server.users["Player1"] = {"id": "someone-else", "password": "theirs", "alias": None}
    player = _player(db_session)
    _as(player)

    assert client.post("/lancommander/pairing").status_code == 200
    account = db_session.query(models.LanCommanderAccount).filter_by(user_id=player.id).one()
    assert account.lc_username == f"Player1-{player.id}"
    assert server.users[account.lc_username]["alias"] == "Player1"
    assert account.lc_user_id == server.users[account.lc_username]["id"].lower()
    assert server.users["Player1"]["password"] == "theirs"  # the other person's account is left alone


def test_a_session_about_to_end_is_renewed_with_the_stored_password(client, db_session, server):
    _enable(client)
    player = _player(db_session)
    _as(player)
    client.post("/lancommander/pairing")
    account = db_session.query(models.LanCommanderAccount).filter_by(user_id=player.id).one()
    old = account.access_token
    account.expires_at = utcnow() + datetime.timedelta(hours=2)
    db_session.commit()

    code = client.post("/lancommander/pairing").json()["code"]
    token = client.post("/lancommander/setup", json={"code": code}).json()["token"]["access_token"]
    assert token != old and server.sessions[token] == "Player1" and server.logins == 1


def test_a_silent_server_does_not_burn_the_code(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    code = client.post("/lancommander/pairing").json()["code"]
    _tournament(db_session, _player(db_session))

    server.down = True
    assert client.post("/lancommander/setup", json={"code": code}).status_code == 502
    server.down = False
    assert client.post("/lancommander/setup", json={"code": code}).status_code == 200


# ------------------------------------------------------------------ webhook
def _install_event(account, event_type="launcher.game.install.completed", game=GAME_A):
    return {"eventId": "e1", "eventType": event_type, "source": "launcher", "actorId": account.lc_user_id.upper(),
            "targetType": "game", "targetId": game.upper(), "status": "completed", "payload": {"reportedByLauncher": True}}


def test_signed_install_reports_update_the_players_preparation(client, db_session, server):
    secret = _enable(client)["webhook_secret"]
    player = _player(db_session)
    _tournament(db_session, player)
    _as(player)
    client.post("/lancommander/pairing")
    account = db_session.query(models.LanCommanderAccount).filter_by(user_id=player.id).one()

    def status():
        return client.get("/lancommander/me").json()["games"][0]["status"]

    assert client.post("/lancommander/webhook", **_signed(secret, _install_event(account))).status_code == 200
    assert status() == "installed"
    assert client.post("/lancommander/webhook", **_signed(secret, _install_event(account, "launcher.game.install.failed"))).status_code == 200
    assert status() == "failed"
    assert client.post("/lancommander/webhook", **_signed(secret, _install_event(account, "launcher.game.uninstall.completed"))).status_code == 200
    assert status() == "removed"
    assert db_session.query(models.LanCommanderInstall).count() == 1


def test_unsigned_wrongly_signed_or_old_reports_are_refused(client, db_session, server):
    secret = _enable(client)["webhook_secret"]
    player = _player(db_session)
    _as(player)
    client.post("/lancommander/pairing")
    account = db_session.query(models.LanCommanderAccount).filter_by(user_id=player.id).one()
    event = _install_event(account)

    assert client.post("/lancommander/webhook", content=json.dumps(event).encode()).status_code == 401
    assert client.post("/lancommander/webhook", **_signed("another-secret-another-secret-1234", event)).status_code == 401
    assert client.post("/lancommander/webhook", **_signed(secret, event, timestamp=time.time() - 3600)).status_code == 401
    tampered = _signed(secret, event)
    tampered["content"] = tampered["content"].replace(b"completed", b"failed")
    assert client.post("/lancommander/webhook", **tampered).status_code == 401
    assert db_session.query(models.LanCommanderInstall).count() == 0


def test_reports_about_unknown_accounts_or_other_events_are_accepted_and_ignored(client, server):
    secret = _enable(client)["webhook_secret"]
    stranger = {"eventType": "launcher.game.install.completed", "actorId": "not-an-alanbix-player", "targetId": GAME_A}
    other = {"eventType": "server.user.login", "actorId": "x", "targetId": "y"}
    for event in (stranger, other, ["not", "an", "object"]):
        assert client.post("/lancommander/webhook", **_signed(secret, event)).status_code == 200


# ------------------------------------------------------------------ Alanbix Pilote
def test_pilote_comes_with_this_servers_address_and_a_working_code(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    res = client.post("/lancommander/pilote", json={"platform": "windows", "origin": "http://lan-site.test:41481/", "lang": "en"})
    assert res.status_code == 200, res.text
    pilote = res.json()
    assert pilote["filename"] == "Alanbix-Pilote.cmd"
    content = pilote["content"]
    assert content.startswith("<# :\r\n@echo off") and "\n" not in content.replace("\r\n", "")
    assert "$AlanbixUrl = 'http://lan-site.test:41481'" in content and "$Lang = 'en'" in content
    assert "__ALANBIX_URL__" not in content and "__CODE__" not in content and "__LANG__" not in content
    # the texts, kept in their own file, are back in the script, once
    assert "__TEXTS__" not in content and content.count("$Texts = @{") == 1 and content.count("step_pair = ") == 3
    # so is the script of the scheduled task that lets later games through the firewall, as one text
    assert "__WATCH__" not in content and content.count("$WatchScript = @'\r\n") == 1
    watch = content.split("$WatchScript = @'\r\n")[1].split("\r\n'@\r\n")[0]
    assert "New-NetFirewallRule" in watch and "ReparsePoint" in watch and "\r\n'@" not in watch
    # with errors set to stop, an error in one refresh would end the window: the timer goes through the guard
    assert "$Timer.Add_Tick({ Invoke-Safely 'refresh' { Update-Window } })" in content

    code = content.split("$Code = '")[1].split("'")[0]
    assert client.post("/lancommander/setup", json={"code": code}).status_code == 200


def test_pilote_refuses_anything_but_a_plain_address_a_language_and_a_known_system(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    good = {"platform": "windows", "origin": "http://lan-site.test:41481", "lang": "fr"}
    for bad in ({"origin": "http://x'; Remove-Item C:/ -Recurse; '"}, {"origin": "lan-site.test"}, {"origin": "http://lan-site.test/path"},
                {"lang": "f'r"}, {"platform": "amiga"}):
        assert client.post("/lancommander/pilote", json={**good, **bad}).status_code == 400, bad


def test_pilote_for_linux_is_a_script_python_reads_with_the_same_texts(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    res = client.post("/lancommander/pilote", json={"platform": "linux", "origin": "http://lan-site.test:41481", "lang": "es"})
    assert res.status_code == 200, res.text
    pilote = res.json()
    assert pilote["filename"] == "Alanbix-Pilote.sh"
    content = pilote["content"]
    assert content.startswith("#!/bin/sh\n") and "\r" not in content   # a shell reads its first lines, then hands it to python3
    assert "ALANBIX_URL = 'http://lan-site.test:41481'" in content and "LANG = 'es'" in content
    assert "__ALANBIX_URL__" not in content and "__CODE__" not in content and "#__TEXTS__#" not in content
    compile(content, "Alanbix-Pilote.sh", "exec")   # valid Python as handed out
    # the launcher starts no game without xrandr and says nothing: the script looks for it and says so
    assert "shutil.which('xrandr')" in content and "launcher_needs_xrandr" in content
    # a code only works once: "Try again" after a later step failed goes on from the answer it already has
    assert "setup = self.setup" in content and "self.setup = setup" in content
    # an error in one refresh of the window must not end its timer: the window would stay frozen
    assert "GLib.timeout_add(150, safe_tick)" in content
    code = content.split("CODE = '")[1].split("'")[0]
    assert client.post("/lancommander/setup", json={"code": code}).status_code == 200

    # one set of texts for both systems, written in the form each script reads
    line = content.split("TEXTS = json.loads(", 1)[1].split("\n", 1)[0]
    texts = json.loads(ast.literal_eval(line[:-1]))
    assert set(texts) == {"fr", "en", "es"} and set(texts["fr"]) == set(texts["en"]) == set(texts["es"])
    windows = client.post("/lancommander/pilote", json={"platform": "windows", "origin": "http://lan-site.test:41481", "lang": "fr"}).json()["content"]
    for key in ("subtitle", "clean_note", "log_dev_failed"):
        assert f"        {key} = '" + texts["fr"][key].replace("'", "''") + "'" in windows.replace("\r\n", "\n")


def test_pilote_progress_shows_on_the_players_page_and_needs_its_token(client, db_session, server):
    _enable(client)
    player = _player(db_session)
    _as(player)
    assert client.get("/lancommander/me").json()["pilote"] is None

    code = client.post("/lancommander/pairing").json()["code"]
    first = client.post("/lancommander/setup", json={"code": code}).json()
    token = first["report_token"]
    assert client.get("/lancommander/me").json()["pilote"]["steps"] == {}

    step = {"token": token, "step": "games", "state": "running", "detail": "Alpha Arena (1/2)"}
    assert client.post("/lancommander/progress", json=step).status_code == 200
    assert client.get("/lancommander/me").json()["pilote"]["steps"] == {"games": {"state": "running", "detail": "Alpha Arena (1/2)"}}

    assert client.post("/lancommander/progress", json={**step, "token": "someone-else"}).status_code == 404
    assert client.post("/lancommander/progress", json={**step, "step": "format-disk"}).status_code == 400
    assert client.post("/lancommander/progress", json={**step, "state": "exploded"}).status_code == 400
    assert client.post("/lancommander/progress", json={**step, "step": "network", "state": "skipped", "detail": ""}).status_code == 200
    # the cleaning after the LAN takes a step back
    assert client.post("/lancommander/progress", json={**step, "step": "launcher", "state": "removed", "detail": ""}).status_code == 200
    assert client.get("/lancommander/me").json()["pilote"]["steps"]["launcher"]["state"] == "removed"

    # A new run starts from a clean slate. On another PC (a new code, no link of its own) the first PC's token
    # keeps working: each PC has its own
    code = client.post("/lancommander/pairing").json()["code"]
    other = client.post("/lancommander/setup", json={"code": code}).json()
    assert client.get("/lancommander/me").json()["pilote"]["steps"] == {}
    assert client.post("/lancommander/progress", json=step).status_code == 200
    assert other["link"] != first["link"]
    # On the same PC (a new code, with the link this PC keeps), the new token replaces its earlier one
    code = client.post("/lancommander/pairing").json()["code"]
    again = client.post("/lancommander/setup", json={"code": code, "known_link": first["link"]}).json()
    assert again["link"] == first["link"]
    assert client.post("/lancommander/progress", json=step).status_code == 404
    assert client.post("/lancommander/progress", json={**step, "token": other["report_token"]}).status_code == 200


# ------------------------------------------------------------------ the organisers' board
def test_board_is_empty_handed_while_the_link_is_off(client, server):
    assert client.get("/lancommander/overview").json() == {"enabled": False}


def test_board_sorts_players_by_what_needs_the_organisers_first(client, db_session, server):
    secret = _enable(client)["webhook_secret"]
    admin = db_session.query(models.User).filter(models.User.username == "admin").first()
    ready, blocked, running, todo, elsewhere = (_player(db_session, f"Player{i}") for i in (1, 2, 3, 4, 5))
    for player in (ready, blocked, running, todo):
        _tournament(db_session, player, name=f"Cup of {player.username}")
    _tournament(db_session, elsewhere, game_name="Board Game", lc_id=None, name="Table")   # nothing to follow

    def pair(player):
        _as(player)
        code = client.post("/lancommander/pairing").json()["code"]
        token = client.post("/lancommander/setup", json={"code": code}).json()["report_token"]
        return token, db_session.query(models.LanCommanderAccount).filter_by(user_id=player.id).one()

    _, account = pair(ready)
    assert client.post("/lancommander/webhook", **_signed(secret, _install_event(account))).status_code == 200
    _, account = pair(blocked)
    assert client.post("/lancommander/webhook", **_signed(secret, _install_event(account, "launcher.game.install.failed"))).status_code == 200
    token, _ = pair(running)
    client.post("/lancommander/progress", json={"token": token, "step": "launcher", "state": "running", "detail": "42 %"})

    _as(admin)
    board = client.get("/lancommander/overview").json()
    assert board["enabled"] is True
    assert [(p["username"], p["state"]) for p in board["players"]] == [
        ("Player2", "blocked"), ("Player3", "running"), ("Player4", "todo"), ("Player1", "ready")]
    assert board["counts"] == {"blocked": 1, "running": 1, "todo": 1, "ready": 1}
    by_name = {p["username"]: p for p in board["players"]}
    assert by_name["Player2"]["failed_games"] == ["Alpha Arena"] and by_name["Player2"]["account"] is True
    assert by_name["Player3"]["steps"] == {"launcher": {"state": "running", "detail": "42 %"}}
    assert by_name["Player4"]["account"] is False and (by_name["Player4"]["installed"], by_name["Player4"]["total"]) == (0, 1)
    assert by_name["Player1"]["games"] == [{"name": "Alpha Arena", "status": "installed"}]


def test_board_reports_a_failed_step_and_forgets_a_script_gone_silent(client, db_session, server):
    _enable(client)
    admin = db_session.query(models.User).filter(models.User.username == "admin").first()
    stuck, silent = _player(db_session, "Player1"), _player(db_session, "Player2")
    tokens = {}
    for player in (stuck, silent):
        _tournament(db_session, player, name=f"Cup of {player.username}")
        _as(player)
        code = client.post("/lancommander/pairing").json()["code"]
        tokens[player.id] = client.post("/lancommander/setup", json={"code": code}).json()["report_token"]
    client.post("/lancommander/progress", json={"token": tokens[stuck.id], "step": "launcher", "state": "failed", "detail": "no route"})
    client.post("/lancommander/progress", json={"token": tokens[silent.id], "step": "games", "state": "running", "detail": ""})
    old = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=lc_router.PILOTE_SILENT_AFTER + 60)
    lc_router._pilote_progress[silent.id]["updated_at"] = old.isoformat()

    _as(admin)
    by_name = {p["username"]: p for p in client.get("/lancommander/overview").json()["players"]}
    assert by_name["Player1"]["state"] == "blocked" and by_name["Player1"]["failed_steps"] == ["launcher"]
    assert by_name["Player2"]["state"] == "todo"

    # every game installed, but the network step failed: still one for the organisers
    db_session.add(models.LanCommanderInstall(user_id=silent.id, lc_game_id=GAME_A, status="installed"))
    db_session.commit()
    assert {p["username"]: p["state"] for p in client.get("/lancommander/overview").json()["players"]}["Player2"] == "ready"
    client.post("/lancommander/progress", json={"token": tokens[silent.id], "step": "network", "state": "failed", "detail": "refused"})
    assert {p["username"]: p["state"] for p in client.get("/lancommander/overview").json()["players"]}["Player2"] == "blocked"


def test_every_player_at_once_gives_what_each_player_gets_alone(client, db_session, server):
    _enable(client)
    one, two = _player(db_session, "Player1"), _player(db_session, "Player2")
    _tournament(db_session, one, name="Arena Cup")
    _tournament(db_session, one, name="Arena Night")
    _tournament(db_session, two, game_name="Zeta Racer", lc_id=GAME_B, name="Race")
    _tournament(db_session, two, game_name="Old Game", lc_id=GAME_B, status="CLOSED", name="Finished")
    _tournament(db_session, two, game_name="Secret Game", lc_id=GAME_B, hidden=True, name="Hidden")

    everyone = lc.needed_games_by_player(db_session)
    assert set(everyone) == {one.id, two.id}
    for player in (one, two):
        assert everyone[player.id] == lc.needed_games(db_session, player)
