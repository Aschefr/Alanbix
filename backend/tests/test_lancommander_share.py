"""Game sharing between the PCs of the LAN: Alanbix is the tracker of Alanbix Pilote's relays."""
import hashlib

from app import lancommander_share as share
from app import models

from test_lancommander import GAME_A, _as, _enable, _player, _tournament, server  # noqa: F401  (server: the fixture)
from test_lancommander_pc_link import _first_setup, _script

ARCHIVE = b"PK" + bytes(range(256)) * 40
SHA = hashlib.sha256(ARCHIVE).hexdigest()


def _lan(client, db, server, players=("Player1", "Player2", "Player3", "Player4")):
    """A LAN with one game on LANCommander, and the report token of each player's Alanbix Pilote."""
    _enable(client)
    server.archives[GAME_A] = [{"id": "ARCH-1", "createdOn": "2026-12-01T10:00:00", "compressedSize": len(ARCHIVE), "uncompressedSize": 9000}]
    server.files[GAME_A] = ARCHIVE
    tokens = {}
    for name in players:
        _tournament(db, _player(db, name), name=f"Cup {name}")
        tokens[name] = _first_setup(client, db, name)[1]["report_token"]
    _script()
    return tokens


def _source(client, token, game=GAME_A):
    res = client.post("/lancommander/share/source", json={"token": token, "game": game})
    assert res.status_code == 200, res.text
    return res.json()


def _sharing(client, token, ip, sha=SHA, game=GAME_A):
    res = client.post("/lancommander/share/state", json={"token": token, "url": f"http://{ip}:47200",
                                                         "copies": [{"game": game, "sha256": sha, "size": len(ARCHIVE)}]})
    assert res.status_code == 200, res.text


def _done(client, token, transfer, ok=True, reason=""):
    res = client.post("/lancommander/share/done", json={"token": token, "transfer": transfer, "ok": ok, "reason": reason})
    assert res.status_code == 200, res.text


def test_only_a_pilote_of_the_lan_asks_and_only_for_a_game_of_the_lan(client, db_session, server):
    tokens = _lan(client, db_session, server, ("Player1",))
    assert client.post("/lancommander/share/source", json={"token": "nope", "game": GAME_A}).status_code == 404
    other = "0f000000-0000-4000-8000-00000000000f"
    assert client.post("/lancommander/share/source", json={"token": tokens["Player1"], "game": other}).status_code == 404
    assert client.post("/lancommander/share/state", json={"token": "nope"}).status_code == 404


def test_the_first_pc_takes_the_server_while_alanbix_hashes_the_archive_once(client, db_session, server):
    tokens = _lan(client, db_session, server)
    first = _source(client, tokens["Player1"])
    assert first["peer"] is None and first["sha256"] is None
    assert first["size"] == len(ARCHIVE) and first["installed"] == 9000
    # computed once, right after that answer, from the server's own archive
    assert len([d for d in server.downloads if d[1] == GAME_A]) == 1
    again = _source(client, tokens["Player2"])
    assert again["sha256"] == SHA and again["peer"] is None   # nobody shares it yet
    assert len([d for d in server.downloads if d[1] == GAME_A]) == 1
    assert db_session.get(models.LanCommanderArchiveHash, GAME_A).sha256 == SHA

    # A new archive on the server: a new hash
    server.archives[GAME_A].append({"id": "ARCH-2", "createdOn": "2026-12-02T10:00:00", "compressedSize": 10, "uncompressedSize": 20})
    server.files[GAME_A] = b"new"
    share.lc._sizes.clear()
    assert _source(client, tokens["Player3"])["sha256"] is None
    assert _source(client, tokens["Player3"])["sha256"] == hashlib.sha256(b"new").hexdigest()


