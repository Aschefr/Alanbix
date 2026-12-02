"""
Reading a match's result on its game server
===========================================
Logs taken from real servers with bots: Xonotic 0.8.6 run by LANCommander 2.2.1, OpenArena 0.8.8 and
Urban Terror 4.3.4 (free-for-all and team deathmatch).
"""
from pathlib import Path

from app import match_score_reader as reader

LOGS = Path(__file__).parent / "fixtures" / "score_logs"


def _lines(name):
    return (LOGS / name).read_text(encoding="utf-8").splitlines()


def _rows(table):
    return [(r["name"], r["score"]) for r in table["players"]]


def test_xonotic_last_complete_table_wins():
    table = reader.read_xonotic(_lines("xonotic_two_matches.log"))
    # The cut table in the middle (map restarted before ":end") is ignored, the last complete one is read
    assert [(r["name"], r["score"], r["kills"], r["deaths"], r["team"]) for r in table["players"]] == [
        ("[BOT]Lion", -1, 0, 2, ""), ("[BOT]Gator", 0, 0, 4, ""), ("^1[BOT]^7Eureka", 5, 5, 0, "")]
    assert table["teams"] == {}


def test_xonotic_no_table_before_the_end():
    lines = _lines("xonotic_two_matches.log")
    assert reader.read_xonotic(lines[:5]) is None
    # A table still being printed is not read
    cut = lines.index(":end")
    assert reader.read_xonotic(lines[:cut]) is None


def test_xonotic_team_deathmatch():
    # Real run (bots, tdm_stormkeep): team 5 red, 14 blue; one team score line per team number
    table = reader.read_xonotic(_lines("xonotic_tdm.log"))
    assert [(r["name"], r["score"], r["team"]) for r in table["players"]] == [
        ("[BOT]Shadow", 0, "blue"), ("[BOT]Dominator", 0, "red"), ("[BOT]Thunderstorm", 4, "blue"), ("[BOT]Resurrection", 0, "red")]
    assert table["teams"] == {"red": 0, "blue": 4}   # the log ends with "BLUE team wins the match"
    sides = [{"names": ["[BOT]Dominator", "[BOT]Resurrection"]}, {"names": ["[BOT]Shadow", "[BOT]Thunderstorm"]}]
    assert reader.propose(sides, table, True, False)["score"] == [0, 1]


def test_xonotic_spectators_are_left_out():
    labels = ":labels:player:score!!,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,kills,deaths<,,suicides<"
    row = lambda score, team, pid, name: f":player:see-labels:{score}{',0' * 33},{score},1,0,0:60:{team}:{pid}:{name}"
    lines = [":scores:tdm_stormkeep:66", labels, row(4, 5, 1, "Zorg"), row(0, "spectator", 3, "Nova"), ":end"]
    assert [r["name"] for r in reader.read_xonotic(lines)["players"]] == ["Zorg"]


def test_colour_codes_and_case_are_ignored():
    assert reader.clean_name("^1[BOT]^7Eureka") == reader.clean_name("[bot]eureka")
    assert reader.clean_name("^x1F4Zorg ") == "zorg"


def _table(teams=None, **scores):
    """scores: name=points, or name=(points, team)."""
    players = []
    for name, value in scores.items():
        points, team = value if isinstance(value, tuple) else (value, "")
        players.append({"name": name, "score": points, "team": team})
    return {"players": players, "teams": teams or {}}


def test_duel_score():
    got = reader.propose([{"names": ["Zorg"]}, {"names": ["Kiwi"]}], _table(Kiwi=7, Zorg=12), False, False)
    assert got["score"] == [12, 7] and got["reason"] == ""


def test_without_teams_in_the_game_a_side_adds_up_its_players():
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


# ------------------------------------------------------------------ teams of the game against the match's sides
TWO_V_TWO = [{"names": ["Zorg", "Pixel"]}, {"names": ["Kiwi", "Nova"]}]


def test_the_team_score_of_the_game_is_used():
    table = _table({"red": 3, "blue": 9}, Zorg=(5, "red"), Pixel=(0, "red"), Kiwi=(1, "blue"), Nova=(1, "blue"))
    got = reader.propose(TWO_V_TWO, table, False, False)
    # captures, not frags: the team scores of the game, not the sum of the players
    assert got["score"] == [3, 9] and [s["team"] for s in got["sides"]] == ["red", "blue"]


