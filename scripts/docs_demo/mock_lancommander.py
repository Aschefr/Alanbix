"""Tiny stand-in for a LANCommander server, used only to illustrate the docs: no game, no launcher.
It answers what Alanbix asks (accounts, games, game servers) so that the demo can show the optional
LANCommander link. Everything in it is made up. Runs inside the demo container (see run.py)."""
import json
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

GAMES = {
    "6f1c2a10-0000-4000-8000-000000000001": "Iron Arena",
    "6f1c2a10-0000-4000-8000-000000000002": "Neon Drift",
    "6f1c2a10-0000-4000-8000-000000000003": "Goal Rush",
    "6f1c2a10-0000-4000-8000-000000000004": "Kart Frenzy",
}
IRON, DRIFT = list(GAMES)[:2]
SERVERS = [
    {"id": "5e2b0000-0000-4000-8000-000000000001", "name": "Arena 1", "host": "games.lan", "port": 27015, "gameId": IRON},
    {"id": "5e2b0000-0000-4000-8000-000000000002", "name": "Arena 2", "host": "games.lan", "port": 27016, "gameId": IRON},
    {"id": "5e2b0000-0000-4000-8000-000000000003", "name": "Drift 1", "host": "games.lan", "port": 7777, "gameId": DRIFT},
]
states = {server["id"]: 1 for server in SERVERS}   # 1 stopped, 4 running
aliases = {}
JOIN = [{"type": 1, "name": "Play", "arguments": ""}, {"type": 3, "name": "Join", "arguments": "+connect {ServerHost}:{ServerPort}"}]


def user_id(name: str) -> str:
    """The same id for the same name, so that the demo can sign install reports for a player."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{name}.lancommander.demo"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status=200, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _session(self, name):
        expiration = (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._send(200, {"accessToken": f"demo|{name}", "refreshToken": f"refresh|{name}", "expiration": expiration})

    def _name(self):
        token = self.headers.get("Authorization", "").removeprefix("Bearer ")
        return token.split("|", 1)[1] if token.startswith("demo|") else None

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/Launcher/Download":
            return self._send(200, {"demo": True})
        name = self._name()
        if not name:
            return self._send(401)
        if path == "/api/Profile":
            return self._send(200, {"id": user_id(name), "userName": name, "alias": aliases.get(name)})
        if path == "/api/Games":
            return self._send(200, [{"id": key, "title": title} for key, title in GAMES.items()])
        if path.startswith("/api/Games/"):
            return self._send(200, {"id": path.rsplit("/", 1)[1], "actions": JOIN})
        if path == "/api/Server":
            return self._send(200, SERVERS)
        if path == "/api/Server/Status":
            return self._send(200, states)
        self._send(404)

    def do_POST(self):
        path = urlparse(self.path).path
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if path in ("/api/Auth/Register", "/api/Auth/Login"):
            return self._session(body.get("UserName") or "player")   # any account is welcome in a demo
        name = self._name()
        if not name:
            return self._send(401)
        if path == "/api/Profile/ChangeAlias":
            aliases[name] = body.get("Alias")
            return self._send(200)
        if path.startswith("/api/Library/AddToLibrary/"):
            return self._send(200, True)
        parts = path.split("/")
        if len(parts) == 5 and parts[:3] == ["", "api", "Server"] and parts[3] in states:
            if parts[4] == "Start":
                states[parts[3]] = 4
                return self._send(200)
            if parts[4] == "Stop":
                states[parts[3]] = 1
                return self._send(200)
            if parts[4] == "Command":
                return self._send(200, {"sent": True, "response": None, "error": None})
        self._send(404)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 1337), Handler).serve_forever()
