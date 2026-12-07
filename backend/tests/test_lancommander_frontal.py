"""The frontal before LANCommander: Caddy asks Alanbix about each game download a launcher starts on its own,
and Alanbix sends it to a PC of the LAN that shares a verified copy, or lets it go on to the server."""
import pytest

from app import lancommander_frontal as frontal
from app import models

from test_lancommander import GAME_A, server  # noqa: F401  (server: the fixture)
from test_lancommander_share import SHA, _lan, _sharing, _source

FRONTAL = "http://lan-server.test:1338"


@pytest.fixture()
def answering(monkeypatch):
    """The PCs of the LAN that answer on their sharing port."""
    alive = set()

    async def answers(url):
        return url in alive
    monkeypatch.setattr(frontal, "_answers", answers)
    frontal.reset()
    return alive


def _session(db, name):
    """The LANCommander session Alanbix opened for this player, as their launcher sends it."""
    player = db.query(models.User).filter(models.User.username == name).first()
    return "Bearer " + db.query(models.LanCommanderAccount).filter(models.LanCommanderAccount.user_id == player.id).first().access_token


def _ask(client, session, ip, game=GAME_A, method="GET"):
    """What Caddy's forward_auth sends: the launcher's own headers, and where it was going."""
    return client.get("/lancommander/frontal/check", follow_redirects=False, headers={
        "Authorization": session, "X-Forwarded-For": ip, "X-Forwarded-Method": method,
        "X-Forwarded-Uri": f"/api/Games/{game}/Download"})


def _ready(client, db, server, answering):
    """Player1's PC (10.0.0.11) shares a verified copy; the frontal is set."""
    tokens = _lan(client, db, server)
    _source(client, tokens["Player1"])          # Alanbix hashes the archive
    _sharing(client, tokens["Player1"], "10.0.0.11")
    answering.add("http://10.0.0.11:47200")
    assert client.put("/lancommander/frontal", json={"mode": "full", "url": FRONTAL + "/"}).json()["url"] == FRONTAL
    return tokens


def test_the_levels_the_organiser_may_choose(client, db_session, server):
    assert client.get("/lancommander/frontal").json()["mode"] == "verified"   # the default
    assert client.put("/lancommander/frontal", json={"mode": "everything"}).status_code == 400
    assert client.put("/lancommander/frontal", json={"mode": "full"}).status_code == 400   # no address yet
    # the frontal cannot be LANCommander's own address: Alanbix and Pilote must reach LANCommander itself
    same = client.get("/lancommander/frontal").json()["lancommander_url"]
    assert client.put("/lancommander/frontal", json={"mode": "full", "url": same}).status_code == 400
    assert client.put("/lancommander/frontal", json={"mode": "off"}).json()["mode"] == "off"


def test_sharing_off_every_game_comes_from_the_server(client, db_session, server, answering):
    tokens = _lan(client, db_session, server)
    _source(client, tokens["Player1"])
    _sharing(client, tokens["Player1"], "10.0.0.11")
    client.put("/lancommander/frontal", json={"mode": "off"})
    assert _source(client, tokens["Player2"])["peer"] is None
    # a PC that says it shares is not offered while it is off
    _sharing(client, tokens["Player1"], "10.0.0.11")
    assert not frontal.share._online
    from test_lancommander_pc_link import _first_setup
    assert _first_setup(client, db_session, "Player3")[1]["sharing"] is False


def test_off_by_default_every_download_goes_on_to_lancommander(client, db_session, server, answering):
    tokens = _lan(client, db_session, server)
    _source(client, tokens["Player1"])
    _sharing(client, tokens["Player1"], "10.0.0.11")
    answering.add("http://10.0.0.11:47200")
    assert _ask(client, _session(db_session, "Player2"), "10.0.0.12").status_code == 204


def test_a_launcher_is_sent_to_a_pc_that_shares_with_a_ticket_for_its_relay(client, db_session, server, answering):
    tokens = _ready(client, db_session, server, answering)
    res = _ask(client, _session(db_session, "Player2"), "10.0.0.12")
    assert res.status_code == 302
    where = res.headers["location"]
    assert where.startswith(f"http://10.0.0.11:47200/archives/{GAME_A}?ticket=")
    ticket = where.split("ticket=", 1)[1]
    # The sharing PC's relay checks the ticket as for a relay of the LAN, once
    asked = {"token": tokens["Player1"], "ticket": ticket, "game": GAME_A}
    assert client.post("/lancommander/share/ticket", json=asked).status_code == 200
    assert client.post("/lancommander/share/ticket", json=asked).status_code == 403
    # then says it sent it: its slot is free and the send counts on its page
    assert client.post("/lancommander/share/sent", json={"token": tokens["Player1"], "ticket": ticket, "ok": True}).status_code == 200
    assert client.post("/lancommander/share/sent", json={"token": tokens["Player1"], "ticket": ticket, "ok": True}).status_code == 404
    assert db_session.query(models.LanCommanderCopy).filter_by(user_id=db_session.query(models.User)
                                                               .filter_by(username="Player1").first().id).first().uploads == 1


