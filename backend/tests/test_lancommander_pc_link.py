"""Alanbix Pilote without a code to type: a PC already set up comes back by itself, and a PC that holds no valid
code asks the signed-in player's page for an agreement."""
import datetime

from app import models
from app.auth import get_current_user
from app.clock import utcnow
from app.main import app
from app.routers import lancommander as lc_router

from test_lancommander import GAME_A, _as, _enable, _player, _tournament, server  # noqa: F401  (server: the fixture)


def _script():
    """Alanbix Pilote has no Alanbix login."""
    app.dependency_overrides.pop(get_current_user, None)


def _first_setup(client, db, name="Player1"):
    player = _player(db, name)
    _as(player)
    code = client.post("/lancommander/pairing").json()["code"]
    _script()
    res = client.post("/lancommander/setup", json={"code": code})
    assert res.status_code == 200, res.text
    return player, res.json()


# ------------------------------------------------------------------ a PC already set up
def test_a_pc_that_was_set_up_comes_back_without_a_code(client, db_session, server):
    _enable(client)
    _tournament(db_session, _player(db_session))
    player, first = _first_setup(client, db_session)
    assert len(first["link"]) > 30
    # only a hash of what the PC keeps is in the database
    row = db_session.query(models.LanCommanderPcLink).one()
    assert row.user_id == player.id and first["link"] not in row.token_hash and len(row.token_hash) == 64

    again = client.post("/lancommander/setup", json={"link": first["link"]})
    assert again.status_code == 200, again.text
    again = again.json()
    assert again["username"] == "Player1" and again["link"] == first["link"]
    assert server.sessions[again["token"]["access_token"]] == "Player1"
    assert again["games"] == [{"id": GAME_A, "name": "Alpha Arena"}]
    assert again["report_token"] != first["report_token"]
    assert db_session.query(models.LanCommanderPcLink).count() == 1   # the same PC, not one more


def test_a_token_nobody_was_given_opens_nothing(client, db_session, server):
    _enable(client)
    _, first = _first_setup(client, db_session)
    for _ in range(lc_router._PAIRING_MAX_FAILURES + 2):
        assert client.post("/lancommander/setup", json={"link": "not-a-token"}).status_code == 404


def test_the_wait_after_wrong_codes_only_guards_the_code(client, db_session, server):
    """A LAN behind one proxy shares its address: wrong codes there must not lock the PCs that hold a token of
    their own, nor the ones waiting for their player's agreement."""
    _enable(client)
    _, first = _first_setup(client, db_session)
    asked = client.post("/lancommander/approval").json()
    for _ in range(lc_router._PAIRING_MAX_FAILURES):
        assert client.post("/lancommander/setup", json={"code": "ZZZZ-ZZZZ"}).status_code == 404
    assert client.post("/lancommander/setup", json={"code": "ZZZZ-ZZZZ"}).status_code == 429
    assert client.post("/lancommander/setup", json={"link": first["link"]}).status_code == 200
    assert client.post("/lancommander/setup", json={"request": asked["request"]}).json() == {"pending": True}


def test_the_cleaning_makes_the_pc_forget_and_be_forgotten(client, db_session, server):
    _enable(client)
    _, first = _first_setup(client, db_session)
    assert client.post("/lancommander/unlink", json={"link": first["link"]}).status_code == 200
    assert db_session.query(models.LanCommanderPcLink).count() == 0
    assert client.post("/lancommander/setup", json={"link": first["link"]}).status_code == 404
    # asked twice, or for a token that never was: no error for the script to deal with
    assert client.post("/lancommander/unlink", json={"link": first["link"]}).status_code == 200
    assert client.post("/lancommander/unlink", json={}).status_code == 200


def test_a_pc_not_seen_for_a_long_time_asks_again(client, db_session, server):
    _enable(client)
    _, first = _first_setup(client, db_session)
    row = db_session.query(models.LanCommanderPcLink).one()
    row.used_at = utcnow() - datetime.timedelta(days=lc_router.LINK_DAYS + 1)
    db_session.commit()
    assert client.post("/lancommander/setup", json={"link": first["link"]}).status_code == 404
    assert db_session.query(models.LanCommanderPcLink).count() == 0


def test_a_player_keeps_a_few_pcs_and_the_oldest_gives_way(client, db_session, server):
    _enable(client)
    links = [_first_setup(client, db_session)[1]["link"] for _ in range(lc_router._LINKS_PER_PLAYER + 1)]
    assert db_session.query(models.LanCommanderPcLink).count() == lc_router._LINKS_PER_PLAYER
    assert client.post("/lancommander/setup", json={"link": links[0]}).status_code == 404
    assert client.post("/lancommander/setup", json={"link": links[-1]}).status_code == 200


def test_each_pc_is_its_players_own(client, db_session, server):
    _enable(client)
    _, one = _first_setup(client, db_session, "Player1")
    _, two = _first_setup(client, db_session, "Player2")
    assert client.post("/lancommander/setup", json={"link": one["link"]}).json()["username"] == "Player1"
    assert client.post("/lancommander/setup", json={"link": two["link"]}).json()["username"] == "Player2"


