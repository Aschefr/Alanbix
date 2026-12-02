"""
Reading a match's result on its game server (optional, part of the LANCommander match servers).

LANCommander keeps the last lines a server it started printed (GET /api/Server/{id}/Log). Some games print
their final table there when a match ends. For a game set to one of the readers below, Alanbix reads that
table and PROPOSES the score: a player of the match or an organiser still accepts it. A warm-up round, a
map restarted by hand or a player playing under another name would otherwise put a wrong result in the
bracket.

A table is matched to the match by the players' names: the name in the game must be the Alanbix name
(the launcher signs players in under it).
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
}

# Colour codes in player names: ^1 (Quake 3 and its heirs), ^x1F4 (DarkPlaces)
_COLOURS = re.compile(r"\^(x[0-9a-fA-F]{3}|[0-9])")


def clean_name(name: str) -> str:
    """A player name as it is compared: no colour codes, no surrounding spaces, any case."""
    return _COLOURS.sub("", str(name or "")).strip().casefold()


def read_xonotic(lines: List[str]) -> Optional[List[dict]]:
    """The last complete final table of a Xonotic (DarkPlaces) event log, or None.

    :scores:<mode>_<map>:<seconds>
    :labels:player:score!!,,,…,kills,deaths<,,suicides<,…
    :player:see-labels:<values>:<seconds played>:<team>:<player id>:<name>
    :end
    Rows: [{name, score, kills, deaths, team}] in the server's order."""
    table, block, labels = None, None, []
    for line in lines:
        line = str(line).rstrip("\r\n")
        if line.startswith(":scores:"):
            block, labels = [], []
        elif block is None:
            continue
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
                          "deaths": value("deaths"), "team": team})
        elif line == ":end":
            if block and all(row["score"] is not None for row in block):
                table = block
            block = None
    return table


# "  1:23 " in front of a line of games.log; the console copy has none
_Q3_TIME = re.compile(r"^\s*\d+:\d\d\s+")
_Q3_SCORE = re.compile(r"^score:\s*(-?\d+)\s+ping:\s*\d+\s+client:\s*\d+\s+(.*)$")


def read_quake3(lines: List[str]) -> Optional[List[dict]]:
    """The last final table of a Quake III engine log, or None.

    Exit: Timelimit hit.
    red:8  blue:5               (team modes)
    score: 2  ping: 0  client: 1 Merman
    Rows: [{name, score}] in the server's order."""
    table, block = None, None
    for raw in lines:
        line = _Q3_TIME.sub("", str(raw).rstrip("\r\n"))
        if line.startswith("Exit:"):
            block = []
            continue
        if block is None:
            continue
        found = _Q3_SCORE.match(line)
        if found:
            block.append({"name": found.group(2).strip(), "score": int(found.group(1))})
        elif line.startswith("red:") and not block:
            continue
        else:
            if block:
                table = block
            block = None
    if block:
        table = block
    return table


def read_table(reader: str, lines: List[str]) -> Optional[List[dict]]:
    if reader == "xonotic":
        return read_xonotic(lines)
    if reader == "quake3":
        return read_quake3(lines)
    return None


def propose(slots: List[dict], table: List[dict], boolean_mode: bool, lower_is_better: bool,
            draws_allowed: bool = True) -> dict:
    """The score the table gives this match.

    slots: the match's sides in bracket order, [{"names": [Alanbix names of the side's players]}].
    Returns {score: [..] or None, sides: [{points, players: [{name, score}], missing: [names]}], reason}.
    score is None when the table does not settle the match: a player of the match is not in it, or a
    win/loss match ended even."""
    rows = {}
    for row in table:
        rows.setdefault(clean_name(row["name"]), row)
    sides, missing_any = [], False
    for slot in slots:
        found, missing = [], []
        for name in slot["names"]:
            row = rows.get(clean_name(name))
            if row is None:
                missing.append(name)
            else:
                found.append({"name": name, "score": row["score"]})
        missing_any = missing_any or bool(missing) or not slot["names"]
        sides.append({"points": sum(p["score"] for p in found), "players": found, "missing": missing})
    if missing_any:
        return {"score": None, "sides": sides, "reason": "missing_players"}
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