def test_a_pc_that_shares_is_offered_with_a_ticket_that_works_once(client, db_session, server):
    tokens = _lan(client, db_session, server)
    _source(client, tokens["Player1"])          # starts the hash
    _sharing(client, tokens["Player1"], "10.0.0.11")
    got = _source(client, tokens["Player2"])
    assert got["peer"]["name"] == "Player1" and got["peer"]["url"] == "http://10.0.0.11:47200"
    ticket = {"game": GAME_A, "ticket": got["peer"]["ticket"]}
    # only the PC that is to send may ask, and once
    assert client.post("/lancommander/share/ticket", json={**ticket, "token": tokens["Player3"]}).status_code == 403
    assert client.post("/lancommander/share/ticket", json={**ticket, "token": tokens["Player1"]}).status_code == 200
    assert client.post("/lancommander/share/ticket", json={**ticket, "token": tokens["Player1"]}).status_code == 403
    _done(client, tokens["Player2"], got["transfer"])
    _as(_player(db_session, "Player2"))
    view = client.get("/lancommander/me").json()["share"]
    assert view["copies"][GAME_A]["via"] == "lan" and view["copies"][GAME_A]["source"] == "Player1"
    _as(_player(db_session, "Player1"))
    assert client.get("/lancommander/me").json()["share"]["copies"][GAME_A]["uploads"] == 1


def test_a_copy_with_another_hash_is_never_offered(client, db_session, server):
    tokens = _lan(client, db_session, server)
    _source(client, tokens["Player1"])
    _sharing(client, tokens["Player1"], "10.0.0.11", sha="0" * 64)
    assert _source(client, tokens["Player2"])["peer"] is None


def test_two_uploads_at_most_per_pc(client, db_session, server):
    tokens = _lan(client, db_session, server)
    _source(client, tokens["Player1"])
    _sharing(client, tokens["Player1"], "10.0.0.11")
    assert _source(client, tokens["Player2"])["peer"]["name"] == "Player1"
    third = _source(client, tokens["Player3"])
    assert third["peer"]["name"] == "Player1"
    assert _source(client, tokens["Player4"])["peer"] is None   # Player1 is sending twice already
    _done(client, tokens["Player3"], third["transfer"])
    _sharing(client, tokens["Player3"], "10.0.0.13")
    # the least busy one first
    assert _source(client, tokens["Player4"])["peer"]["name"] == "Player3"


def test_a_bad_copy_excludes_its_pc_and_a_retry_never_gets_the_same_pc(client, db_session, server):
    tokens = _lan(client, db_session, server)
    _source(client, tokens["Player1"])
    _sharing(client, tokens["Player1"], "10.0.0.11")
    _sharing(client, tokens["Player2"], "10.0.0.12")
    first = _source(client, tokens["Player3"])
    bad = first["peer"]["name"]
    # The launcher retries before the first try is reported: never the PC it was taking it from
    retry = _source(client, tokens["Player3"])
    assert retry["peer"]["name"] != bad
    again = _source(client, tokens["Player3"])
    assert again["peer"] is None   # both PCs were tried: the server
    _done(client, tokens["Player3"], first["transfer"], ok=False, reason="mismatch")
    # Anyone else: not the PC that sent a bad copy
    assert _source(client, tokens["Player4"])["peer"]["name"] != bad


def test_a_pc_gone_from_the_lan_is_no_longer_offered(client, db_session, server):
    tokens = _lan(client, db_session, server)
    _source(client, tokens["Player1"])
    _sharing(client, tokens["Player1"], "10.0.0.11")
    got = _source(client, tokens["Player2"])
    _done(client, tokens["Player2"], got["transfer"], ok=False, reason="unreachable")
    assert _source(client, tokens["Player3"])["peer"] is None
    # Its Alanbix Pilote opens again: offered again
    _sharing(client, tokens["Player1"], "10.0.0.11")
    assert _source(client, tokens["Player3"])["peer"]["name"] == "Player1"
    # Its window closes: no longer
    client.post("/lancommander/share/state", json={"token": tokens["Player1"], "url": None})
    assert _source(client, tokens["Player4"])["peer"] is None


