"""Builds the data of the offline demo mode from a docs demo server, so it keeps the real API shapes.

    python scripts/docs_demo/run.py fr
    python scripts/docs_demo/export_offline_demo.py http://127.0.0.1:41590 fr

Run it once per fresh server: it posts its extra messages each time.

Writes frontend/src/lib/demoSnapshot.<lang>.json: what the player PixelHunter sees. All the data is invented
(scripts/docs_demo/seed.py). It adds a few chat messages first, on that throwaway server only.
Pictures are dropped (offline there is no server to serve them): the app shows monograms instead.
"""
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seed import Api  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
VIEWER = "PixelHunter"

# Team talk and more public chat, so Messages has something to read
EXTRA = {
    "team": [
        ("BlazeRunner", "On se cale sur quelle compo pour Rocket Duo ?", "Which line-up for Rocket Duo?"),
        ("RocketQueen", "Moi en attaque, Pixel en défense comme d'hab", "Me up front, Pixel in defence as usual"),
        ("PixelHunter", "Ok pour moi. Je finis ma demi Iron Arena avant", "Fine by me. I finish my Iron Arena semi first"),
        ("DragonByte", "Pensez à boire de l'eau, il fait chaud table 2", "Remember to drink water, it is hot at table 2"),
        ("Zephyr", "Quelqu'un a un câble USB-C en rab ?", "Anyone got a spare USB-C cable?"),
        ("BlazeRunner", "Dans mon sac, sous la table 2", "In my bag, under table 2"),
    ],
    "inter": [
        ("ShadowNinja", "GG pour le match d'hier soir, revanche après le repas ?", "GG for last night, rematch after dinner?"),
        ("PixelHunter", "Avec plaisir, on prend la table du fond", "Sure, we take the back table"),
        ("CyberWolf", "Ça marche, on ramène les manettes", "Deal, we bring the pads"),
    ],
    "public": [
        ("Orbit", "Le tournoi Kart Frenzy commence dans 10 minutes", "Kart Frenzy starts in 10 minutes"),
        ("Basalt", "Quelqu'un a vu mon casque noir ? Table 4", "Has anyone seen my black headset? Table 4"),
        ("TurboGamer", "Trouvé à la buvette, je le pose à l'accueil", "Found it at the bar, leaving it at the desk"),
        ("Basalt", "Merci, tu gères !", "Thanks, legend!"),
        ("NightHawk", "Finale Iron Arena sur l'écran géant à 21 h", "Iron Arena final on the big screen at 9 pm"),
    ],
}

ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


def strip_pictures(value):
    if isinstance(value, dict):
        return {k: (None if k in ("avatar_url", "image_url", "image_path", "logo_url", "cover_url") else strip_pictures(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [strip_pictures(v) for v in value]
    if isinstance(value, str) and value.startswith(("/uploads/", "/api/uploads/", "/static/uploads/")):
        return None
    return value


def spread(messages, end, minutes):
    """The seed posts every message within seconds: space them out so the chats read like an evening."""
    for i, msg in enumerate(messages):
        msg["created_at"] = (end - timedelta(minutes=minutes * (len(messages) - 1 - i))).isoformat()
    return messages[-1]["created_at"] if messages else None


def space_out_chats(snap):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    spread(snap.get("/public-chat/messages") or [], now - timedelta(minutes=2), 6)
    for conv in snap.get("/players/messages/conversations") or []:
        thread = snap.get(f"/players/messages/{conv['peer_id']}") or {}
        conv["last_at"] = spread(thread.get("messages") or [], now - timedelta(minutes=8), 2) or conv["last_at"]
    for ch in snap.get("/players/group/channels") or []:
        thread = snap.get("/players/group/channel/" + urllib.parse.quote(ch["channel_key"], safe="")) or {}
        team = ch["channel_type"] == "team"
        end = now - timedelta(minutes=1 if team else 20)
        ch["last_at"] = spread(thread.get("messages") or [], end, 4 if team else 5) or ch["last_at"]


def main(base, lang):
    fr = lang == "fr"
    api = Api(base)
    pick = (lambda row: row[1] if fr else row[2])

    me = api.call("GET", "/me", as_user=VIEWER)
    team = me["team_name"]
    for row in EXTRA["team"]:
        api.call("POST", "/players/group/send", {"channel_type": "team", "team_names": [team], "content": pick(row)}, as_user=row[0])
    for row in EXTRA["inter"]:
        api.call("POST", "/players/group/send", {"channel_type": "inter", "team_names": sorted([team, "Shadow Foxes"]), "content": pick(row)}, as_user=row[0])
    for row in EXTRA["public"]:
        api.call("POST", "/public-chat/messages", {"content": pick(row)}, as_user=row[0])

    def get(path):
        try:
            return api.call("GET", path, as_user=VIEWER)
        except SystemExit as e:  # Api turns HTTP errors into SystemExit
            print(f"skip {path}: {e}")
            return None

    paths = [
        "/me", "/me/points-history", "/dashboard/stats", "/dashboard/team-leaderboard", "/dashboard/info",
        "/dashboard/info/files", "/tournaments", "/tournaments/games", "/room/layout", "/room/users", "/players",
        "/room/seating-locked", "/players/teams", "/players/messages/unread-count", "/players/group/unread-count",
        "/notifications/unread-count", "/players/messages/conversations", "/players/group/channels",
        "/public-chat/config", "/public-chat/pinned", "/public-chat/messages", "/notifications",
        "/notifications/archived-count", "/notifications/missed", "/ia/config", "/ia/conversations",
        "/lancommander/me", "/lancommander/match-servers", "/i18n/languages", "/ia/queue/status",
    ]
    snap = {}
    for p in paths:
        snap[p] = get(p)
    for t in snap["/tournaments"] or []:
        tid = t["id"]
        for suffix in ("", "/participants", "/teams", "/standings"):
            snap[f"/tournaments/{tid}{suffix}"] = get(f"/tournaments/{tid}{suffix}")
        if (t.get("config") or {}).get("phases") == "double":
            snap[f"/tournaments/{tid}/group-stage"] = get(f"/tournaments/{tid}/group-stage")
    for c in snap["/players/messages/conversations"] or []:
        peer = c.get("peer_id") or c.get("user_id")
        snap[f"/players/messages/{peer}"] = get(f"/players/messages/{peer}")
    for ch in snap["/players/group/channels"] or []:
        key = urllib.parse.quote(ch["channel_key"], safe="")  # as the app's encodeURIComponent
        snap[f"/players/group/channel/{key}"] = get(f"/players/group/channel/{key}")
    for c in snap["/ia/conversations"] or []:
        snap[f"/ia/conversations/{c['id']}/messages"] = get(f"/ia/conversations/{c['id']}/messages")
    for u in snap["/room/users"] or []:
        snap[f"/players/{u['id']}/points-history"] = get(f"/players/{u['id']}/points-history")

    space_out_chats(snap)
    snap = {k: strip_pictures(v) for k, v in snap.items() if v is not None}
    out = {"exported_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "responses": snap}
    target = ROOT / "frontend" / "src" / "lib" / f"demoSnapshot.{lang}.json"
    target.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{target} ({target.stat().st_size // 1024} KB, {len(snap)} responses)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
