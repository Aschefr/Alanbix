"""The LANCommander link looked over before the LAN (GET /lancommander/check)."""
from app import lancommander as lc
from app import models
from app.clock import utcnow

from test_lancommander import GAME_A, URL, _as, _enable, _player
from test_lancommander_servers import SERVER_1, _make_admin, _running_cup, server  # noqa: F401  (the fixture)

JOIN = {"type": 3, "name": "Join", "arguments": "+connect {ServerHost}:{ServerPort}"}


def _lines(client):
    res = client.get("/lancommander/check")
    assert res.status_code == 200, res.text
    return {line["key"]: line for line in res.json()["lines"]}, [line["key"] for line in res.json()["lines"]]


def test_the_check_is_for_administrators_of_a_linked_lan(client, db_session, server):  # noqa: F811
    assert client.get("/lancommander/check").status_code == 404   # the link is off


def test_a_silent_server_is_the_only_line(client, db_session, server):  # noqa: F811
    _enable(client)
    server.down = True
    lines, order = _lines(client)
    assert order == ["server"] and lines["server"]["state"] == "fail" and lines["server"]["params"]["reason"] == "unreachable"


def test_a_lan_set_up_all_the_way_is_all_green(client, db_session, server):  # noqa: F811
    _enable(client)
    _make_admin(server)
    cup = _running_cup(db_session)
    server.actions[GAME_A] = [{"type": 1, "name": "Play", "arguments": ""}, JOIN]
    db_session.add(models.LanCommanderInstall(user_id=_player(db_session).id, lc_game_id=GAME_A, status="installed", updated_at=utcnow()))
    db_session.commit()
    lines, order = _lines(client)
    assert order == ["server", "launcher", "launcher", "games", "webhook", "servers", "join"]
    assert all(line["state"] == "ok" for line in client.get("/lancommander/check").json()["lines"])
    assert lines["games"]["params"] == {"count": 1}
    assert lines["servers"]["params"] == {"count": 2, "games": cup.game.name}
    assert lines["webhook"]["params"]["when"].endswith("Z")


def test_what_will_bite_is_named(client, db_session, server):  # noqa: F811
    _enable(client)
    _make_admin(server)
    _running_cup(db_session)                                   # tied, with servers, but no Join action
    db_session.add(models.Game(name="Old Game", lancommander_id="0c000000-0000-4000-8000-00000000000c"))   # LANCommander no longer has it
    other = models.Game(name="Board Game")                     # needed by a tournament, not tied
    db_session.add(other)
    db_session.commit()
    db_session.add(models.Tournament(name="Evening", status="OPEN", game_id=other.id))
    db_session.commit()
    server.launchers = {"Windows": 302}                        # Windows fetched from the Internet, Linux absent

    res = client.get("/lancommander/check").json()["lines"]
    by_key = {}
    for line in res:
        by_key.setdefault(line["key"], []).append(line)
    assert [(l["state"], l["params"]["platform"], l["params"]["source"]) for l in by_key["launcher"]] == [
        ("warn", "Windows", "internet"), ("warn", "Linux", "missing")]
    assert by_key["games_gone"][0]["state"] == "fail" and by_key["games_gone"][0]["params"]["games"] == "Old Game"
    assert by_key["games"][0]["state"] == "warn" and by_key["games"][0]["params"]["games"] == "Board Game"
    assert by_key["webhook"][0]["state"] == "info"
    assert by_key["join"][0]["state"] == "warn" and by_key["join"][0]["params"]["games"] == "Alpha Arena"


def test_without_the_role_or_without_servers_the_match_servers_are_only_mentioned(client, db_session, server):  # noqa: F811
    _enable(client)
    _running_cup(db_session)
    lines, order = _lines(client)
    assert lines["servers"]["state"] == "info" and lines["servers"]["params"]["reason"] == "forbidden"
    assert lines["servers"]["params"]["account"] == lc.SERVICE_USERNAME and "join" not in order

    _make_admin(server)
    server.servers = []
    lines, order = _lines(client)
    assert lines["servers"] == {"key": "servers", "state": "info", "params": {"reason": "none"}} and "join" not in order


def test_an_address_only_this_machine_understands_is_flagged(client, db_session, server):  # noqa: F811
    client.put("/lancommander/config", json={"url": "http://127.0.0.1:1337", "enabled": True})
    lines, _ = _lines(client)
    assert lines["address"]["state"] == "warn"
    client.put("/lancommander/config", json={"url": URL, "enabled": True})
    assert "address" not in _lines(client)[1]
