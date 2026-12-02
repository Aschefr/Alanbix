"""
Reading a match's result on its game server
===========================================
Lines taken from a real Xonotic 0.8.6 server run by LANCommander 2.2.1, with bots.
"""
from pathlib import Path

from app import match_score_reader as reader

LOGS = Path(__file__).parent / "fixtures" / "score_logs"


def _lines(name):
    return (LOGS / name).read_text(encoding="utf-8").splitlines()


def test_xonotic_last_complete_table_wins():
    table = reader.read_xonotic(_lines("xonotic_two_matches.log"))
    # The cut table in the middle (map restarted before ":end") is ignored, the last complete one is read
    assert [(r["name"], r["score"], r["kills"], r["deaths"]) for r in table] == [
        ("[BOT]Lion", -1, 0, 2), ("[BOT]Gator", 0, 0, 4), ("^1[BOT]^7Eureka", 5, 5, 0)]


def test_xonotic_no_table_before_the_end():
    lines = _lines("xonotic_two_matches.log")
    assert reader.read_xonotic(lines[:5]) is None
    # A table still being printed is not read
    cut = lines.index(":end")
    assert reader.read_xonotic(lines[:cut]) is None


def test_colour_codes_and_case_are_ignored():
    assert reader.clean_name("^1[BOT]^7Eureka") == reader.clean_name("[bot]eureka")
    assert reader.clean_name("^x1F4Zorg ") == "zorg"


def _table(**scores):
    return [{"name": name, "score": score} for name, score in scores.items()]


def test_duel_score():
    got = reader.propose([{"names": ["Zorg"]}, {"names": ["Kiwi"]}], _table(Kiwi=7, Zorg=12), False, False)
    assert got["score"] == [12, 7] and got["reason"] == ""


def test_teams_add_up_their_players():
    slots = [{"names": ["Zorg", "Pixel"]}, {"names": ["Kiwi", "Nova"]}]
    got = reader.propose(slots, _table(Zorg=5, Pixel=3, Kiwi=4, Nova=1), False, False)
    assert got["score"] == [8, 5]


def test_a_player_missing_from_the_table_gives_no_score():
    got = reader.propose([{"names": ["Zorg"]}, {"names": ["Kiwi"]}], _table(Zorg=5, Somebody=3), False, False)
    assert got["score"] is None and got["reason"] == "missing_players"
    assert got["sides"][1]["missing"] == ["Kiwi"]


def test_win_loss_mode():
    slots = [{"names": ["Zorg"]}, {"names": ["Kiwi"]}]
    assert reader.propose(slots, _table(Zorg=2, Kiwi=9), True, False)["score"] == [0, 1]
    assert reader.propose(slots, _table(Zorg=4, Kiwi=4), True, False)["reason"] == "even"


def test_even_duel_only_when_draws_are_allowed():
    slots = [{"names": ["Zorg"]}, {"names": ["Kiwi"]}]
    assert reader.propose(slots, _table(Zorg=4, Kiwi=4), False, False, draws_allowed=True)["score"] == [4, 4]
    assert reader.propose(slots, _table(Zorg=4, Kiwi=4), False, False, draws_allowed=False)["reason"] == "even"


def test_nobody_scored_is_not_a_result():
    slots = [{"names": ["Zorg"]}, {"names": ["Kiwi"]}]
    assert reader.propose(slots, _table(Zorg=0, Kiwi=-1), False, False)["reason"] == "empty"


def test_free_for_all_places_when_lower_is_better():
    slots = [{"names": ["Zorg"]}, {"names": ["Kiwi"]}, {"names": ["Nova"]}]
    got = reader.propose(slots, _table(Zorg=3, Kiwi=9, Nova=5), False, True)
    assert got["score"] == [3, 1, 2]


def test_negative_points_become_zero():
    slots = [{"names": ["Zorg"]}, {"names": ["Kiwi"]}, {"names": ["Nova"]}]
    assert reader.propose(slots, _table(Zorg=-1, Kiwi=6, Nova=2), False, False)["score"] == [0, 6, 2]


def test_real_table_against_a_match():
    table = reader.read_xonotic(_lines("xonotic_two_matches.log"))
    slots = [{"names": ["[BOT]Eureka"]}, {"names": ["[BOT]Gator"]}]
    assert reader.propose(slots, table, False, False)["score"] == [5, 0]


# ------------------------------------------------------------------ Quake III engine (OpenArena 0.8.8, real run)
def test_quake3_final_table():
    table = reader.read_quake3(_lines("openarena_dm.log"))
    assert [(r["name"], r["score"]) for r in table] == [("Merman", 2), ("Angelyss", 1), ("Arachna", 0)]


def test_quake3_games_log_time_prefix_and_teams():
    lines = [r"  0:00 InitGame: \g_gametype\4", "  5:02 Exit: Capturelimit hit.", "  5:02 red:8  blue:5",
             "  5:02 score: 12  ping: 31  client: 0 ^1Zorg", "  5:02 score: -1  ping: 12  client: 3 Kiwi",
             "  5:10 ShutdownGame:"]
    assert reader.read_quake3(lines) == [{"name": "^1Zorg", "score": 12}, {"name": "Kiwi", "score": -1}]


def test_quake3_no_table_without_exit():
    lines = _lines("openarena_dm.log")
    assert reader.read_quake3(lines[:lines.index("Exit: Timelimit hit.")]) is None


def test_quake3_last_match_wins():
    lines = _lines("openarena_dm.log") + [r"InitGame: \mapname\oa_dm2", "Exit: Fraglimit hit.",
                                          "score: 20  ping: 0  client: 2 Arachna", "score: 3  ping: 0  client: 1 Merman"]
    assert reader.read_quake3(lines)[0] == {"name": "Arachna", "score": 20}


def test_urban_terror_prints_the_quake3_table():
    # Urban Terror 4.3.4, real run with bots: the same lines as Quake III
    table = reader.read_quake3(_lines("urbanterror_ffa.log"))
    assert [(r["name"], r["score"]) for r in table] == [("Cobra", 2), ("Raven", 1), ("Boa", 0)]
