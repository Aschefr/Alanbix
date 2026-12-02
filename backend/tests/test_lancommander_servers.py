"""LANCommander game servers for the matches: a fake server stands in for the real one."""
import asyncio
import json

import httpx
import pytest

from app import lancommander as lc
from app import lancommander_servers as servers
from app import models
from app.routers import lancommander as lc_router
from sqlalchemy.orm.attributes import flag_modified

from test_lancommander import GAME_A, GAME_B, URL, FakeLanCommander, _as, _enable, _player

SERVER_1 = "5e000000-0000-4000-8000-000000000001"
SERVER_2 = "5e000000-0000-4000-8000-000000000002"
SERVER_B = "5e000000-0000-4000-8000-00000000000b"


class FakeWithServers(FakeLanCommander):
    """Adds what only an administrator may call: the game servers, their state, start, stop, commands."""

    def __init__(self):
        super().__init__()
        self.admins = set()         # usernames given the Administrator role
        self.admin_sessions = set()  # sessions opened while the account had it
        self.servers = [
            {"id": SERVER_2.upper(), "name": "Arena 2", "host": "games.lan-server.test", "port": 27016, "gameId": GAME_A.upper()},
            {"id": SERVER_1, "name": "Arena 1", "host": "", "port": 27015, "gameId": GAME_A},
            {"id": SERVER_B, "name": "Racer", "host": "", "port": 7777, "gameId": GAME_B},
        ]
        self.states = {SERVER_1: 1, SERVER_2: 1, SERVER_B: 1}
        self.commands = {}          # server id -> commands received
        self.deaf = 0               # commands refused before the console is up
        self.calls = []
        self.launchers = {"Windows": 200, "Linux": 200}   # what the launcher download answers, per system
        self.actions = {}           # game id -> its actions
        self.broken_stop = False    # LANCommander fails to stop a server
        self.silent_commands = False  # a command call that never returns (an RCON console kept waiting)

    def _session(self, username):
        response = super()._session(username)
        if username in self.admins:
            self.admin_sessions.add(json.loads(response.content)["accessToken"])
        return response

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/Launcher/Download" and not self.down:
            status = self.launchers.get(request.url.params.get("platform"), 404)
            return httpx.Response(status, headers={"Location": "https://downloads.test/launcher.zip"} if status == 302 else {})
        if path.startswith("/api/Games/") and not self.down and request.headers.get("Authorization", "").removeprefix("Bearer ") in self.sessions:
            return httpx.Response(200, json={"id": path.rsplit("/", 1)[1], "actions": self.actions.get(path.rsplit("/", 1)[1].lower(), [])})
        if not path.startswith("/api/Server") or self.down:
            return super().handle(request)
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        if token not in self.admin_sessions:
            return httpx.Response(302, headers={"Location": "/Login"})
        self.calls.append(f"{request.method} {path}")
        if path == "/api/Server":
            return httpx.Response(200, json=self.servers)
        if path == "/api/Server/Status":
            return httpx.Response(200, json={key.upper(): value for key, value in self.states.items()})
        server_id, action = path.split("/")[3].lower(), path.split("/")[4]
        if action == "Start":
            self.states[server_id] = 4
            return httpx.Response(200)
        if action == "Stop":
            if self.broken_stop:
                return httpx.Response(500, json={"message": "could not stop"})
            self.states[server_id] = 1
            return httpx.Response(200)
        if action == "Command":
            if self.silent_commands:
                raise httpx.ReadTimeout("timed out")
            if self.states[server_id] != 4 or self.deaf > 0:
                self.deaf -= 1
                return httpx.Response(200, json={"sent": False, "response": None, "error": "no console yet"})
            self.commands.setdefault(server_id, []).append(json.loads(request.content)["text"])
            return httpx.Response(200, json={"sent": True, "response": None, "error": None})
        return httpx.Response(404)


