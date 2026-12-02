"""
Reading a match's result on its game server (optional, part of the LANCommander match servers).

LANCommander keeps the last lines a server it started printed (GET /api/Server/{id}/Log). Some games print
their final table there when a match ends. For a game set to one of the readers below, Alanbix reads that
table and PROPOSES the score: a player of the match or an organiser still accepts it. A warm-up round, a
map restarted by hand or a player playing under another name would otherwise put a wrong result in the
bracket.

A table is matched to the match by the players' names: the name in the game must be the Alanbix name
(the game's Name Change script in LANCommander writes it there). In a team game, the players of each side
must also have played in one team of the game, and the sides in different teams.

A table: {"players": [{name, score, team, ...}], "teams": {team: score}} where team is the game's team in
lower case ("red", "blue", "ct", "terrorist", "allies"…), "" (no team) or "spectator"; "teams" is empty when
the game gives no team score.
"""
import re
from typing import List, Optional

# Each reader: what it is called, and the console commands the server needs for the table to be printed
# (sent with the game's own commands when the server is given to a match; they work mid-match).
READERS = {
    "xonotic": {
        "label": "Xonotic",
        "commands": ["sv_eventlog 1", "sv_eventlog_console 1", "sv_logscores_console 1"],
    },
    # Quake III Arena's engine prints its log to the console of a dedicated server: OpenArena, Urban Terror,
    # Quake 3 and other games built on it
    "quake3": {
        "label": "Quake III (OpenArena, Urban Terror…)",
        "commands": [],
    },
    # The log of Half-Life's engines (GoldSrc and Source): Counter-Strike 1.6 and Source, Day of Defeat,
    # Half-Life 2 Deathmatch, Team Fortress… "log on" starts it, sv_logecho (Source) / mp_logecho (GoldSrc)
    # copies it to the console LANCommander reads; the other engine says the command is unknown, harmlessly.
    "source": {
        "label": "Half-Life / Source (Counter-Strike, Day of Defeat, HL2 Deathmatch…)",
        "commands": ["log on", "sv_logecho 1", "mp_logecho 1"],
    },
}

# Colour codes in player names: ^1 (Quake 3 and its heirs), ^x1F4 (DarkPlaces)
_COLOURS = re.compile(r"\^(x[0-9a-fA-F]{3}|[0-9])")


TEAM_COLOURS = ("red", "blue", "yellow", "pink")


def clean_name(name: str) -> str:
    """A player name as it is compared: no colour codes, no surrounding spaces, any case."""
    return _COLOURS.sub("", str(name or "")).strip().casefold()


# A player's team in Xonotic's event log: the server's team numbers (qcsrc/common/teams.qh); -1 = no team
_XON_TEAMS = {"5": "red", "14": "blue", "13": "yellow", "10": "pink"}


def read_xonotic(lines: List[str]) -> Optional[dict]:
    """The last complete final table of a Xonotic (DarkPlaces) event log, or None.

    :scores:<mode>_<map>:<seconds>
    :labels:player:score!!,,,…,kills,deaths<,,suicides<,…
    :player:see-labels:<values>:<seconds played>:<team>:<player id>:<name>
    :labels:teamscores:score!!,…                  (team games)
    :teamscores:see-labels:<values>:<team number> (one line per number 1 to 15; 5 red, 14 blue, 13 yellow, 10 pink)
    :end"""
    table, block, labels, team_labels, teams = None, None, [], [], {}
    for line in lines:
        line = str(line).rstrip("\r\n")
        if line.startswith(":scores:"):
            block, labels, team_labels, teams = [], [], [], {}
        elif block is None:
            continue
        elif line.startswith(":labels:teamscores:"):
            team_labels = [label.rstrip("!<") for label in line[len(":labels:teamscores:"):].split(",")]
        elif line.startswith(":teamscores:see-labels:"):
            values, _, index = line[len(":teamscores:see-labels:"):].rpartition(":")
            values = values.split(",")
            # One line per team number (1 to 15); only the four real teams carry values
            if index in _XON_TEAMS and "score" in team_labels and team_labels.index("score") < len(values):
                try:
                    teams[_XON_TEAMS[index]] = int(float(values[team_labels.index("score")]))
                except ValueError:
                    pass
        elif line.startswith(":labels:player:"):
            labels = [label.rstrip("!<") for label in line[len(":labels:player:"):].split(",")]
        elif line.startswith(":player:see-labels:"):
            parts = line.split(":", 7)
            if len(parts) < 8:
                continue
            values, team, name = parts[3].split(","), parts[5], parts[7]
            if team == "spectator":
                continue

            def value(label):
                if label not in labels or labels.index(label) >= len(values):
                    return None
                try:
                    return int(float(values[labels.index(label)]))
                except ValueError:
                    return None
            block.append({"name": name, "score": value("score"), "kills": value("kills"),
                          "deaths": value("deaths"), "team": _XON_TEAMS.get(team, "")})
        elif line == ":end":
            if block and all(row["score"] is not None for row in block):
                table = {"players": block, "teams": teams}
            block = None
    return table


