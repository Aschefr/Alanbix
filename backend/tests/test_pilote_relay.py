"""The relay of Alanbix Pilote (static/pilote/relay.py), run as the Linux script runs it: what it tells Alanbix when
a copy taken from another PC of the LAN ends."""
import hashlib
import http.client
import http.server
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import pytest

GAME = "0b5e7a10-3c2d-4e8f-9a1b-2c3d4e5f6a7b"
SIZE = 3 << 20
GOOD = bytes(range(256)) * (SIZE // 256)
RELAY_SOURCE = os.path.join(os.path.dirname(__file__), "..", "static", "pilote", "relay.py")


def _relay(calls, answers):
    """relay.py with the globals alanbix-pilote.py gives it; Alanbix's answers are made up here."""
    import ipaddress, re, shutil, socket  # noqa: E401
    names = {"ipaddress": ipaddress, "re": re, "shutil": shutil, "socket": socket, "os": os, "threading": threading,
             "time": time, "urllib": urllib, "ALANBIX_URL": "http://alanbix.test",
             "OPENER": urllib.request.build_opener(urllib.request.ProxyHandler({}))}

    def http_json(url, body=None, token=None, timeout=60):
        path = url.rsplit("/", 1)[1]
        calls.append((path, body))
        return answers.get(path, {})

    names["http_json"] = http_json
    with open(RELAY_SOURCE, encoding="utf-8") as f:
        exec(compile(f.read(), "relay.py", "exec"), names)
    return names


def _peer(send):
    """Another PC's relay: announces the whole archive, sends what `send` gives, then closes."""
    class Peer(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(SIZE))
            self.end_headers()
            self.wfile.write(send)
            self.close_connection = True

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Peer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


SENT = {
    "half": (GOOD[: SIZE // 2], "unreachable"),        # its window closed (or the PC left) halfway
    "altered": (GOOD[:-10] + b"x" * 10, "mismatch"),   # the whole archive, but not the right one
    "right": (GOOD, ""),
}


@pytest.mark.parametrize("case", list(SENT))
def test_a_copy_cut_halfway_is_not_reported_as_a_bad_copy(tmp_path, case):
    send, reason = SENT[case]
    peer = _peer(send)
    calls = []
    answers = {"source": {"transfer": "t1", "peer": {"name": "Player2", "url": "http://127.0.0.1:%d" % peer.server_address[1],
                                                     "ticket": "ticket"},
                          "sha256": hashlib.sha256(GOOD).hexdigest(), "size": SIZE, "installed": 0}}
    names = _relay(calls, answers)
    relay = names["RELAY"]
    relay.setup("http://127.0.0.1:9", "token", str(tmp_path / "copies"))
    port = relay.start_launcher()
    try:
        got = b""
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/api/Games/%s/Download" % (port, GAME), timeout=10) as answer:
                while True:
                    block = answer.read(1 << 16)
                    if not block:
                        break
                    got += block
        except (OSError, http.client.HTTPException):
            pass
        for _ in range(100):
            done = [body for path, body in calls if path == "done"]
            if done:
                break
            time.sleep(0.05)
        assert done == [{"transfer": "t1", "ok": reason == "", "reason": reason, "token": "token"}]
        # The launcher never gets the whole of a wrong or cut archive
        assert (got == GOOD) == (reason == "")
    finally:
        relay.stop_launcher()
        peer.shutdown()
        peer.server_close()


def test_an_open_window_hears_that_sharing_was_turned_off_and_on_again(tmp_path):
    calls = []
    answers = {"state": {"ok": True, "sharing": False}}
    relay = _relay(calls, answers)["RELAY"]
    relay.setup("http://127.0.0.1:9", "token", str(tmp_path / "copies"))
    assert relay.allowed
    relay.send_state(wait=True)        # the window's word to Alanbix every two minutes
    assert relay.allowed is False      # it stops serving and hides its box
    answers["state"] = {"ok": True, "sharing": True}
    relay.send_state(wait=True)
    assert relay.allowed is True
    answers["state"] = {}              # an Alanbix that says nothing about it changes nothing
    relay.send_state(wait=True)
    assert relay.allowed is True


def test_during_its_players_match_a_pc_stops_sending_and_shares_again_after(tmp_path):
    import socket
    calls = []
    answers = {"state": {"ok": True, "sharing": True, "paused": True}, "ticket": {"ok": True}}
    relay = _relay(calls, answers)["RELAY"]
    copies = tmp_path / "copies"
    copies.mkdir()
    (copies / (GAME + ".zip")).write_bytes(GOOD)
    relay.setup("http://127.0.0.1:9", "token", str(copies))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        relay.SHARE_PORT = probe.getsockname()[1]
    assert relay.start_sharing("http://127.0.0.1:%d" % relay.SHARE_PORT, "127.0.0.1")
    relay.send_state(wait=True)        # Alanbix says the player's match began
    assert relay.paused is True

    def fetch():
        request = urllib.request.Request("http://127.0.0.1:%d/archives/%s" % (relay.SHARE_PORT, GAME),
                                         headers={"X-Alanbix-Ticket": "ticket"})
        got = b""
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                while True:
                    block = answer.read(1 << 16)
                    if not block:
                        break
                    got += block
        except (OSError, http.client.HTTPException):
            pass
        return got

    try:
        # A send asked during the match stops at once: the other PC sees a copy cut short and goes elsewhere
        assert len(fetch()) < SIZE and relay.sent == 0
        answers["state"] = {"ok": True, "sharing": True}   # the match is over (an older Alanbix says nothing: no pause)
        relay.send_state(wait=True)
        assert relay.paused is False
        assert fetch() == GOOD and relay.sent == 1
    finally:
        relay.stop_sharing()


def test_a_pc_on_wifi_does_not_share_its_copies(tmp_path):
    relay = _relay([], {})["RELAY"]
    for card in ("eth0", "wlan0"):
        (tmp_path / card).mkdir()
    (tmp_path / "wlan0" / "wireless").mkdir()   # what Linux shows for a Wi-Fi card
    addresses = {"eth0": "10.0.0.11", "wlan0": "10.0.0.12"}
    assert relay.wireless("10.0.0.12", str(tmp_path), addresses.get) is True
    assert relay.wireless("10.0.0.11", str(tmp_path), addresses.get) is False   # on a cable: it shares
    assert relay.wireless("10.0.0.11", str(tmp_path / "none"), addresses.get) is False   # no /sys: it shares


@pytest.mark.parametrize("same", [True, False])
def test_a_zip_the_player_already_has_is_served_once_in_place_of_the_server(tmp_path, same):
    names = _relay([], {})
    relay = names["RELAY"]
    archive = tmp_path / "game.zip"
    archive.write_bytes(GOOD)
    relay.setup("http://127.0.0.1:9", "token", str(tmp_path / "copies"))   # no server there
    port = relay.start_launcher()
    try:
        # not the hash of the file any more: changed since Alanbix Pilote checked it
        relay.use_file(GAME, str(archive), hashlib.sha256(GOOD).hexdigest() if same else "0" * 64, 0)
        got = b""
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/api/Games/%s/Download" % (port, GAME), timeout=10) as answer:
                got = answer.read()
        except (OSError, http.client.HTTPException):
            pass
        assert (got == GOOD) == same
        assert GAME not in relay.files   # once: a launcher that tries again gets the game from the LAN
    finally:
        relay.stop_launcher()