def test_only_a_launcher_with_a_lancommander_session_and_only_a_game_download(client, db_session, server, answering):
    _ready(client, db_session, server, answering)
    assert _ask(client, "Bearer not-a-session", "10.0.0.12").status_code == 204
    assert _ask(client, "", "10.0.0.12").status_code == 204
    assert _ask(client, _session(db_session, "Player2"), "10.0.0.12", method="HEAD").status_code == 204
    res = client.get("/lancommander/frontal/check", headers={"Authorization": _session(db_session, "Player2"),
                     "X-Forwarded-For": "10.0.0.12", "X-Forwarded-Method": "GET", "X-Forwarded-Uri": "/api/Games"})
    assert res.status_code == 204


def test_a_second_try_from_the_same_pc_goes_to_the_server(client, db_session, server, answering):
    _ready(client, db_session, server, answering)
    session = _session(db_session, "Player2")
    assert _ask(client, session, "10.0.0.12").status_code == 302
    # the launcher retries through the frontal when the PC of the LAN cut it off
    assert _ask(client, session, "10.0.0.12").status_code == 204
    # the failed try no longer holds a place of the sender
    assert not [t for t in frontal.share._transfers.values() if t["user"] is None]


def test_after_a_whole_send_the_next_download_is_a_new_one(client, db_session, server, answering):
    tokens = _ready(client, db_session, server, answering)
    session = _session(db_session, "Player2")
    ticket = _ask(client, session, "10.0.0.12").headers["location"].split("ticket=", 1)[1]
    client.post("/lancommander/share/sent", json={"token": tokens["Player1"], "ticket": ticket, "ok": True})
    # uninstalled and installed again a minute later: the LAN again, not the server
    assert _ask(client, session, "10.0.0.12").status_code == 302
    # a send cut halfway leaves the retry rule as it is
    ticket = _ask(client, _session(db_session, "Player3"), "10.0.0.13").headers["location"].split("ticket=", 1)[1]
    client.post("/lancommander/share/sent", json={"token": tokens["Player1"], "ticket": ticket, "ok": False})
    assert _ask(client, _session(db_session, "Player3"), "10.0.0.13").status_code == 204


def test_a_pc_that_does_not_answer_is_skipped_and_nobody_is_sent_to_itself(client, db_session, server, answering):
    tokens = _ready(client, db_session, server, answering)
    answering.clear()
    assert _ask(client, _session(db_session, "Player2"), "10.0.0.12").status_code == 204
    # and it is no longer offered until its Pilote says it shares again
    _sharing(client, tokens["Player1"], "10.0.0.11")
    answering.add("http://10.0.0.11:47200")
    assert _ask(client, _session(db_session, "Player1"), "10.0.0.11").status_code == 204   # its own copy
    assert _ask(client, _session(db_session, "Player3"), "10.0.0.13").status_code == 302


def test_a_pc_sends_to_two_launchers_at_most(client, db_session, server, answering):
    _ready(client, db_session, server, answering)
    assert _ask(client, _session(db_session, "Player2"), "10.0.0.12").status_code == 302
    assert _ask(client, _session(db_session, "Player3"), "10.0.0.13").status_code == 302
    assert _ask(client, _session(db_session, "Player4"), "10.0.0.14").status_code == 204


def test_no_redirect_before_alanbix_knows_the_archive_hash(client, db_session, server, answering):
    tokens = _lan(client, db_session, server)
    _sharing(client, tokens["Player1"], "10.0.0.11", sha=SHA)
    answering.add("http://10.0.0.11:47200")
    client.put("/lancommander/frontal", json={"mode": "full", "url": FRONTAL})
    assert _ask(client, _session(db_session, "Player2"), "10.0.0.12").status_code == 204   # starts the hash
    assert _ask(client, _session(db_session, "Player2"), "10.0.0.12").status_code == 302


