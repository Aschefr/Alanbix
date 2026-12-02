"""The projector's "matches to play" (GET /dashboard/matches-to-play): public, one match per player."""
from app import models

from test_lancommander import _as, _enable, _player
from test_lancommander_servers import _give, _make_admin, _running_cup, _score, server  # noqa: F401  (the fixture)


def _labels(client):
    res = client.get("/dashboard/matches-to-play")
    assert res.status_code == 200, res.text
    return [(m["tournament"], m["label"]) for m in res.json()["matches"]]


def test_the_ready_matches_of_running_tournaments_without_signing_in(client, db_session):
    cup = _running_cup(db_session)
    client.headers.pop("Authorization", None)
    assert _labels(client) == [("Cup", "Player1 vs Player2"), ("Cup", "Player3 vs Player4")]
    first = client.get("/dashboard/matches-to-play").json()["matches"][0]
    assert (first["game"], first["s"], first["r"], first["m"], first["server"]) == ("Alpha Arena", 1, 1, 1, None)
    _score(db_session, cup, 1, [2, 0])                   # played: no longer called
    assert _labels(client) == [("Cup", "Player3 vs Player4")]


def test_a_hidden_or_finished_tournament_calls_nobody(client, db_session):
    cup = _running_cup(db_session)
    cup.is_hidden = True
    db_session.commit()
    assert _labels(client) == []
    cup.is_hidden, cup.status = False, "DONE"
    db_session.commit()
    assert _labels(client) == []


def test_in_a_championship_each_player_is_called_to_one_match(client, db_session):
    game = models.Game(name="Alpha Arena")
    db_session.add(game)
    db_session.commit()
    a, b, c, d = (_player(db_session, f"Player{i}").id for i in range(1, 5))
    rounds = [[(a, b), (c, d)], [(a, c), (b, d)], [(a, d), (b, c)]]
    bracket = [{"id": {"s": 1, "r": r + 1, "m": m + 1}, "p": list(pair), "score": [None, None]}
               for r, pairs in enumerate(rounds) for m, pair in enumerate(pairs)]
    league = models.Tournament(name="League", status="RUNNING", game_id=game.id, config={"bracket_type": "round_robin"}, bracket=bracket)
    db_session.add(league)
    db_session.commit()
    assert _labels(client) == [("League", "Player1 vs Player2"), ("League", "Player3 vs Player4")]
    _score(db_session, league, 1, [1, 0])                # Player1 and Player2 are free: their next matches wait for the others
    assert _labels(client) == [("League", "Player3 vs Player4")]
    _score(db_session, league, 2, [1, 0])
    assert _labels(client) == [("League", "Player1 vs Player3"), ("League", "Player2 vs Player4")]


def test_a_match_with_its_server_comes_first_with_where_to_join(client, db_session, server):  # noqa: F811
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    _give(client, cup, 2)                                 # a LANCommander server for the second match
    _give(client, cup, 1, address="game-box.test:27015")  # an address typed by hand for the first
    _as(_player(db_session, "Player1"))
    got = client.get("/dashboard/matches-to-play").json()["matches"]
    assert [(m["label"], m["server"]) for m in got] == [
        ("Player1 vs Player2", {"name": "", "address": "game-box.test:27015"}),
        ("Player3 vs Player4", {"name": "Arena 1", "address": "lan-server.test:27015"}),
    ]


def test_with_the_link_off_no_server_is_named(client, db_session, server):  # noqa: F811
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    _give(client, cup, 1)
    client.put("/lancommander/config", json={"enabled": False})
    assert [m["server"] for m in client.get("/dashboard/matches-to-play").json()["matches"]] == [None, None]
