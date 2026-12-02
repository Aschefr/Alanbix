"""
A match's score read on its LANCommander server
===============================================
The fake LANCommander also keeps what its servers printed (GET /api/Server/{id}/Log), as the real one does.
"""
import asyncio
import datetime

import httpx
import pytest

from app import lancommander as lc
from app import lancommander_servers as servers
from app import models
from app.clock import utcnow
from app.routers import lancommander as lc_router

from test_lancommander import _as, _enable, _player
from test_lancommander_servers import SERVER_1, FakeWithServers, _give, _make_admin, _running_cup


class FakeWithLog(FakeWithServers):
    def __init__(self):
        super().__init__()
        self.log = {}   # server id -> [(timestamp, message)]

    def print(self, server_id, lines, when=None):
        when = when or utcnow()
        stamp = when.strftime("%Y-%m-%dT%H:%M:%S.%f") + "1Z"   # LANCommander writes 7 decimals
        self.log.setdefault(server_id, []).extend((stamp, line) for line in lines)

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith("/api/Server/") and path.endswith("/Log") and not self.down:
            server_id = path.split("/")[3].lower()
            items = [{"sequence": i + 1, "line": {"serverId": server_id, "timestamp": stamp, "level": 0, "message": text}}
                     for i, (stamp, text) in enumerate(self.log.get(server_id, []))]
            return httpx.Response(200, json={"lines": items, "last": len(items)})
        return super().handle(request)


@pytest.fixture()
def server(monkeypatch):
    fake = FakeWithLog()
    monkeypatch.setattr(lc, "_client", fake.client)
    monkeypatch.setattr(servers, "COMMAND_PAUSE", 0)
    monkeypatch.setattr(servers, "_auto_pause_until", 0.0)
    lc_router._pairing_codes.clear()
    return fake


def _table(*rows):
    lines = [":scores:dm_stormkeep:66",
             ":labels:player:score!!,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,kills,deaths<,,suicides<,dmg,dmgtaken<,rounds_pl,elo,,,,,,,,,"]
    for number, (name, score) in enumerate(rows, start=1):
        values = [str(score)] + ["0"] * 33 + [str(max(score, 0)), "1", "0", "0", "100", "100", "0", "-2"] + ["0"] * 9
        lines.append(f":player:see-labels:{','.join(values)}:60:-1:{number}:{name}")
    return lines + [":end", ":gameover"]


def _proposal(client, user):
    _as(user)
    listed = client.get("/lancommander/match-servers").json()["servers"]
    return listed[0]["proposal"] if listed else "no server"


