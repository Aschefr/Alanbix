"""
Clearing or correcting a result in an elimination bracket
=========================================================
Up to 1.57.1, clearing a result emptied slots further on, and the server took them for byes: in a double
elimination, a player could reach the grand final without playing. A bye only depends on the draw, so the
matches won against nobody are the same whatever is cleared, corrected or replayed, in any order.
"""
import copy
import random

import pytest

from app import models
from app.routers import tournaments as engine
from tests.test_tournaments import (
    _close,
    _create_game,
    _create_tournament,
    _get_bracket,
    _get_user_ids,
    _join_players,
    _score,
    _start,
)


def _open(client, db, fmt, n, lower=False):
    game = _create_game(db, f"{fmt}-{n}", fmt)
    t_id = _create_tournament(client, "Reset", game.id, {"bracket_type": fmt, "lower_score_is_better": lower})
    _join_players(client, t_id, _get_user_ids(db, n))
    _start(client, t_id)
    return t_id


def _key(match):
    return tuple(match["id"].values())


def _real(bracket, scored):
    return [m for m in bracket if 0 not in m["p"] and engine._match_is_scored(m) == scored]


def _byes(bracket):
    return {_key(m) for m in bracket if 0 in m["p"] and engine._match_is_scored(m)}


def _finish(client, t_id, rng, allowed=None):
    """Play what is left in a random order; no match may be won against nobody outside `allowed`."""
    bracket = _get_bracket(client, t_id)
    while todo := _real(bracket, scored=False):
        _score(client, t_id, rng.choice(todo), rng.choice([[1, 3], [3, 1]]))
        bracket = _get_bracket(client, t_id)
        assert allowed is None or _byes(bracket) <= allowed
    assert client.get(f"/tournaments/{t_id}").json()["status"] == "DONE"
    return bracket


@pytest.mark.parametrize("lower", [False, True], ids=["high-wins", "low-wins"])
@pytest.mark.parametrize("fmt", ["single_elim", "double_elim"])
@pytest.mark.parametrize("n", [2, 3, 4, 5, 6, 7, 8, 9, 11])
def test_nobody_wins_against_a_player_still_to_come(client, db_session, fmt, n, lower):
    rng = random.Random(n)
    t_id = _open(client, db_session, fmt, n, lower)
    bracket = _finish(client, t_id, rng)
    byes = _byes(bracket)
    rounds = sorted({(m["id"]["s"], m["id"]["r"]) for m in _real(bracket, scored=True)})
    for section, number in rounds:
        for change in ("clear", "flip"):
            played = [m for m in _real(_get_bracket(client, t_id), scored=True)
                      if (m["id"]["s"], m["id"]["r"]) == (section, number)]
            if not played:  # the other results left only byes in this round
                continue
            match = rng.choice(played)
            _score(client, t_id, match, [None, None] if change == "clear" else match["score"][::-1])
            assert _byes(_get_bracket(client, t_id)) <= byes, f"{change} of {match['id']}: a win against nobody"
            assert _byes(_finish(client, t_id, rng, byes)) == byes
    results = _close(client, t_id)["results"]
    assert len(results) == n and len([r for r in results if r["rank"] == 1]) == 1


@pytest.mark.parametrize("fmt", ["single_elim", "double_elim"])
@pytest.mark.parametrize("n", [5, 6, 7, 8, 10, 13])
def test_several_results_cleared_while_others_are_played(client, db_session, fmt, n):
    rng = random.Random(n)
    t_id = _open(client, db_session, fmt, n)
    byes = _byes(_finish(client, t_id, rng))
    for _ in range(40):
        bracket = _get_bracket(client, t_id)
        played, todo = _real(bracket, scored=True), _real(bracket, scored=False)
        if played and (not todo or rng.random() < 0.4):
            _score(client, t_id, rng.choice(played), [None, None])
        else:
            _score(client, t_id, rng.choice(todo), rng.choice([[1, 3], [3, 1]]))
        assert _byes(_get_bracket(client, t_id)) <= byes
    assert _byes(_finish(client, t_id, rng, byes)) == byes


@pytest.mark.parametrize("n", [5, 6, 7])
def test_a_win_against_nobody_is_taken_back(client, db_session, monkeypatch, n):
    t_id = _open(client, db_session, "double_elim", n)
    byes = _byes(_finish(client, t_id, random.Random(n)))
    first = next(m for m in _real(_get_bracket(client, t_id), scored=True) if _key(m)[:2] == (1, 1))
    with monkeypatch.context() as old:
        # what the old check did after a reset: any player left alone went through
        old.setattr(engine, "_is_genuine_bye", lambda bracket, match: match["id"]["s"] == 2)
        _score(client, t_id, first, [None, None])
    tournament = db_session.get(models.Tournament, t_id)
    bracket = copy.deepcopy(tournament.bracket)
    assert not _byes(bracket) <= byes, "the old behaviour is no longer reproduced"

    assert engine._heal_false_byes(bracket, tournament.config) is True
    assert _byes(bracket) <= byes
    assert engine._heal_false_byes(bracket, tournament.config) is False, "repaired twice"
    tournament.bracket = bracket
    db_session.commit()
    _finish(client, t_id, random.Random(n), byes)


def test_an_empty_score_in_a_free_for_all_only_clears_what_the_sender_may_clear(client, db_session):
    from app.auth import get_current_user
    from app.main import app
    t_id = _open(client, db_session, "ffa", 4)
    match = _get_bracket(client, t_id)[0]
    _score(client, t_id, match, [1, 2, 3, 4])
    player = db_session.get(models.User, match["p"][0])
    organiser = app.dependency_overrides[get_current_user]
    app.dependency_overrides[get_current_user] = lambda: player
    _score(client, t_id, match, [None] * 4)
    assert _get_bracket(client, t_id)[0]["score"] == [1, 2, 3, 4], "a player cleared the others' ranks"
    app.dependency_overrides[get_current_user] = organiser
    _score(client, t_id, match, [None] * 4)
    assert _get_bracket(client, t_id)[0]["score"] == [None] * 4
