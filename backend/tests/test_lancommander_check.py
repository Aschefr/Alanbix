"""The LANCommander link looked over before the LAN (GET /lancommander/check)."""
import httpx

from app import lancommander as lc
from app import lancommander_frontal as frontal
from app import models
from app.clock import utcnow
from app.main import app

from test_lancommander import GAME_A, URL, _as, _enable, _player
from test_lancommander_servers import SERVER_1, _make_admin, _running_cup, server  # noqa: F401  (the fixture)

JOIN = {"type": 3, "name": "Join", "arguments": "+connect {ServerHost}:{ServerPort}"}
FRONTAL = "http://lan-server.test:1338"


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


def _install_frontal(monkeypatch, server, behaviour="ok"):
    """Route calls to FRONTAL through a fake Caddy (calling Alanbix's real /lancommander/frontal/check),
    while keeping calls to LANCommander on the fake server."""
    seen_requests = []

    async def handle(request: httpx.Request) -> httpx.Response:
        if request.url.port != 1338:
            return server.handle(request)
        seen_requests.append(request)
        if behaviour == "unreachable":
            raise httpx.ConnectError("connection refused")
        if behaviour in ("ok", "upstream_502", "forged_probe"):
            # Mirror Caddy's @download matcher (method GET + download path) and forward_auth
            if request.method == "GET" and frontal.DOWNLOAD.match(request.url.path):
                probe = "wrong-token" if behaviour == "forged_probe" else request.headers.get(frontal.PROBE_HEADER, "")
                fwd_headers = {
                    "X-Forwarded-Method": request.method,
                    "X-Forwarded-Uri": request.url.path,
                }
                if probe:
                    fwd_headers[frontal.PROBE_HEADER] = probe
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://alanbix.test") as asgi:
                    auth_res = await asgi.get("/lancommander/frontal/check", headers=fwd_headers, follow_redirects=False)
                if auth_res.status_code != 204:
                    return httpx.Response(auth_res.status_code, headers=dict(auth_res.headers))
        if behaviour == "upstream_502":
            return httpx.Response(502)
        return server.handle(request)

    monkeypatch.setattr(lc, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handle)))
    return seen_requests


def test_frontal_is_only_checked_at_full_sharing_level(client, db_session, server, monkeypatch):  # noqa: F811
    _enable(client)
    _install_frontal(monkeypatch, server, behaviour="unreachable")
    assert client.put("/lancommander/frontal", json={"mode": "full", "url": FRONTAL}).status_code == 200
    assert client.put("/lancommander/frontal", json={"mode": "verified"}).status_code == 200
    assert "frontal" not in _lines(client)[1]
    assert client.put("/lancommander/frontal", json={"mode": "off"}).status_code == 200
    assert "frontal" not in _lines(client)[1]


def test_frontal_check_ok_when_caddy_asks_alanbix_and_relays_to_lancommander(client, db_session, server, monkeypatch):  # noqa: F811
    _enable(client)
    seen = _install_frontal(monkeypatch, server, behaviour="ok")
    assert client.put("/lancommander/frontal", json={"mode": "full", "url": FRONTAL}).status_code == 200

    # Also verifies the frontal line runs even when servers returns early (account is not Administrator)
    lines, order = _lines(client)
    assert "frontal" in order and order.index("frontal") < order.index("servers")
    assert lines["frontal"] == {"key": "frontal", "state": "ok", "params": {"url": FRONTAL}}
    assert len(seen) == 1
    assert seen[0].method == "GET"
    assert seen[0].url.path == f"/api/Games/{frontal.PROBE_UUID}/Download"
    assert "authorization" not in {k.lower() for k in seen[0].headers}
    assert not frontal._probes


def test_frontal_check_fails_when_frontal_does_not_ask_alanbix(client, db_session, server, monkeypatch):  # noqa: F811
    _enable(client)
    assert client.put("/lancommander/frontal", json={"mode": "full", "url": FRONTAL}).status_code == 200

    # Case 1: address answers HTTP directly without calling /lancommander/frontal/check
    _install_frontal(monkeypatch, server, behaviour="direct")
    lines, _ = _lines(client)
    assert lines["frontal"] == {"key": "frontal", "state": "fail", "params": {"reason": "not_checking", "url": FRONTAL}}
    assert not frontal._probes

    # Case 2: forged/wrong probe token cannot pass as OK
    _install_frontal(monkeypatch, server, behaviour="forged_probe")
    lines, _ = _lines(client)
    assert lines["frontal"] == {"key": "frontal", "state": "fail", "params": {"reason": "not_checking", "url": FRONTAL}}
    assert not frontal._probes


def test_frontal_check_fails_when_upstream_or_frontal_is_down(client, db_session, server, monkeypatch):  # noqa: F811
    _enable(client)
    assert client.put("/lancommander/frontal", json={"mode": "full", "url": FRONTAL}).status_code == 200

    _install_frontal(monkeypatch, server, behaviour="upstream_502")
    lines, _ = _lines(client)
    assert lines["frontal"] == {"key": "frontal", "state": "fail", "params": {"reason": "upstream", "url": FRONTAL}}
    assert not frontal._probes

    _install_frontal(monkeypatch, server, behaviour="unreachable")
    lines, _ = _lines(client)
    assert lines["frontal"] == {"key": "frontal", "state": "fail", "params": {"reason": "unreachable", "url": FRONTAL}}
    assert not frontal._probes


def test_frontal_loopback_address_is_flagged(client, db_session, server, monkeypatch):  # noqa: F811
    _enable(client)
    _install_frontal(monkeypatch, server, behaviour="ok")
    assert client.put("/lancommander/frontal", json={"mode": "full", "url": "http://127.0.0.1:1338"}).status_code == 200
    lines, _ = _lines(client)
    assert lines["address"] == {"key": "address", "state": "warn", "params": {"url": "http://127.0.0.1:1338"}}
    assert lines["frontal"]["state"] == "ok"