def test_the_score_read_on_the_server_is_proposed_then_accepted(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    assert client.put(f"/lancommander/games/{cup.game.id}/servers", json={"score_reader": "xonotic", "commands": "hostname {match}"}).status_code == 200
    _give(client, cup, 1)
    # what the reader needs printed comes first, then the game's own commands
    assert server.commands[SERVER_1] == ["sv_eventlog 1", "sv_eventlog_console 1", "sv_logscores_console 1", "hostname Player1 vs Player2"]

    # A table printed before the server was given to this match belongs to another one
    server.print(SERVER_1, _table(("Player1", 1), ("Player2", 9)), when=utcnow() - datetime.timedelta(hours=1))
    asyncio.run(servers.reconcile(db_session))
    assert _proposal(client, _player(db_session, "Player1")) is None

    server.print(SERVER_1, [":gamestart:dm_stormkeep:0.1"] + _table(("^1Player2", 3), ("[BOT]Gator", 0), ("player1", 7)))
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    proposal = _proposal(client, _player(db_session, "Player1"))
    assert proposal["score"] == [7, 3] and proposal["source"] == "Xonotic" and proposal["reason"] == ""
    assert not asyncio.run(servers.reconcile(db_session))["changed"]   # read again: nothing new

    # Accepted (here by an organiser): the score goes in and the server is freed
    _as(_player(db_session, "admin"))
    res = client.put(f"/tournaments/{cup.id}/score", json={"match_s": 1, "match_r": 1, "match_m": 1, "score": proposal["score"]})
    assert res.status_code == 200, res.text
    asyncio.run(servers.reconcile(db_session))
    assert db_session.query(models.LanCommanderMatchServer).count() == 0
    assert server.states[SERVER_1] == 1


def test_a_player_missing_from_the_table_gives_no_score(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    client.put(f"/lancommander/games/{cup.game.id}/servers", json={"score_reader": "xonotic"})
    _give(client, cup, 1)
    server.print(SERVER_1, _table(("Player1", 4), ("SomeoneElse", 2)))
    asyncio.run(servers.reconcile(db_session))
    proposal = _proposal(client, _player(db_session, "Player2"))
    assert proposal["score"] is None and proposal["reason"] == "missing_players"
    assert proposal["sides"][1]["missing"] == ["Player2"]


def test_no_reader_no_reading(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    _give(client, cup, 1)
    server.print(SERVER_1, _table(("Player1", 4), ("Player2", 2)))
    asyncio.run(servers.reconcile(db_session))
    assert _proposal(client, _player(db_session, "Player1")) is None
    assert not any(call.endswith("/Log") for call in server.calls)


def test_an_unknown_reader_is_refused(client, db_session, server):
    _enable(client)
    cup = _running_cup(db_session)
    assert client.put(f"/lancommander/games/{cup.game.id}/servers", json={"score_reader": "doom"}).status_code == 422


# ------------------------------------------------------------------ one player of each side accepts
def _proposed_duel(client, db_session, server):
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    for name in ("Player1", "Player2"):
        db_session.add(models.TournamentParticipant(tournament_id=cup.id, user_id=_player(db_session, name).id))
    db_session.commit()
    client.put(f"/lancommander/games/{cup.game.id}/servers", json={"score_reader": "xonotic"})
    row_id = _give(client, cup, 1).json()["id"]
    server.print(SERVER_1, _table(("Player1", 6), ("Player2", 2)))
    asyncio.run(servers.reconcile(db_session))
    return cup, row_id



def test_both_sides_must_accept(client, db_session, server):
    cup, row_id = _proposed_duel(client, db_session, server)
    _as(_player(db_session, "Player1"))
    mine = client.get("/lancommander/match-servers").json()["servers"][0]
    assert mine["my_side"] == 0 and mine["proposal"]["accepted"] == {}
    first = client.post(f"/lancommander/match-servers/{row_id}/accept").json()
    assert first == {"entered": False, "accepted": {"0": "Player1"}}
    assert client.post(f"/lancommander/match-servers/{row_id}/accept").json()["entered"] is False   # twice: still waiting
    db_session.expire_all()
    assert cup.bracket[0]["score"] == [None, None]

    _as(_player(db_session, "Player2"))
    assert client.get("/lancommander/match-servers").json()["servers"][0]["my_side"] == 1
    second = client.post(f"/lancommander/match-servers/{row_id}/accept").json()
    assert second == {"entered": True, "accepted": {"0": "Player1", "1": "Player2"}}
    db_session.expire_all()
    assert cup.bracket[0]["score"] == [6, 2]


def test_an_organiser_alone_is_enough(client, db_session, server):
    cup, row_id = _proposed_duel(client, db_session, server)
    _as(_player(db_session, "admin"))
    assert client.post(f"/lancommander/match-servers/{row_id}/accept").json()["entered"] is True
    db_session.expire_all()
    assert cup.bracket[0]["score"] == [6, 2]


def test_someone_else_cannot_accept(client, db_session, server):
    cup, row_id = _proposed_duel(client, db_session, server)
    _as(_player(db_session, "Player3"))
    assert client.post(f"/lancommander/match-servers/{row_id}/accept").status_code == 403
    assert client.get("/lancommander/match-servers").json()["servers"][0]["my_side"] is None


def test_a_new_table_drops_the_agreements(client, db_session, server):
    cup, row_id = _proposed_duel(client, db_session, server)
    _as(_player(db_session, "Player1"))
    client.post(f"/lancommander/match-servers/{row_id}/accept")
    # the players played the match again: its table replaces the one Player1 accepted
    server.print(SERVER_1, _table(("Player1", 1), ("Player2", 5)))
    assert asyncio.run(servers.reconcile(db_session))["changed"]
    proposal = client.get("/lancommander/match-servers").json()["servers"][0]["proposal"]
    assert proposal["score"] == [1, 5] and proposal["accepted"] == {}
    _as(_player(db_session, "Player2"))
    assert client.post(f"/lancommander/match-servers/{row_id}/accept").json()["entered"] is False