def test_a_file_started_again_is_not_a_guess(client, db_session, server):
    _enable(client)
    player = _player(db_session)
    _as(player)
    code = client.post("/lancommander/pairing").json()["code"]
    replaced = code
    code = client.post("/lancommander/pairing").json()["code"]   # a second download: the first file's code is replaced
    _script()
    first = client.post("/lancommander/setup", json={"code": code}).json()
    # the same file, and the older one, as often as the player likes: told apart from a made-up code
    for _ in range(lc_router._PAIRING_MAX_FAILURES + 2):
        again = client.post("/lancommander/setup", json={"code": code})
        assert again.status_code == 404 and again.json()["detail"]["code"] == "pairing_code_spent"
        assert client.post("/lancommander/setup", json={"code": replaced}).json()["detail"]["code"] == "pairing_code_spent"
    # so the PC that kept its link still gets in
    assert client.post("/lancommander/setup", json={"link": first["link"]}).status_code == 200
    # a code nobody was given still counts
    assert client.post("/lancommander/setup", json={"code": "ZZZZ-ZZZZ"}).json()["detail"]["code"] == "pairing_code_unknown"


def test_a_code_too_old_is_not_a_guess_either(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    code = client.post("/lancommander/pairing").json()["code"]
    key = code.replace("-", "")
    lc_router._pairing_codes[key] = (lc_router._pairing_codes[key][0], 0)   # its ten minutes are over
    _script()
    for _ in range(lc_router._PAIRING_MAX_FAILURES + 1):
        assert client.post("/lancommander/setup", json={"code": code}).json()["detail"]["code"] == "pairing_code_spent"


# ------------------------------------------------------------------ the agreement on the player's page
def test_a_pc_without_a_code_waits_for_the_players_agreement(client, db_session, server):
    _enable(client)
    _tournament(db_session, _player(db_session))
    _script()
    asked = client.post("/lancommander/approval")
    assert asked.status_code == 200, asked.text
    asked = asked.json()
    assert len(asked["request"]) >= 30 and len(asked["word"]) == lc_router.APPROVAL_WORD_LENGTH
    assert client.post("/lancommander/setup", json={"request": asked["request"]}).json() == {"pending": True}

    # the page is the signed-in player's: nobody else reads the word or agrees
    assert client.get(f"/lancommander/approval/{asked['request']}").status_code == 401
    assert client.post(f"/lancommander/approval/{asked['request']}", json={"approve": True}).status_code == 401

    _as(_player(db_session))
    # the page never shows the word: the player types the one Pilote's window shows
    assert client.get(f"/lancommander/approval/{asked['request']}").json() == {"pending": True, "word_length": lc_router.APPROVAL_WORD_LENGTH}
    assert client.post(f"/lancommander/approval/{asked['request']}", json={"approve": True, "word": asked["word"].lower()}).json() == {"state": "approved"}
    assert "Player1" in server.users   # their LANCommander account is open before the script comes back
    _script()
    setup = client.post("/lancommander/setup", json={"request": asked["request"]})
    assert setup.status_code == 200, setup.text
    setup = setup.json()
    assert setup["username"] == "Player1" and setup["games"] == [{"id": GAME_A, "name": "Alpha Arena"}]
    # from now on this PC comes back by itself, and the agreement served once
    assert client.post("/lancommander/setup", json={"link": setup["link"]}).status_code == 200
    assert client.post("/lancommander/setup", json={"request": asked["request"]}).status_code == 404


def test_a_refusal_ends_the_request(client, db_session, server):
    _enable(client)
    _script()
    asked = client.post("/lancommander/approval").json()
    _as(_player(db_session))
    assert client.post(f"/lancommander/approval/{asked['request']}", json={"approve": False}).json() == {"state": "refused"}
    # answered once: the page cannot turn a refusal into an agreement
    assert client.post(f"/lancommander/approval/{asked['request']}", json={"approve": True}).status_code == 404
    _script()
    refused = client.post("/lancommander/setup", json={"request": asked["request"]})
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "pairing_refused"
    assert db_session.query(models.LanCommanderPcLink).count() == 0


def test_a_request_does_not_outlive_its_time_and_an_unknown_one_is_nothing(client, db_session, server):
    _enable(client)
    _script()
    asked = client.post("/lancommander/approval").json()
    lc_router._approvals[asked["request"]]["expiry"] = 0
    assert client.post("/lancommander/setup", json={"request": asked["request"]}).status_code == 404
    _as(_player(db_session))
    assert client.get(f"/lancommander/approval/{asked['request']}").status_code == 404
    assert client.get("/lancommander/approval/never-asked").status_code == 404
    assert client.post("/lancommander/approval/never-asked", json={"approve": True}).status_code == 404


def test_one_address_cannot_pile_requests_up(client, db_session, server):
    _enable(client)
    _script()
    for _ in range(lc_router._APPROVAL_MAX_PER_ADDRESS):
        assert client.post("/lancommander/approval").status_code == 200
    assert client.post("/lancommander/approval").status_code == 429


def test_without_the_link_there_is_nothing_to_ask(client, db_session, server):
    _script()
    assert client.post("/lancommander/approval").status_code == 404


def test_a_click_alone_cannot_agree_to_someone_elses_pc(client, db_session, server):
    """Someone starts Pilote on their own PC and sends the approval link to a player: without the word on that
    PC's screen, the player cannot agree, and a few guesses end the request."""
    _enable(client)
    _script()
    asked = client.post("/lancommander/approval").json()
    _as(_player(db_session))
    url = f"/lancommander/approval/{asked['request']}"
    assert client.post(url, json={"approve": True}).status_code == 400
    wrong = "".join("A" if c != "A" else "B" for c in asked["word"])
    for left in range(lc_router.APPROVAL_WORD_TRIES - 2, 0, -1):
        answer = client.post(url, json={"approve": True, "word": wrong})
        assert answer.status_code == 400 and answer.json()["detail"]["left"] == left
    assert client.post(url, json={"approve": True, "word": wrong}).status_code == 404
    # ended: even the right word comes too late, and the PC hears it was refused
    assert client.post(url, json={"approve": True, "word": asked["word"]}).status_code == 404
    assert "Player1" not in server.users