# "  1:23 " in front of a line of games.log; the console copy has none
_Q3_TIME = re.compile(r"^\s*\d+:\d\d\s+")
_Q3_SCORE = re.compile(r"^score:\s*(-?\d+)\s+ping:\s*\d+\s+client:\s*(\d+)\s+(.*)$")
_Q3_TEAMS = re.compile(r"^red:\s*(-?\d+)\s+blue:\s*(-?\d+)")
_Q3_USERINFO = re.compile(r"^ClientUserinfoChanged:\s*(\d+)\s+(.*)$")
# t\<n> in a player's userinfo: 0 free, 1 red, 2 blue, 3 spectator (Quake 3, OpenArena, Urban Terror)
_Q3_TEAM_OF = {"0": "", "1": "red", "2": "blue", "3": "spectator"}


def read_quake3(lines: List[str]) -> Optional[dict]:
    """The last final table of a Quake III engine log, or None.

    ClientUserinfoChanged: 1 n\\Merman\\t\\2\\...   (a player's team, at each change)
    Exit: Timelimit hit.
    red:8  blue:5                               (team modes)
    score: 2  ping: 0  client: 1 Merman"""
    table, block, teams, team_of = None, None, {}, {}
    for raw in lines:
        line = _Q3_TIME.sub("", str(raw).rstrip("\r\n"))
        info = _Q3_USERINFO.match(line)
        if info:
            fields = info.group(2).split("\\")
            pairs = dict(zip(fields[0::2], fields[1::2]))
            team_of[info.group(1)] = _Q3_TEAM_OF.get(pairs.get("t", "0"), "")
            continue
        if line.startswith("Exit:"):
            block, teams = [], {}
            continue
        if block is None:
            continue
        found = _Q3_SCORE.match(line)
        team_line = _Q3_TEAMS.match(line)
        if found:
            block.append({"name": found.group(3).strip(), "score": int(found.group(1)),
                          "team": team_of.get(found.group(2), "")})
        elif team_line and not block:
            teams = {"red": int(team_line.group(1)), "blue": int(team_line.group(2))}
        else:
            if block:
                table = {"players": block, "teams": teams}
            block = None
    if block:
        table = {"players": block, "teams": teams}
    return table


# "L 12/02/2026 - 18:48:22: " in front of every line of a Half-Life engine log
_HL_LINE = re.compile(r"^L \d\d/\d\d/\d{4} - \d\d:\d\d:\d\d: (.*)$")
_HL_WHO = r'"(.+?)<(-?\d+)><([^>]*)><([^>]*)>"'
_HL_KILL = re.compile(rf"^{_HL_WHO} killed {_HL_WHO} with ")
_HL_SUICIDE = re.compile(rf"^{_HL_WHO} committed suicide with ")
_HL_JOINED = re.compile(rf'^{_HL_WHO} joined team "([^"]*)"')
_HL_ANYONE = re.compile(rf"^{_HL_WHO}")
_HL_TEAM_SCORE = re.compile(r'^Team "([^"]+)" scored "(-?\d+)" with')
_HL_NO_TEAM = {"", "unassigned", "spectator", "spectators"}


def _hl_team(name: str) -> str:
    team = str(name or "").strip().lower()
    return "spectator" if team in ("spectator", "spectators") else ("" if team in _HL_NO_TEAM else team)