@pytest.fixture()
def server(monkeypatch):
    fake = FakeWithServers()
    monkeypatch.setattr(lc, "_client", fake.client)
    monkeypatch.setattr(servers, "COMMAND_PAUSE", 0)
    monkeypatch.setattr(servers, "_auto_pause_until", 0.0)
    lc_router._pairing_codes.clear()
    return fake


def _running_cup(db, players=("Player1", "Player2", "Player3", "Player4"), name="Cup", game_name="Alpha Arena", lc_id=GAME_A):
    """A running tournament: one ready match per pair of players, then a final nobody has reached."""
    game = db.query(models.Game).filter(models.Game.name == game_name).first()
    if not game:
        game = models.Game(name=game_name, lancommander_id=lc_id)
        db.add(game)
        db.commit()
    ids = [_player(db, p).id for p in players]
    bracket = [{"id": {"s": 1, "r": 1, "m": i + 1}, "p": ids[2 * i:2 * i + 2], "score": [None, None]} for i in range(len(ids) // 2)]
    bracket.append({"id": {"s": 1, "r": 2, "m": 1}, "p": [0, 0], "score": [None, None]})
    tournament = models.Tournament(name=name, status="RUNNING", game_id=game.id, config={"bracket_type": "single_elim"}, bracket=bracket)
    db.add(tournament)
    db.commit()
    return tournament


def _score(db, tournament, number, score):
    bracket = [dict(m) for m in tournament.bracket]
    bracket[number - 1]["score"] = score
    tournament.bracket = bracket
    flag_modified(tournament, "bracket")
    db.commit()


def _give(client, tournament, number, **more):
    return client.post("/lancommander/match-servers", json={"tournament_id": tournament.id, "s": 1, "r": 1, "m": number, **more})


def _make_admin(server):
    server.admins.add(lc.SERVICE_USERNAME)


# ------------------------------------------------------------------ rights
def test_without_the_administrator_role_the_board_says_so(client, db_session, server):
    _enable(client)
    cup = _running_cup(db_session)
    board = client.get("/lancommander/servers").json()
    assert board["enabled"] is True and board["error"]["code"] == "lancommander_forbidden"
    assert board["games"][0]["servers"] == []
    # the ready matches are listed all the same: an address can still be typed for them
    assert [w["has_servers"] for w in board["waiting"]] == [False, False]
    res = _give(client, cup, 1)
    assert res.status_code == 409 and res.json()["detail"]["code"] == "lancommander_forbidden"


def test_the_role_given_later_works_without_touching_alanbix(client, db_session, server):
    _enable(client)            # Alanbix's account and its session are opened here, without the role
    _running_cup(db_session)
    _make_admin(server)
    logins = server.logins
    board = client.get("/lancommander/servers").json()
    assert board["error"] is None and server.logins == logins + 1   # signed in again once, to get the role
    assert [s["name"] for s in board["games"][0]["servers"]] == ["Arena 1", "Arena 2"]
    client.get("/lancommander/servers")
    assert server.logins == logins + 1


def test_the_board_is_for_administrators_and_off_with_the_link(client, db_session, server):
    assert client.get("/lancommander/servers").json() == {"enabled": False}
    _as(_player(db_session))
    assert client.get("/lancommander/match-servers").json() == {"enabled": False, "servers": []}


# ------------------------------------------------------------------ a server for a match
def test_a_match_gets_a_free_server_started_and_told_about_the_match(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    game = cup.game
    res = client.put(f"/lancommander/games/{game.id}/servers", json={
        "commands": '# name and size\nhostname "{tournament} - {match}"\n\nmaxplayers {players}\nsay {team1} / {team2} on {server}'})
    assert res.status_code == 200

    board = client.get("/lancommander/servers").json()
    assert [w["label"] for w in board["waiting"]] == ["Player1 vs Player2", "Player3 vs Player4"]   # not the final: nobody is in it

    given = _give(client, cup, 1).json()
    assert given["status"] == "running" and given["name"] == "Arena 1" and given["detail"] == ""
    # no address of its own: the server runs on LANCommander's machine
    assert given["host"] == "lan-server.test" and given["port"] == 27015
    assert server.states[SERVER_1] == 4
    assert server.commands[SERVER_1] == ['hostname "Cup - Player1 vs Player2"', "maxplayers 2", "say Player1 / Player2 on Arena 1"]

    # the players of that match are told, and only them
    told = {n.user_id for n in db_session.query(models.Notification).filter(models.Notification.category == "match_ready").all()}
    assert told == {_player(db_session, "Player1").id, _player(db_session, "Player2").id}

    # what a "join" link needs, for any signed-in player
    _as(_player(db_session, "Player1"))
    listed = client.get("/lancommander/match-servers").json()["servers"]
    assert len(listed) == 1 and listed[0]["lancommander_id"] == GAME_A and listed[0]["tournament_id"] == cup.id
    assert (listed[0]["s"], listed[0]["r"], listed[0]["m"]) == (1, 1, 1)


def test_asking_twice_keeps_the_same_server(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    first, again = _give(client, cup, 1).json(), _give(client, cup, 1).json()
    assert first["id"] == again["id"]
    assert server.calls.count(f"POST /api/Server/{SERVER_1}/Start") == 1
    # and the two players were told once each
    assert db_session.query(models.Notification).filter(models.Notification.category == "match_ready").count() == 2


def test_each_match_its_own_server_and_none_left_is_said(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session, players=("Player1", "Player2", "Player3", "Player4", "Player5", "Player6"))
    assert _give(client, cup, 1).json()["name"] == "Arena 1"
    assert _give(client, cup, 2).json()["name"] == "Arena 2"
    res = _give(client, cup, 3)
    assert res.status_code == 409 and res.json()["detail"]["code"] == "lancommander_no_server"
    # the other game's server is not for this game
    assert server.states[SERVER_B] == 1

    board = client.get("/lancommander/servers").json()
    arena = board["games"][0]["servers"]
    assert [(s["name"], s["state"], s["match"]["label"]) for s in arena] == [
        ("Arena 1", "running", "Player1 vs Player2"), ("Arena 2", "running", "Player3 vs Player4")]
    assert [w["label"] for w in board["waiting"]] == ["Player5 vs Player6"]


def test_a_server_someone_started_by_hand_is_left_alone(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    server.states[SERVER_1] = 4
    assert _give(client, cup, 1).json()["name"] == "Arena 2"
    # unless the organiser names it
    assert _give(client, cup, 2, server_id=SERVER_1.upper()).json()["name"] == "Arena 1"


def test_a_match_that_is_not_ready_or_already_played_gets_none(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    final = client.post("/lancommander/match-servers", json={"tournament_id": cup.id, "s": 1, "r": 2, "m": 1})
    assert final.status_code == 409 and final.json()["detail"]["code"] == "lancommander_not_ready"
    _score(db_session, cup, 1, [2, 1])
    assert _give(client, cup, 1).status_code == 409
    assert client.post("/lancommander/match-servers", json={"tournament_id": cup.id, "s": 9, "r": 9, "m": 9}).status_code == 404


def test_names_cannot_slip_commands_into_a_server(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session, name='Cup "A";exit')
    _player(db_session, "Player1").username = 'Bob"; quit; say "x'
    db_session.commit()
    client.put(f"/lancommander/games/{cup.game_id}/servers", json={"commands": 'hostname "{tournament} {match}"'})
    _give(client, cup, 1)
    assert server.commands[SERVER_1] == ['hostname "Cup Aexit Bob quit say x vs Player2"']


def test_a_console_that_is_not_up_yet_is_tried_again_and_a_failure_is_said(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    client.put(f"/lancommander/games/{cup.game_id}/servers", json={"commands": "maxplayers {players}"})
    server.deaf = 2
    assert _give(client, cup, 1).json()["detail"] == ""
    assert server.commands[SERVER_1] == ["maxplayers 2"]

    server.deaf = 99
    second = _give(client, cup, 2).json()
    # the server runs and can be joined; its settings did not get through
    assert second["status"] == "running" and "no console yet" in second["detail"]
    server.deaf = 0
    again = client.post(f"/lancommander/match-servers/{second['id']}/commands").json()
    assert again["detail"] == "" and server.commands[SERVER_2] == ["maxplayers 2"]


def test_a_command_lancommander_never_answers_leaves_the_server_running(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    client.put(f"/lancommander/games/{cup.game_id}/servers", json={"commands": "hostname {match}\nmaxplayers {players}"})
    server.silent_commands = True
    given = _give(client, cup, 1).json()
    # the server was started and can be joined: only its settings did not get through, and it is said
    assert given["status"] == "running" and "no answer" in given["detail"]
    assert server.states[SERVER_1] == 4
    # asked once: the wait for an answer is not paid again for each try and each command
    assert server.calls.count(f"POST /api/Server/{SERVER_1}/Command") == 1
    server.silent_commands = False
    again = client.post(f"/lancommander/match-servers/{given['id']}/commands").json()
    assert again["detail"] == "" and len(server.commands[SERVER_1]) == 2


def test_taking_a_server_back_stops_it_and_frees_it(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    given = _give(client, cup, 1).json()
    assert client.delete(f"/lancommander/match-servers/{given['id']}").json() == {"ok": True}
    assert server.states[SERVER_1] == 1 and db_session.query(models.LanCommanderMatchServer).count() == 0
    assert _give(client, cup, 2).json()["name"] == "Arena 1"


# ------------------------------------------------------------------ by itself
def test_by_itself_servers_follow_the_matches(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session, players=("Player1", "Player2", "Player3", "Player4", "Player5", "Player6"))

    # nothing happens until the game is set to do so
    assert asyncio.run(servers.reconcile(db_session)) == {"changed": False, "launched": []}
    client.put(f"/lancommander/games/{cup.game_id}/servers", json={"auto_server": True})
    outcome = asyncio.run(servers.reconcile(db_session))
    assert outcome["changed"] and [row.label for row in outcome["launched"]] == ["Player1 vs Player2", "Player3 vs Player4"]
    assert asyncio.run(servers.reconcile(db_session)) == {"changed": False, "launched": []}   # the third match waits

    # a score comes in: that server stops, and goes to the match that waited
    _score(db_session, cup, 1, [1, 2])
    outcome = asyncio.run(servers.reconcile(db_session))
    assert [(row.label, row.name) for row in outcome["launched"]] == [("Player5 vs Player6", "Arena 1")]
    assert server.calls.count(f"POST /api/Server/{SERVER_1}/Stop") == 1

    # the tournament ends: every server is stopped and freed
    cup.status = "DONE"
    db_session.commit()
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    assert db_session.query(models.LanCommanderMatchServer).count() == 0
    assert server.states[SERVER_1] == 1 and server.states[SERVER_2] == 1


def test_a_deleted_tournament_gets_its_servers_stopped(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    _give(client, cup, 1)
    assert client.delete(f"/tournaments/{cup.id}").status_code == 200
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    assert server.states[SERVER_1] == 1 and db_session.query(models.LanCommanderMatchServer).count() == 0


def test_a_server_that_died_under_its_match_is_said(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    given = _give(client, cup, 1).json()
    server.states[SERVER_1] = 1
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    row = db_session.query(models.LanCommanderMatchServer).filter(models.LanCommanderMatchServer.id == given["id"]).first()
    assert row.status == "failed" and row.detail == "stopped"


def test_a_match_replayed_with_other_players_loses_its_server(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    _give(client, cup, 1)
    bracket = [dict(m) for m in cup.bracket]
    bracket[0]["p"] = [_player(db_session, "Player7").id, _player(db_session, "Player8").id]
    cup.bracket = bracket
    flag_modified(cup, "bracket")
    db_session.commit()
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    assert db_session.query(models.LanCommanderMatchServer).count() == 0


def test_teams_count_their_members(client, db_session, server):
    _enable(client)
    _make_admin(server)
    game = models.Game(name="Alpha Arena", lancommander_id=GAME_A, lancommander_commands="maxplayers {players}\nteams {teams}")
    db_session.add(game)
    db_session.commit()
    cup = models.Tournament(name="Team Cup", status="RUNNING", game_id=game.id, config={"use_teams": True})
    db_session.add(cup)
    db_session.commit()
    teams = []
    for index, members in enumerate((("Player1", "Player2", "Player3"), ("Player4", "Player5"))):
        team = models.TournamentTeam(tournament_id=cup.id, name=f"Team {'AB'[index]}")
        db_session.add(team)
        db_session.commit()
        for name in members:
            db_session.add(models.TournamentTeamMember(team_id=team.id, user_id=_player(db_session, name).id))
        teams.append(team)
    cup.bracket = [{"id": {"s": 1, "r": 1, "m": 1}, "p": [-teams[0].id, -teams[1].id], "score": [None, None]}]
    db_session.commit()
    given = _give(client, cup, 1).json()
    assert given["label"] == "Team A vs Team B"
    assert server.commands[SERVER_1] == ["maxplayers 5", "teams 2"]
    told = db_session.query(models.Notification).filter(models.Notification.category == "match_ready").count()
    assert told == 5


# ------------------------------------------------------------------ the assistant
def test_the_assistant_knows_where_the_players_match_is_played(client, db_session, server):
    from app.ia_prompt import live_context_block
    player, other = _player(db_session, "Player1"), _player(db_session, "Player3")
    assert "LANCommander" not in live_context_block(db_session, models, player, "en")   # the link is off

    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    db_session.add(models.TournamentParticipant(tournament_id=cup.id, user_id=player.id))
    db_session.add(models.LanCommanderInstall(user_id=player.id, lc_game_id=GAME_A, status="installed"))
    db_session.commit()
    _give(client, cup, 1)

    mine = live_context_block(db_session, models, player, "en")
    assert "Games installed for this player: 1 of 1" in mine
    assert "Server of their match Player1 vs Player2: Arena 1 (lan-server.test:27015)" in mine
    theirs = live_context_block(db_session, models, other, "fr")
    assert "LANCommander" in theirs and "Serveur de son match" not in theirs


# ------------------------------------------------------------------ review fixes
def test_a_launch_cut_short_by_a_restart_does_not_stay_starting(client, db_session, server):
    import datetime
    from app.clock import utcnow
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    row = models.LanCommanderMatchServer(tournament_id=cup.id, section=1, round=1, number=1, players=servers._signature(cup.bracket[0]),
                                         lc_server_id=SERVER_1, name="Arena 1", host="h", port=1, label="x", status="starting",
                                         created_at=utcnow() - datetime.timedelta(minutes=1))
    db_session.add(row)
    db_session.commit()
    assert asyncio.run(servers.reconcile(db_session))["changed"] is False   # a launch may still be at work
    row.created_at = utcnow() - datetime.timedelta(minutes=10)
    db_session.commit()
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    assert (row.status, row.detail) == ("failed", "interrupted")


def test_a_hidden_tournament_gets_no_server_and_shows_none_to_players(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    client.put(f"/lancommander/games/{cup.game_id}/servers", json={"auto_server": True})
    cup.is_hidden = True
    db_session.commit()
    assert asyncio.run(servers.reconcile(db_session)) == {"changed": False, "launched": []}
    assert client.get("/lancommander/servers").json()["waiting"] == []

    # one given by hand by an organiser all the same: the organisers see it, the players do not
    assert _give(client, cup, 1).status_code == 200
    assert len(client.get("/lancommander/match-servers").json()["servers"]) == 1
    _as(_player(db_session, "Player5"))
    assert client.get("/lancommander/match-servers").json()["servers"] == []


# ------------------------------------------------------------------ found by an independent review
def _ffa_cup(db, scores):
    game = models.Game(name="Alpha Arena", lancommander_id=GAME_A)
    db.add(game)
    db.commit()
    ids = [_player(db, f"Player{i}").id for i in range(1, 5)]
    cup = models.Tournament(name="Melee", status="RUNNING", game_id=game.id, config={"bracket_type": "ffa"},
                            bracket=[{"id": {"s": 1, "r": 1, "m": 1}, "p": ids, "score": scores}])
    db.add(cup)
    db.commit()
    return cup


def test_a_free_for_all_with_a_zero_is_over_and_frees_its_server(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _ffa_cup(db_session, [None, None, None, None])
    assert _give(client, cup, 1).json()["label"] == "Player1, Player2, Player3, Player4"
    _score(db_session, cup, 1, [12, 7, None, 3])
    assert asyncio.run(servers.reconcile(db_session))["changed"] is False     # one score still to come
    _score(db_session, cup, 1, [12, 7, 0, 3])                                 # a 0: someone who did not show up
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    assert db_session.query(models.LanCommanderMatchServer).count() == 0 and server.states[SERVER_1] == 1
    assert client.get("/lancommander/servers").json()["waiting"] == []        # and it does not ask for a server again


def test_a_free_for_all_round_the_organisers_moved_on_from_is_over(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _ffa_cup(db_session, [5, None, None, None])
    _give(client, cup, 1)
    ids = [_player(db_session, f"Player{i}").id for i in (1, 2)]
    cup.bracket = [dict(m) for m in cup.bracket] + [{"id": {"s": 1, "r": 2, "m": 1}, "p": ids + [_player(db_session, "Player3").id], "score": [None, None, None]}]
    flag_modified(cup, "bracket")
    db_session.commit()
    asyncio.run(servers.reconcile(db_session))
    rows = db_session.query(models.LanCommanderMatchServer).all()
    assert [(row.round, row.number) for row in rows] == []                    # round 1 freed; round 2 waits for an organiser
    assert [(w["r"], w["m"]) for w in client.get("/lancommander/servers").json()["waiting"]] == [(2, 1)]


def test_a_server_that_would_not_stop_keeps_its_row_until_it_does(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    given = _give(client, cup, 1).json()
    server.broken_stop = True
    res = client.delete(f"/lancommander/match-servers/{given['id']}")
    assert res.status_code == 502 and res.json()["detail"]["code"] == "lancommander_unreachable"
    row = db_session.query(models.LanCommanderMatchServer).one()
    assert (row.status, row.detail) == ("failed", "stop failed") and server.states[SERVER_1] == 4
    # still taken: another match does not get a server that runs for nobody
    assert _give(client, cup, 2).json()["name"] == "Arena 2"

    # the score comes in while LANCommander still fails: tried again at each round, without noise
    _score(db_session, cup, 1, [2, 0])
    assert asyncio.run(servers.reconcile(db_session))["changed"] is False
    server.broken_stop = False
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    assert [r.lc_server_id for r in db_session.query(models.LanCommanderMatchServer).all()] == [SERVER_2]
    assert server.states[SERVER_1] == 1


def test_by_itself_a_player_is_not_called_to_two_servers_at_once(client, db_session, server):
    _enable(client)
    _make_admin(server)
    game = models.Game(name="Alpha Arena", lancommander_id=GAME_A, lancommander_auto_server=True)
    db_session.add(game)
    db_session.commit()
    a, b, c, d = (_player(db_session, f"Player{i}").id for i in range(1, 5))
    # a championship: every match has its opponents from the start
    rounds = [[(a, b), (c, d)], [(a, c), (b, d)], [(a, d), (b, c)]]
    bracket = [{"id": {"s": 1, "r": r + 1, "m": m + 1}, "p": list(pair), "score": [None, None]}
               for r, pairs in enumerate(rounds) for m, pair in enumerate(pairs)]
    cup = models.Tournament(name="League", status="RUNNING", game_id=game.id, config={"bracket_type": "round_robin"}, bracket=bracket)
    db_session.add(cup)
    db_session.commit()
    server.servers.append({"id": "5e000000-0000-4000-8000-000000000003", "name": "Arena 3", "host": "", "port": 27017, "gameId": GAME_A})
    server.states["5e000000-0000-4000-8000-000000000003"] = 1

    launched = asyncio.run(servers.reconcile(db_session))["launched"]
    assert [row.label for row in launched] == ["Player1 vs Player2", "Player3 vs Player4"]   # the third server stays free
    assert asyncio.run(servers.reconcile(db_session))["launched"] == []
    # Player1 and Player2 are done: the only round 2 match with nobody busy is not there yet
    _score(db_session, cup, 1, [1, 0])
    assert [row.label for row in asyncio.run(servers.reconcile(db_session))["launched"]] == []
    _score(db_session, cup, 2, [1, 0])
    assert [row.label for row in asyncio.run(servers.reconcile(db_session))["launched"]] == ["Player1 vs Player3", "Player2 vs Player4"]


def test_players_do_not_get_the_organisers_details(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    client.put(f"/lancommander/games/{cup.game_id}/servers", json={"commands": "maxplayers {players}"})
    server.deaf = 99
    _give(client, cup, 1)
    assert "no console yet" in client.get("/lancommander/match-servers").json()["servers"][0]["detail"]
    _as(_player(db_session, "Player1"))
    mine = client.get("/lancommander/match-servers").json()["servers"][0]
    assert "detail" not in mine and "server_id" not in mine and mine["host"] == "lan-server.test"


def test_the_board_still_shows_its_matches_when_lancommander_fails(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    _give(client, cup, 1)
    server.down = True
    board = client.get("/lancommander/servers").json()
    assert board["error"]["code"] == "lancommander_unreachable"
    assert [(o["label"], o["tournament"]) for o in board["others"]] == [("Player1 vs Player2", "Cup")]
    server.down = False
    assert client.get("/lancommander/servers").json()["others"] == []


def test_the_assistant_says_nothing_of_a_hidden_tournaments_server(client, db_session, server):
    from app.ia_prompt import live_context_block
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    _give(client, cup, 1)
    player = _player(db_session, "Player1")
    assert "Arena 1" in live_context_block(db_session, models, player, "en")
    cup.is_hidden = True
    db_session.commit()
    assert "Arena 1" not in live_context_block(db_session, models, player, "en")


def test_without_the_role_the_loop_does_not_sign_in_every_ten_seconds(client, db_session, server):
    _enable(client)
    cup = _running_cup(db_session)
    client.put(f"/lancommander/games/{cup.game_id}/servers", json={"auto_server": True})
    asyncio.run(servers.reconcile(db_session))
    logins = server.logins
    for _ in range(3):
        asyncio.run(servers.reconcile(db_session))
    assert server.logins == logins


def test_names_reach_a_console_without_signs_it_reads_as_everybody_or_a_number(client, db_session, server):
    assert servers.render_commands("kick {team1}", {"team1": "@a #3 Bob"}) == ["kick a 3 Bob"]


# ------------------------------------------------------------------ an address typed by an organiser
def test_an_address_typed_by_hand_is_given_to_the_match_without_touching_lancommander(client, db_session, server):
    _enable(client)
    cup = _running_cup(db_session)
    server.down = True                                   # LANCommander is not asked anything
    res = _give(client, cup, 1, address=" game-box.test:27015 ")
    assert res.status_code == 200
    given = res.json()
    assert (given["host"], given["port"], given["status"], given["manual"], given["name"]) == ("game-box.test", 27015, "running", True, "")
    assert _give(client, cup, 1, address="other.test:1").json()["id"] == given["id"]      # asked twice: the same one
    # the players of the match are told where, once
    player = _player(db_session, "Player1")
    notes = db_session.query(models.Notification).filter(models.Notification.user_id == player.id).all()
    assert len(notes) == 1 and "game-box.test:27015" in notes[0].content
    _as(player)
    mine = client.get("/lancommander/match-servers").json()["servers"][0]
    assert (mine["host"], mine["port"], mine["manual"], mine["lancommander_id"]) == ("game-box.test", 27015, True, GAME_A)
    assert "server_id" not in mine


def test_a_typed_address_leaves_with_the_score_and_stops_nothing(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    _give(client, cup, 1, address="192.0.2.10:7777")
    _give(client, cup, 2)                                # a LANCommander server next to it
    board = client.get("/lancommander/servers").json()
    assert [(o["host"], o["manual"], o["label"]) for o in board["others"]] == [("192.0.2.10", True, "Player1 vs Player2")]
    assert board["games"][0]["servers"][0]["match"]["label"] == "Player3 vs Player4"
    server.down = True                                   # even while LANCommander does not answer
    _score(db_session, cup, 1, [2, 1])
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    assert [row.lc_server_id for row in db_session.query(models.LanCommanderMatchServer).all()] == [SERVER_1]


def test_two_typed_addresses_are_both_on_the_board_and_can_be_taken_off(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    first = _give(client, cup, 1, address="192.0.2.10:7777").json()
    _give(client, cup, 2, address="192.0.2.11:7777")
    board = client.get("/lancommander/servers").json()
    assert [o["host"] for o in board["others"]] == ["192.0.2.10", "192.0.2.11"] and board["waiting"] == []
    assert client.delete(f"/lancommander/match-servers/{first['id']}").status_code == 200
    assert server.states[SERVER_1] == 1                  # nothing was stopped
    board = client.get("/lancommander/servers").json()
    assert [o["host"] for o in board["others"]] == ["192.0.2.11"]
    assert [(w["label"], w["has_servers"]) for w in board["waiting"]] == [("Player1 vs Player2", True)]
    # no command goes to an address typed by hand
    left = board["others"][0]["id"]
    assert client.post(f"/lancommander/match-servers/{left}/commands").json()["detail"]["code"] == "lancommander_unknown_server"


@pytest.mark.parametrize("address", ["game-box.test", "game-box.test:0", "game-box.test:70000", ":27015", "a b:27015",
                                     "host;rm:27015", "host:27015 & calc", "-host:27015", "hôte:27015", "[::1]:27015",
                                     "host:٢٧٠١٥", "host:27015\nquit"])
def test_an_address_that_is_not_host_and_port_is_refused(client, db_session, server, address):
    _enable(client)
    cup = _running_cup(db_session)
    res = _give(client, cup, 1, address=address)
    assert res.status_code == 422 and res.json()["detail"]["code"] == "lancommander_bad_address"
    assert db_session.query(models.LanCommanderMatchServer).count() == 0


def test_a_player_with_a_typed_address_is_busy_for_the_automatic_mode(client, db_session, server):
    _enable(client)
    _make_admin(server)
    game = models.Game(name="Alpha Arena", lancommander_id=GAME_A, lancommander_auto_server=True)
    db_session.add(game)
    db_session.commit()
    a, b, c = (_player(db_session, f"Player{i}").id for i in range(1, 4))
    bracket = [{"id": {"s": 1, "r": 1, "m": 1}, "p": [a, b], "score": [None, None]},
               {"id": {"s": 1, "r": 2, "m": 1}, "p": [a, c], "score": [None, None]}]
    cup = models.Tournament(name="League", status="RUNNING", game_id=game.id, config={"bracket_type": "round_robin"}, bracket=bracket)
    db_session.add(cup)
    db_session.commit()
    _give(client, cup, 1, address="192.0.2.10:7777")
    assert asyncio.run(servers.reconcile(db_session))["launched"] == []      # Player1 is already called somewhere


def test_the_assistant_names_the_typed_address(client, db_session, server):
    from app.ia_prompt import live_context_block
    _enable(client)
    cup = _running_cup(db_session)
    _give(client, cup, 1, address="game-box.test:27015")
    assert "game-box.test:27015" in live_context_block(db_session, models, _player(db_session, "Player1"), "en")