def test_without_team_scores_the_players_add_up():
    table = _table(None, Zorg=(5, "red"), Pixel=(1, "red"), Kiwi=(2, "blue"), Nova=(2, "blue"))
    assert reader.propose(TWO_V_TWO, table, False, False)["score"] == [6, 4]


def test_a_side_split_over_two_teams_gives_no_score():
    table = _table({"red": 6, "blue": 4}, Zorg=(5, "red"), Pixel=(1, "blue"), Kiwi=(2, "blue"), Nova=(2, "red"))
    got = reader.propose(TWO_V_TWO, table, False, False)
    assert got["score"] is None and got["reason"] == "wrong_teams"
    # each player's team is given, to say who was where
    assert [(p["name"], p["team"]) for p in got["sides"][0]["players"]] == [("Zorg", "red"), ("Pixel", "blue")]


def test_two_sides_in_the_same_team_give_no_score():
    table = _table({"red": 6}, Zorg=(5, "red"), Pixel=(1, "red"), Kiwi=(2, "red"), Nova=(2, "red"))
    assert reader.propose(TWO_V_TWO, table, False, False)["reason"] == "wrong_teams"


def test_a_player_without_a_team_in_a_team_game_gives_no_score():
    table = _table(None, Zorg=(5, "red"), Pixel=(1, ""), Kiwi=(2, "blue"), Nova=(2, "blue"))
    assert reader.propose(TWO_V_TWO, table, False, False)["reason"] == "wrong_teams"


# ------------------------------------------------------------------ Quake III engine (OpenArena 0.8.8, real run)
def test_quake3_final_table():
    table = reader.read_quake3(_lines("openarena_dm.log"))
    assert _rows(table) == [("Merman", 2), ("Angelyss", 1), ("Arachna", 0)]
    assert {r["team"] for r in table["players"]} == {""} and table["teams"] == {}


def test_quake3_games_log_time_prefix():
    lines = [r"  0:00 InitGame: \g_gametype\4", r"  0:01 ClientUserinfoChanged: 0 n\Zorg\t\1\model\sarge",
             r"  0:01 ClientUserinfoChanged: 3 n\Kiwi\t\2\model\grunt", "  5:02 Exit: Capturelimit hit.",
             "  5:02 red:8  blue:5", "  5:02 score: 12  ping: 31  client: 0 ^1Zorg", "  5:02 score: -1  ping: 12  client: 3 Kiwi",
             "  5:10 ShutdownGame:"]
    table = reader.read_quake3(lines)
    assert [(r["name"], r["score"], r["team"]) for r in table["players"]] == [("^1Zorg", 12, "red"), ("Kiwi", -1, "blue")]
    assert table["teams"] == {"red": 8, "blue": 5}


def test_quake3_no_table_without_exit():
    lines = _lines("openarena_dm.log")
    assert reader.read_quake3(lines[:lines.index("Exit: Timelimit hit.")]) is None


def test_quake3_last_match_wins():
    lines = _lines("openarena_dm.log") + [r"InitGame: \mapname\oa_dm2", "Exit: Fraglimit hit.",
                                          "score: 20  ping: 0  client: 2 Arachna", "score: 3  ping: 0  client: 1 Merman"]
    assert reader.read_quake3(lines)["players"][0]["name"] == "Arachna"


def test_urban_terror_prints_the_quake3_table():
    # Urban Terror 4.3.4, real run with bots: the same lines as Quake III
    table = reader.read_quake3(_lines("urbanterror_ffa.log"))
    assert _rows(table) == [("Cobra", 2), ("Raven", 1), ("Boa", 0)]


def test_openarena_team_deathmatch():
    table = reader.read_quake3(_lines("openarena_tdm.log"))
    assert table["teams"] == {"red": 2, "blue": 3}
    teams = {r["name"]: r["team"] for r in table["players"]}
    assert teams == {"Grunt": "blue", "Angelyss": "red", "Sarge": "red", "S_Marine": "blue", "Andriy": "blue", "Assassin": "red"}
    sides = [{"names": ["Angelyss", "Sarge", "Assassin"]}, {"names": ["Grunt", "S_Marine", "Andriy"]}]
    assert reader.propose(sides, table, False, False)["score"] == [2, 3]