def read_source(lines: List[str]) -> Optional[dict]:
    """The last finished match of a Half-Life engine log (GoldSrc and Source), or None.

    These games print no final table: a player's score is their kills, less suicides and kills of a team
    mate; a team's score is the last 'Team "CT" scored "3" with "2" players'. A match ends at
    'World triggered "Intermission_…"' (Source), else when the log closes for the next map after play.
    A new map or a restarted game starts over."""
    table, players, teams, played = None, {}, {}, False

    def player(name, team):
        row = players.setdefault(name, {"name": name, "score": 0, "kills": 0, "deaths": 0, "team": ""})
        if team is not None:
            row["team"] = _hl_team(team)
        return row

    def finish():
        nonlocal table
        rows = [dict(r) for r in players.values() if r["team"] != "spectator"]
        if played and rows:
            table = {"players": rows, "teams": dict(teams)}

    for raw in lines:
        found = _HL_LINE.match(str(raw).rstrip("\r\n"))
        line = found.group(1) if found else ""
        if not line:
            continue
        if line.startswith(("Started map", "Loading map")) or 'triggered "Restart_Round' in line or 'triggered "Game_Commencing"' in line:
            if line.startswith(("Started map", "Loading map")):
                players = {}
            else:
                for row in players.values():
                    row.update(score=0, kills=0, deaths=0)
            teams, played = {}, False
            continue
        if line.startswith('World triggered "Intermission_') or line.startswith('World triggered "Game_Over'):
            finish()
            played = False
            continue
        if line.startswith("Log file closed"):
            finish()
            players, teams, played = {}, {}, False
            continue
        kill = _HL_KILL.match(line)
        if kill:
            killer = player(kill.group(1), kill.group(4))
            victim = player(kill.group(5), kill.group(8))
            same_team = killer["team"] and killer["team"] == victim["team"]
            if kill.group(1) != kill.group(5):
                killer["kills"] += 1
                killer["score"] += -1 if same_team else 1
            victim["deaths"] += 1
            played = True
            continue
        suicide = _HL_SUICIDE.match(line)
        if suicide:
            row = player(suicide.group(1), suicide.group(4))
            row["score"] -= 1
            row["deaths"] += 1
            played = True
            continue
        joined = _HL_JOINED.match(line)
        if joined:
            player(joined.group(1), joined.group(5))
            continue
        team_score = _HL_TEAM_SCORE.match(line)
        if team_score:
            team = _hl_team(team_score.group(1))
            if team and team != "spectator":
                teams[team] = int(team_score.group(2))
                played = True
            continue
        who = _HL_ANYONE.match(line)
        if who and who.group(4) and who.group(1) in players:
            player(who.group(1), who.group(4))
    return table


def read_table(reader: str, lines: List[str]) -> Optional[dict]:
    if reader == "xonotic":
        return read_xonotic(lines)
    if reader == "quake3":
        return read_quake3(lines)
    if reader == "source":
        return read_source(lines)
    return None


def propose(slots: List[dict], table: dict, boolean_mode: bool, lower_is_better: bool,
            draws_allowed: bool = True) -> dict:
    """The score the table gives this match.

    slots: the match's sides in bracket order, [{"names": [Alanbix names of the side's players]}].
    Returns {score: [..] or None, sides: [{points, team, players: [{name, score, team}], missing: [names]}],
    reason}. score is None when the table does not settle the match: a player of the match is not in it
    (missing_players), the game's teams are not the match's sides (wrong_teams), nobody scored (empty), or a
    match that needs a winner ended even (even).
    In a team game, a side's points are its team's score when the game gives one, else its players' sum."""
    rows = {}
    for row in table.get("players") or []:
        rows.setdefault(clean_name(row["name"]), row)
    team_scores = table.get("teams") or {}
    sides, missing_any = [], False
    for slot in slots:
        found, missing = [], []
        for name in slot["names"]:
            row = rows.get(clean_name(name))
            if row is None:
                missing.append(name)
            else:
                found.append({"name": name, "score": row["score"], "team": row.get("team") or ""})
        missing_any = missing_any or bool(missing) or not slot["names"]
        sides.append({"points": sum(p["score"] for p in found), "team": "", "players": found, "missing": missing})
    if missing_any:
        return {"score": None, "sides": sides, "reason": "missing_players"}

    # A team game: every side must be one team of the game, and no two sides the same team
    if any(p["team"] and p["team"] != "spectator" for side in sides for p in side["players"]):
        seen, wrong = set(), False
        for side in sides:
            teams = {p["team"] for p in side["players"]}
            if len(teams) != 1 or next(iter(teams)) in ("", "spectator") or next(iter(teams)) in seen:
                wrong = True
                continue
            side["team"] = next(iter(teams))
            seen.add(side["team"])
            if side["team"] in team_scores:
                side["points"] = team_scores[side["team"]]
        if wrong:
            for side in sides:
                side["team"] = ""
            return {"score": None, "sides": sides, "reason": "wrong_teams"}

    points = [side["points"] for side in sides]
    if all(p <= 0 for p in points):
        # Nobody scored: in Alanbix 0-0 reads as "not played yet"
        return {"score": None, "sides": sides, "reason": "empty"}
    if len(points) == 2 and points[0] == points[1] and (boolean_mode or not draws_allowed):
        return {"score": None, "sides": sides, "reason": "even"}
    if boolean_mode:
        best = max(points)
        return {"score": [1 if p == best else 0 for p in points], "sides": sides, "reason": ""}
    if lower_is_better:
        # The tournament counts places (1 = first): the game's points give the order
        order = sorted(range(len(points)), key=lambda i: -points[i])
        places = [0] * len(points)
        for place, i in enumerate(order, start=1):
            places[i] = place
        return {"score": places, "sides": sides, "reason": ""}
    # A score is never negative in Alanbix (a suicide takes a point off in some games)
    return {"score": [max(0, p) for p in points], "sides": sides, "reason": ""}
