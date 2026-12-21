"""
"The lower score wins" in an elimination tournament
===================================================
Up to 1.57.1 a player with a bye in the losers bracket was dropped (the tournament never finished),
and the standings and awards still counted the higher score as the win.
"""
import copy

import pytest

from app import models
from app.routers import tournaments as engine
from app.routers.awards import _compute_awards_suggestions
from tests.test_tournaments import (
    _create_game,
    _create_tournament,
    _get_bracket,
    _get_user_ids,
    _join_players,
    _score,
    _start,
)

CONFIG = {"bracket_type": "double_elim", "lower_score_is_better": True}


def _start_with(client, db, n, **config):
    game = _create_game(db, f"low-{n}", "double_elim")
    t_id = _create_tournament(client, f"Low {n}", game.id, {**CONFIG, **config})
    _join_players(client, t_id, _get_user_ids(db, n))
    _start(client, t_id)
    return t_id


def _to_play(bracket):
    return [m for m in bracket if 0 not in m["p"] and not engine._match_is_scored(m)]


def _play(client, t_id, check=lambda bracket: None):
    while todo := _to_play(_get_bracket(client, t_id)):
        _score(client, t_id, todo[0], [1, 3])
        check(_get_bracket(client, t_id))
    return client.get(f"/tournaments/{t_id}").json()["status"]


def _winner_before_the_fix(match, lower_is_better=False):
    """The 1-0 of a losers bracket bye was read with "the lower score wins": the empty slot won."""
    if match["id"]["s"] == 2 and 0 in match["p"]:
        return match["p"].index(0)
    s = match["score"]
    return 0 if (s[0] < s[1]) == bool(lower_is_better) else 1


@pytest.mark.parametrize("n", [3, 5, 6, 7, 9, 11, 13])
def test_a_stuck_tournament_starts_again(client, db_session, monkeypatch, n):
    t_id = _start_with(client, db_session, n)
    with monkeypatch.context() as old:
        old.setattr(engine, "_winner_index", _winner_before_the_fix)
        assert _play(client, t_id) == "RUNNING", "the old rule no longer reproduces the defect"

    tournament = db_session.get(models.Tournament, t_id)
    bracket = copy.deepcopy(tournament.bracket)
    played = {str(m["id"]): m["score"] for m in bracket if engine._match_is_scored(m)}
    assert engine._heal_lost_byes(bracket, tournament.config) is True
    after = {str(m["id"]): m["score"] for m in bracket}
    assert all(after[mid] == score for mid, score in played.items()), "a result already entered was lost"
    assert engine._heal_lost_byes(bracket, tournament.config) is False, "repaired twice"
    tournament.bracket = bracket
    db_session.commit()

    assert _play(client, t_id) == "DONE"


@pytest.mark.parametrize("n", [3, 6, 8, 11])
def test_a_sound_tournament_is_left_alone(client, db_session, n):
    def check(bracket):
        assert engine._heal_lost_byes(copy.deepcopy(bracket), CONFIG) is False
    assert _play(client, _start_with(client, db_session, n), check) == "DONE"


def test_awards_count_the_lower_score_as_the_win(client, db_session):
    t_id = _start_with(client, db_session, 2, bracket_type="single_elim")
    match = _get_bracket(client, t_id)[0]
    _score(client, t_id, match, [1, 3])
    client.post(f"/tournaments/{t_id}/close")
    awards = _compute_awards_suggestions(db_session)
    assert awards["bourreau"]["user_ids"] == [match["p"][0]], "the most wins went to the loser"