def test_urban_terror_team_deathmatch():
    # Urban Terror bots join as spectators (t\3) and are then put in their team: the last change counts
    table = reader.read_quake3(_lines("urbanterror_tdm.log"))
    assert table["teams"] == {"red": 2, "blue": 1}
    assert {r["name"]: r["team"] for r in table["players"]} == {"Cobra": "red", "Raven": "blue", "Boa": "red", "Tiger": "blue"}
    assert reader.propose([{"names": ["Boa", "Cobra"]}, {"names": ["Raven", "Tiger"]}], table, True, False)["score"] == [1, 0]
    # The same match read with a wrong line-up: Raven in the first side
    got = reader.propose([{"names": ["Boa", "Raven"]}, {"names": ["Cobra", "Tiger"]}], table, False, False)
    assert got["reason"] == "wrong_teams"


# ------------------------------------------------------------------ Half-Life engines (Counter-Strike: Source, real run)
def test_counter_strike_source_competitive():
    # 2 bots per team, 3 rounds: CT won them all; the match ends at "Intermission_Round_Limit"
    table = reader.read_source(_lines("css_competitive.log"))
    assert table["teams"] == {"ct": 3, "terrorist": 0}
    assert {r["name"]: (r["score"], r["team"]) for r in table["players"]} == {
        "Scott": (4, "ct"), "Wayne": (2, "ct"), "Colin": (1, "terrorist"), "Harold": (0, "terrorist")}
    sides = [{"names": ["Harold", "Colin"]}, {"names": ["Scott", "Wayne"]}]
    got = reader.propose(sides, table, False, False)
    assert got["score"] == [0, 3] and [s["team"] for s in got["sides"]] == ["terrorist", "ct"]
    # a wrong line-up is caught with these team names too
    assert reader.propose([{"names": ["Harold", "Scott"]}, {"names": ["Colin", "Wayne"]}], table, False, False)["reason"] == "wrong_teams"


def test_source_match_not_finished_gives_nothing():
    lines = _lines("css_competitive.log")
    end = next(i for i, l in enumerate(lines) if "Intermission_Round_Limit" in l)
    assert reader.read_source(lines[:end]) is None


def test_source_deathmatch_kills_suicides_and_log_close():
    # A deathmatch without teams: kills less suicides, the match ends when the log closes for the next map
    stamp = "L 12/02/2026 - 20:00:00: "
    lines = [stamp + 'Started map "dm_lockdown" (CRC "1")',
             stamp + '"Zorg<2><STEAM_0:1:1><>" killed "Kiwi<3><STEAM_0:1:2><>" with "357"',
             stamp + '"Zorg<2><STEAM_0:1:1><>" killed "Kiwi<3><STEAM_0:1:2><>" with "crossbow_bolt"',
             stamp + '"Kiwi<3><STEAM_0:1:2><>" killed "Zorg<2><STEAM_0:1:1><>" with "smg1"',
             stamp + '"Zorg<2><STEAM_0:1:1><>" committed suicide with "world"',
             stamp + "Log file closed."]
    table = reader.read_source(lines)
    assert {r["name"]: (r["score"], r["team"]) for r in table["players"]} == {"Zorg": (1, ""), "Kiwi": (1, "")}
    assert reader.propose([{"names": ["Zorg"]}, {"names": ["Kiwi"]}], table, False, False, draws_allowed=False)["reason"] == "even"


def test_source_restart_starts_over():
    stamp = "L 12/02/2026 - 20:00:00: "
    lines = [stamp + 'Started map "de_dust2" (CRC "1")',
             stamp + '"Zorg<2><BOT><CT>" killed "Kiwi<3><BOT><TERRORIST>" with "usp"',
             stamp + 'World triggered "Restart_Round_(1_second)"',
             stamp + '"Kiwi<3><BOT><TERRORIST>" killed "Zorg<2><BOT><CT>" with "glock"',
             stamp + 'Team "CT" scored "0" with "1" players', stamp + 'Team "TERRORIST" scored "1" with "1" players',
             stamp + 'World triggered "Intermission_Round_Limit"']
    table = reader.read_source(lines)
    assert table["teams"] == {"ct": 0, "terrorist": 1}
    assert {r["name"]: r["score"] for r in table["players"]} == {"Zorg": 0, "Kiwi": 1}
