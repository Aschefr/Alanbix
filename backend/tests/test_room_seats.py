"""Seating on the room map: never two players on one seat, the admin's swap and replace, and the matches a
seated player is called to (the map's player card)."""

from test_lancommander import _player
from test_lancommander_servers import _running_cup, _score


def _seat(db, name, seat):
    player = _player(db, name)
    player.seat_id = seat
    db.commit()
    return player


def _seats(db, *names):
    db.expire_all()
    return [_player(db, n).seat_id for n in names]


def test_a_player_cannot_take_a_seat_someone_holds(client, db_session):
    _seat(db_session, "Player1", "T1_S1")
    res = client.post("/room/assign-seat", json={"seat_id": "T1_S1"})   # the client signs in as admin
    assert res.status_code == 409
    assert _seats(db_session, "Player1", "admin") == ["T1_S1", None]
    assert client.post("/room/assign-seat", json={"seat_id": "T1_S2"}).status_code == 200


def test_the_admin_is_refused_a_taken_seat_unless_told_what_to_do(client, db_session):
    _seat(db_session, "Player1", "T1_S1")
    mover = _player(db_session, "Player2")
    res = client.post("/room/admin-assign-seat", json={"seat_id": "T1_S1", "user_id": mover.id})
    assert res.status_code == 409 and "Player1" in res.json()["detail"]
    assert _seats(db_session, "Player1", "Player2") == ["T1_S1", None]


def test_replace_sends_the_occupant_back_to_the_unseated(client, db_session):
    _seat(db_session, "Player1", "T1_S1")
    mover = _player(db_session, "Player2")
    res = client.post("/room/admin-assign-seat", json={"seat_id": "T1_S1", "user_id": mover.id, "on_occupied": "replace"})
    assert res.status_code == 200, res.text
    assert _seats(db_session, "Player1", "Player2") == [None, "T1_S1"]


def test_swap_exchanges_two_seated_players(client, db_session):
    _seat(db_session, "Player1", "T1_S1")
    mover = _seat(db_session, "Player2", "T2_S3")
    res = client.post("/room/admin-assign-seat", json={"seat_id": "T1_S1", "user_id": mover.id, "on_occupied": "swap"})
    assert res.status_code == 200, res.text
    assert _seats(db_session, "Player1", "Player2") == ["T2_S3", "T1_S1"]


def test_moving_to_a_free_seat_or_onto_ones_own_seat_needs_nothing(client, db_session):
    mover = _seat(db_session, "Player2", "T2_S3")
    assert client.post("/room/admin-assign-seat", json={"seat_id": "T1_S4", "user_id": mover.id}).status_code == 200
    assert client.post("/room/admin-assign-seat", json={"seat_id": "T1_S4", "user_id": mover.id}).status_code == 200
    assert _seats(db_session, "Player2") == ["T1_S4"]


def test_the_match_a_player_is_called_to(client, db_session):
    cup = _running_cup(db_session)
    p1, p3, p5 = (_player(db_session, n) for n in ("Player1", "Player3", "Player5"))
    [match] = client.get(f"/room/player/{p1.id}/matches").json()["matches"]
    assert (match["tournament_id"], match["tournament"], match["game"], match["s"], match["r"], match["m"], match["label"]) == \
        (cup.id, "Cup", "Alpha Arena", 1, 1, 1, "Player1 vs Player2")
    assert client.get(f"/room/player/{p3.id}/matches").json()["matches"][0]["m"] == 2
    assert client.get(f"/room/player/{p5.id}/matches").json()["matches"] == []   # not in the tournament
    _score(db_session, cup, 1, [2, 0])                                            # played, the final waits for match 2
    assert client.get(f"/room/player/{p1.id}/matches").json()["matches"] == []


def test_the_map_knows_who_is_online(client, db_session):
    rows = {u["username"]: u for u in client.get("/room/users").json()}
    assert rows["Player1"]["is_online"] is False


def test_a_hidden_tournament_is_not_shown(client, db_session):
    cup = _running_cup(db_session)
    cup.is_hidden = True
    db_session.commit()
    assert client.get(f"/room/player/{_player(db_session, 'Player1').id}/matches").json()["matches"] == []


def test_the_player_card_cannot_put_a_player_on_a_taken_seat(client, db_session):
    # The administration's player card edits the seat as text: it is refused like on the map
    _seat(db_session, "Player1", "T1_S1")
    mover = _player(db_session, "Player2")
    res = client.put(f"/admin/users/{mover.id}", json={"seat_id": "T1_S1"})
    assert res.status_code == 409 and res.json()["detail"]["code"] == "seat_taken"
    assert res.json()["detail"]["occupant"] == "Player1"
    assert _seats(db_session, "Player1", "Player2") == ["T1_S1", None]
    # Its own seat, or another field saved with it, needs nothing
    assert client.put(f"/admin/users/{mover.id}", json={"seat_id": "T1_S2"}).status_code == 200
    assert client.put(f"/admin/users/{mover.id}", json={"seat_id": "T1_S2", "team_name": "Les Zorg"}).status_code == 200
    assert _seats(db_session, "Player1", "Player2") == ["T1_S1", "T1_S2"]