def test_pilote_keeps_the_frontal_in_the_launcher_and_talks_to_the_server_itself(client, db_session, server, answering):
    _ready(client, db_session, server, answering)
    from test_lancommander_pc_link import _first_setup
    _, setup = _first_setup(client, db_session, "Player2")
    assert setup["launcher_url"] == FRONTAL and setup["server_url"] == "http://lan-server.test:1337"
    # back to the verified level: the launchers go to LANCommander again, the address stays for later
    assert client.put("/lancommander/frontal", json={"mode": "verified"}).json()["url"] == FRONTAL
    _, setup = _first_setup(client, db_session, "Player3")
    assert setup["launcher_url"] == setup["server_url"] and setup["sharing"] is True
    assert _ask(client, _session(db_session, "Player2"), "10.0.0.12").status_code == 204


def test_the_caddy_lines_send_only_game_downloads_to_alanbix(client):
    text = client.get("/lancommander/frontal/caddyfile", params={"alanbix": "http://10.0.0.2:41481"}).json()["caddyfile"]
    assert "forward_auth @download http://10.0.0.2:41481" in text
    assert "uri /lancommander/frontal/check" in text and "method GET" in text
    assert "reverse_proxy " in text


def test_shipped_caddyfile_matches_generated_template():
    from pathlib import Path
    import yaml
    repo_root = Path(__file__).resolve().parents[2]
    compose = yaml.safe_load((repo_root / "docker-compose.prod.yml").read_text(encoding="utf-8"))
    script = compose["services"]["caddy"]["command"][0]
    start = script.index("cat <<'EOF' > /etc/caddy/Caddyfile\n") + len("cat <<'EOF' > /etc/caddy/Caddyfile\n")
    end = script.index("\nEOF\n", start)
    # Docker Compose unescapes $$ -> $ inside compose strings
    body = script[start:end].replace("$$", "$") + "\n"
    assert body == frontal.caddyfile("http://lancommander:1337", "http://alanbix:41481", ":1337")


def test_sharing_turned_off_during_the_lan_reaches_the_open_pilote_windows(client, db_session, server, answering):
    tokens = _lan(client, db_session, server)
    _source(client, tokens["Player1"])
    _sharing(client, tokens["Player1"], "10.0.0.11")
    assert frontal.share._online
    state = {"token": tokens["Player1"], "url": "http://10.0.0.11:47200", "copies": []}
    assert client.post("/lancommander/share/state", json=state).json()["sharing"] is True
    client.put("/lancommander/frontal", json={"mode": "off"})
    # nobody is offered from that moment, before the windows hear of it
    assert not frontal.share._online
    player2 = db_session.query(models.User).filter(models.User.username == "Player2").first()
    assert frontal.share.page_view(db_session, player2.id)["holders"] == {}   # "Mes jeux" no longer counts it
    # their next word to Alanbix tells them: they stop serving and drop their copies
    assert client.post("/lancommander/share/state", json=state).json()["sharing"] is False
    assert not frontal.share._online
    # on again: the windows start serving again at their next word
    client.put("/lancommander/frontal", json={"mode": "verified"})
    assert client.post("/lancommander/share/state", json=state).json()["sharing"] is True
    assert frontal.share._online


def test_probe_header_marks_live_probe_with_no_side_effects(client, db_session, server, answering):
    _ready(client, db_session, server, answering)
    transfers_before = dict(frontal.share._transfers)
    token = frontal.begin_probe()
    res = client.get("/lancommander/frontal/check", follow_redirects=False, headers={
        frontal.PROBE_HEADER: token,
        "X-Forwarded-For": "10.0.0.12",
        "X-Forwarded-Method": "GET",
        "X-Forwarded-Uri": f"/api/Games/{frontal.PROBE_UUID}/Download",
    })
    assert res.status_code == 204
    assert frontal.end_probe(token) is True
    assert frontal.end_probe(token) is False
    assert not frontal._tried and frontal.share._transfers == transfers_before

    # An unknown probe token does not bypass normal handling or create a probe entry
    res = client.get("/lancommander/frontal/check", follow_redirects=False, headers={
        frontal.PROBE_HEADER: "forged-token",
        "Authorization": _session(db_session, "Player2"),
        "X-Forwarded-For": "10.0.0.12",
        "X-Forwarded-Method": "GET",
        "X-Forwarded-Uri": f"/api/Games/{GAME_A}/Download",
    })
    assert res.status_code == 302
    assert not frontal._probes