def test_the_page_shows_sources_shares_counts_and_the_disk(client, db_session, server):
    tokens = _lan(client, db_session, server)
    first = _source(client, tokens["Player1"])
    _done(client, tokens["Player1"], first["transfer"])
    res = client.post("/lancommander/share/state", json={
        "token": tokens["Player1"], "url": "http://10.0.0.11:47200",
        "copies": [{"game": GAME_A, "sha256": SHA, "size": len(ARCHIVE)}],
        "disk": {"total": 500_000_000_000, "free": 120_000_000_000}})
    assert res.status_code == 200
    _as(_player(db_session, "Player1"))
    me = client.get("/lancommander/me").json()
    assert me["share"]["copies"][GAME_A] == {"via": "server", "source": None, "shared": True, "size": len(ARCHIVE), "uploads": 0, "dropped": ""}
    assert me["share"]["sharing"] is True
    assert me["disk"]["total"] == 500_000_000_000 and me["disk"]["free"] == 120_000_000_000
    _as(_player(db_session, "Player2"))
    other = client.get("/lancommander/me").json()
    assert other["share"]["holders"] == {GAME_A: 1} and other["disk"] is None

    # Room ran short: the copy goes first, and the page says why
    _script()
    client.post("/lancommander/share/state", json={"token": tokens["Player1"], "url": "http://10.0.0.11:47200",
                                                   "dropped": [{"game": GAME_A, "reason": "space"}]})
    _as(_player(db_session, "Player1"))
    copy = client.get("/lancommander/me").json()["share"]["copies"][GAME_A]
    assert copy["shared"] is False and copy["dropped"] == "space"
    _as(_player(db_session, "Player2"))
    assert client.get("/lancommander/me").json()["share"]["holders"] == {}


def test_a_lan_address_only(client, db_session, server):
    tokens = _lan(client, db_session, server, ("Player1",))
    client.post("/lancommander/share/state", json={"token": tokens["Player1"], "url": "http://evil.example:80/x"})
    assert share._online == {}


def test_two_pcs_of_one_player_each_share_and_the_second_does_not_stop_the_first(client, db_session, server):
    tokens = _lan(client, db_session, server, ("Player1", "Player2"))
    _source(client, tokens["Player1"])
    _sharing(client, tokens["Player1"], "10.0.0.11")
    # Player1 sets up a second PC (a new code): their first PC keeps its token and goes on sharing
    second = _first_setup(client, db_session, "Player1")[1]
    _script()
    assert _source(client, tokens["Player2"])["peer"]["url"] == "http://10.0.0.11:47200"
    # The second PC may take the game from the first one, and then share it too
    got = _source(client, second["report_token"])
    assert got["peer"]["url"] == "http://10.0.0.11:47200"
    _done(client, second["report_token"], got["transfer"])
    _sharing(client, second["report_token"], "10.0.0.21")
    assert len(share.holders(db_session, GAME_A, SHA)) == 2
    _as(_player(db_session, "Player1"))
    view = client.get("/lancommander/me").json()["share"]
    assert view["copies"][GAME_A]["shared"] is True and view["copies"][GAME_A]["uploads"] == 1 and view["sharing"] is True
    _as(_player(db_session, "Player2"))
    assert client.get("/lancommander/me").json()["share"]["holders"] == {GAME_A: 2}


def test_the_link_of_another_player_never_names_the_pc(client, db_session, server):
    _lan(client, db_session, server, ("Player1",))
    mine = _first_setup(client, db_session, "Player1")[1]
    player2 = _player(db_session, "Player2")
    _as(player2)
    code = client.post("/lancommander/pairing").json()["code"]
    _script()
    theirs = client.post("/lancommander/setup", json={"code": code, "known_link": mine["link"]}).json()
    assert theirs["link"] != mine["link"] and theirs["username"] == "Player2"


def test_a_forgotten_pc_takes_its_copies_with_it(client, db_session, server):
    tokens = _lan(client, db_session, server, ("Player1", "Player2"))
    second = _first_setup(client, db_session, "Player1")[1]
    _script()
    _source(client, second["report_token"])
    _sharing(client, second["report_token"], "10.0.0.21")
    pc = db_session.query(models.LanCommanderPcLink).filter(models.LanCommanderPcLink.user_id == _player(db_session, "Player1").id) \
        .order_by(models.LanCommanderPcLink.id.desc()).first().id
    assert db_session.query(models.LanCommanderCopy).filter(models.LanCommanderCopy.pc_link_id == pc).count() == 1
    # Its cleaning removes the launcher and forgets the PC: SQLite may give its id to the next PC set up,
    # which must not inherit a copy it never had
    _script()
    assert client.post("/lancommander/unlink", json={"link": second["link"]}).status_code == 200
    db_session.expire_all()
    assert db_session.query(models.LanCommanderCopy).filter(models.LanCommanderCopy.pc_link_id == pc).count() == 0
    assert share.holders(db_session, GAME_A, SHA) == []
    assert _source(client, tokens["Player2"])["peer"] is None
