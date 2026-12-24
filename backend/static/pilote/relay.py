# ====================================================================== the relay (game sharing between PCs)
# Alanbix puts this part inside the script it hands out (relay.py in its repository); its Windows twin is relay.cs.
#
# Launcher side, on 127.0.0.1, only while Alanbix Pilote installs games (the launcher's server address points
# here meanwhile): everything goes to the LAN's LANCommander server, but a game's download. For that one, Alanbix
# says where to take the archive from: another PC of the LAN that keeps a copy, else the server. The archive goes
# to the launcher as it comes, hashed on the way; from a PC, its last mega-byte waits until the hash is Alanbix's
# one, so a damaged or altered copy makes the install fail and the launcher tries again (Alanbix then names
# another source). With sharing ticked, a copy stays in the games disk's sharing folder for the others; copies
# are the first thing to go when that disk runs short.
#
# LAN side, while sharing is ticked and the window is open: serves the copies, each only to whoever shows a
# ticket Alanbix handed out for it.
import hashlib
import http.server

GAME_PATH = re.compile(r'^/api/Games/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})/Download$')
ARCHIVE_PATH = re.compile(r'^/archives/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$')
HOP_HEADERS = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailers', 'transfer-encoding',
               'upgrade', 'host', 'content-length'}


class Relay:
    SHARE_PORT = 47200
    HOLD = 1 << 20
    MARGIN = 1 << 30   # room left on the disk beside a game and its copy
    COPY_SHARE = 10    # and a new copy is kept only with a tenth of the disk still free (MARGIN at least)

    def __init__(self):
        self.server = self.token = self.cache = None
        self.launcher_server = self.peers_server = None
        self.port = 0
        self.keep = False          # sharing ticked: keep a copy of each game for the LAN
        self.share_url = None      # where this PC serves its copies, None when it does not
        self.current = ''          # where the game being installed comes from: a player's name, or '' (the server)
        self.from_file = False     # it comes from a zip the player already had on this PC
        self.files = {}            # game: (path, sha256, installed size) of the player's own zips, already checked
        self.sent = 0              # copies sent to other PCs since the window opened
        self.sending = 0
        self.error = ''
        self.allowed = True        # the organisers let the PCs share games (Alanbix's last word on it)
        self.paused = False        # the player is in a match: nothing is sent meanwhile (Alanbix's last word on it)
        self.gate = threading.Lock()
        self.state_gate = threading.Lock()

    # ------------------------------------------------------------------ settings
    def setup(self, server_url, report_token, cache_dir):
        self.server, self.token, self.cache = (server_url or '').rstrip('/'), report_token, cache_dir

    def call(self, path, body):
        return http_json(ALANBIX_URL.rstrip('/') + '/lancommander/share' + path, dict(body, token=self.token), timeout=15) or {}

    def use_file(self, game, path, sha256, installed):
        """A zip of the player's, already checked against the server's hash: the launcher's next download of that
        game comes from it. Once only: a launcher that tries again gets the game from the LAN, as without it."""
        self.files[game.lower()] = (path, sha256.lower(), installed)

    # ------------------------------------------------------------------ the copies on this PC
    def games(self):
        if not self.cache or not os.path.isdir(self.cache):
            return []
        return [name[:-4] for name in os.listdir(self.cache)
                if name.endswith('.zip') and os.path.exists(os.path.join(self.cache, name[:-4] + '.sha256'))]

    def copies_size(self):
        return sum(os.path.getsize(os.path.join(self.cache, g + '.zip')) for g in self.games())

    def copy_list(self):
        found = []
        for game in self.games():
            try:
                with open(os.path.join(self.cache, game + '.sha256'), encoding='ascii') as f:
                    found.append({'game': game, 'sha256': f.read().strip(), 'size': os.path.getsize(os.path.join(self.cache, game + '.zip'))})
            except OSError:
                pass
        return found

    def free(self):
        try:
            return shutil.disk_usage(self.cache if os.path.isdir(self.cache) else os.path.dirname(self.cache)).free
        except (OSError, TypeError):
            return None

    def copy_margin(self):
        """The room a new copy leaves free on the disk, beside the game: a tenth of the disk, MARGIN at least."""
        try:
            total = shutil.disk_usage(self.cache if os.path.isdir(self.cache) else os.path.dirname(self.cache)).total
        except (OSError, TypeError):
            total = 0
        return max(self.MARGIN, total // self.COPY_SHARE)

    def send_state(self, dropped=None, reason=None, wait=False):
        """Tells Alanbix what this PC shares (all its copies when it serves them), what it dropped, and its disk.
        In the background, unless the window is closing."""
        def send():
            if not self.token:
                return
            body = {'url': self.share_url, 'copies': self.copy_list() if self.share_url else []}
            if dropped:
                body['dropped'] = [{'game': g, 'reason': reason} for g in dropped]
            try:
                usage = shutil.disk_usage(self.cache if os.path.isdir(self.cache) else os.path.dirname(self.cache))
                body['disk'] = {'total': usage.total, 'free': usage.free}
            except (OSError, TypeError):
                pass
            try:
                with self.state_gate:
                    answer = self.call('/state', body)
                # The organisers may turn sharing off (or on again) while the window is open: Alanbix says so here
                if isinstance(answer.get('sharing'), bool):
                    self.allowed = answer['sharing']
                # and when the player's match begins or ends: no PC is sent here meanwhile, and a send under way stops
                self.paused = answer.get('paused') is True
            except (OSError, ValueError) as error:
                self.error = str(error)
        if wait:
            send()
        else:
            threading.Thread(target=send, daemon=True).start()

    def remove(self, game):
        for ext in ('.zip', '.sha256'):
            try:
                os.remove(os.path.join(self.cache, game + ext))
            except OSError:
                pass

    def make_room(self, wanted, spare):
        """Drops copies (the oldest first, never the one named) until the disk has this much free."""
        gone = []
        copies = sorted((g for g in self.games() if g != spare), key=lambda g: os.path.getmtime(os.path.join(self.cache, g + '.zip')))
        for game in copies:
            if (self.free() or 0) >= wanted:
                break
            self.remove(game)
            gone.append(game)
        return gone

    def drop_all(self, reason):
        """"Free up space" and the cleaning: every copy goes."""
        games = self.games()
        for game in games:
            self.remove(game)
        if self.cache and os.path.isdir(self.cache):
            for name in os.listdir(self.cache):
                if name.endswith('.part'):
                    try:
                        os.remove(os.path.join(self.cache, name))
                    except OSError:
                        pass
            try:
                os.rmdir(self.cache)
            except OSError:
                pass
        if games:
            self.send_state(games, reason)
        return len(games)

    @staticmethod
    def lan_address(host):
        """The address of the card that leads to the LAN's server (else the one that leads out)."""
        for target in (host, '192.0.2.1'):
            try:
                probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                probe.connect((target, 9))
                ip = probe.getsockname()[0]
                probe.close()
                if not ipaddress.ip_address(ip).is_loopback:
                    return ip
            except (OSError, ValueError):
                pass
        return None

    @staticmethod
    def wireless(ip, root='/sys/class/net', address=None):
        """Whether this address is a Wi-Fi card's. A PC on Wi-Fi does not share its copies: the server, on a cable,
        sends a game far faster than it could (5 to 10 MB/s measured on 2.4 GHz)."""
        def card_address(name):
            import fcntl
            import struct
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                return socket.inet_ntoa(fcntl.ioctl(probe.fileno(), 0x8915, struct.pack('256s', name[:15].encode()))[20:24])
            finally:
                probe.close()
        try:
            cards = os.listdir(root)
        except OSError:
            return False
        for name in cards:
            if os.path.isdir(os.path.join(root, name, 'wireless')):
                try:
                    if (address or card_address)(name) == ip:
                        return True
                except (OSError, ImportError):
                    pass
        return False

    # ------------------------------------------------------------------ launcher side
    def start_launcher(self):
        with self.gate:
            if self.launcher_server:
                return self.port
            for port in range(47100, 47120):
                try:
                    server = http.server.ThreadingHTTPServer(('127.0.0.1', port), ToLauncher)
                except OSError:
                    continue
                server.daemon_threads = True
                self.launcher_server, self.port = server, port
                threading.Thread(target=server.serve_forever, daemon=True).start()
                return port
            raise RuntimeError('no free port for the relay')

    def stop_launcher(self):
        with self.gate:
            if self.launcher_server:
                self.launcher_server.shutdown()
                self.launcher_server.server_close()
                self.launcher_server, self.port, self.current = None, 0, ''

    # ------------------------------------------------------------------ LAN side
    def start_sharing(self, lan_url, bind='0.0.0.0'):
        """bind: every card (tests: 127.0.0.1, nothing reaches it from the LAN)."""
        with self.gate:
            if not self.peers_server:
                try:
                    server = http.server.ThreadingHTTPServer((bind, self.SHARE_PORT), ToPeers)
                except OSError as error:
                    self.error = str(error)
                    return False
                server.daemon_threads = True
                self.peers_server = server
                threading.Thread(target=server.serve_forever, daemon=True).start()
            self.share_url, self.keep = lan_url, True
        self.send_state()
        return True

    def stop_sharing(self, wait=False):
        with self.gate:
            was = self.share_url is not None
            self.keep, self.share_url = False, None
            if self.peers_server:
                self.peers_server.shutdown()
                self.peers_server.server_close()
                self.peers_server = None
        if was:
            self.send_state(wait=wait)


RELAY = Relay()


class ToLauncher(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def upstream(self, url, headers, data=None, timeout=600):
        request = urllib.request.Request(url, data=data, method=self.command, headers=headers)
        try:
            return OPENER.open(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            return error

    def forward(self):
        """Anything but a game's archive: straight to the server, as it comes."""
        length = int(self.headers.get('Content-Length') or 0)
        data = self.rfile.read(length) if length else None
        if data is None and self.command in ('POST', 'PUT'):
            data = b''
        answer = self.upstream(RELAY.server + self.path, {k: v for k, v in self.headers.items() if k.lower() not in HOP_HEADERS}, data)
        size = answer.headers.get('Content-Length')
        body = None if size is not None else answer.read()
        self.send_response(getattr(answer, 'status', None) or answer.code)
        for k, v in answer.headers.items():
            if k.lower() not in HOP_HEADERS:
                self.send_header(k, v)
        self.send_header('Content-Length', str(len(body) if body is not None else size))
        self.end_headers()
        if self.command == 'HEAD':
            return
        if body is not None:
            self.wfile.write(body)
        else:
            shutil.copyfileobj(answer, self.wfile, 1 << 20)

    def game_download(self, game):
        own = RELAY.files.pop(game, None)
        if own:
            path, expected, installed = own
            try:
                size, file = os.path.getsize(path), open(path, 'rb')
            except OSError as error:   # gone since: the server
                RELAY.error = str(error)
            else:
                RELAY.from_file, RELAY.current = True, ''
                return self.receive(file, game, None, None, expected, size, installed)
        answer, transfer, peer, src = None, None, None, {}
        for _ in range(3):
            try:
                src = RELAY.call('/source', {'game': game})
            except (OSError, ValueError) as error:   # Alanbix not there: the server, as without it
                RELAY.error, src = str(error), {}
            transfer = src.get('transfer')
            source = src.get('peer')
            if not source:
                break
            try:
                request = urllib.request.Request('%s/archives/%s' % (source['url'], game), headers={'X-Alanbix-Ticket': source['ticket']})
                answer = OPENER.open(request, timeout=5)
                peer = source['name']
                break
            except (OSError, ValueError):
                # That PC left the LAN or closed its window: Alanbix names another source
                try:
                    RELAY.call('/done', {'transfer': transfer, 'ok': False, 'reason': 'unreachable'})
                except (OSError, ValueError):
                    pass
                transfer = None
        size, expected, installed = src.get('size') or 0, src.get('sha256'), src.get('installed') or 0
        if answer is None:
            answer = self.upstream(RELAY.server + self.path, {k: v for k, v in self.headers.items() if k.lower() not in HOP_HEADERS}, timeout=30)
            if (getattr(answer, 'status', None) or answer.code) != 200:
                body = answer.read()   # a refusal or an error of the server goes to the launcher as it is
                self.send_response(answer.code)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                if transfer:
                    try:
                        RELAY.call('/done', {'transfer': transfer, 'ok': False, 'reason': 'server'})
                    except (OSError, ValueError):
                        pass
                return
            size = size or int(answer.headers.get('Content-Length') or 0)
        RELAY.current = peer or ''
        self.receive(answer, game, transfer, peer, expected, size, installed)

    def receive(self, answer, game, transfer, peer, expected, size, installed):
        # Room first: the game needs its installed size on this disk, and its copy on top when sharing
        os.makedirs(RELAY.cache, exist_ok=True)
        dropped = []
        if installed and (RELAY.free() or 0) < installed + RELAY.MARGIN:
            dropped += RELAY.make_room(installed + RELAY.MARGIN, game)
        keep = RELAY.keep and RELAY.share_url is not None and size > 0
        if keep:
            wanted = installed + size + RELAY.copy_margin()
            if (RELAY.free() or 0) < wanted:
                dropped += RELAY.make_room(wanted, game)
            keep = (RELAY.free() or 0) >= wanted
        if dropped:
            RELAY.send_state(dropped, 'space')

        part = os.path.join(RELAY.cache, '%s.%d.part' % (game, time.time_ns()))   # its own file: the launcher may retry meanwhile
        digest, got, ok, reason = hashlib.sha256(), 0, False, ''
        hold = RELAY.HOLD if (peer or RELAY.from_file) and expected else 0   # from a PC or a file: the end waits for the hash
        out = open(part, 'wb') if keep else None
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'application/octet-stream')
            if size:
                self.send_header('Content-Length', str(size))
            else:   # a size nobody gave: the end of the connection marks the end of the archive
                self.send_header('Connection', 'close')
                self.close_connection = True
            self.end_headers()
            held, gone, cut = b'', False, False
            while True:
                try:
                    block = answer.read(1 << 20)
                except OSError:
                    cut = True
                    break
                if not block:
                    break
                got += len(block)
                digest.update(block)
                if out:
                    out.write(block)
                held += block
                if len(held) > hold:
                    try:
                        self.wfile.write(held[:len(held) - hold])
                    except OSError:
                        gone = True   # the launcher let go: its own zip check found a damaged entry
                        break
                    held = held[len(held) - hold:]
            # Shorter than announced: the sender's window closed or its PC left the LAN (the end of a connection
            # reads as no more data), not a bad copy
            whole = not gone and not cut and (not size or got == size)
            if whole:
                ok = expected is None or digest.hexdigest() == expected
            if ok:
                self.wfile.write(held)   # the last mega-byte, once the archive is the right one
                self.wfile.flush()
            reason = 'cancelled' if gone else '' if ok else 'mismatch' if whole else 'unreachable'
        except OSError as error:
            RELAY.error, reason, ok = str(error), 'unreachable', False
        finally:
            if out:
                out.close()
            answer.close()
        if not ok:
            self.close_connection = True   # the launcher sees a cut archive and tries again
        RELAY.current, RELAY.from_file = '', False
        if transfer:
            try:
                RELAY.call('/done', {'transfer': transfer, 'ok': ok, 'reason': reason})
            except (OSError, ValueError) as error:
                RELAY.error = str(error)
        if ok and keep:
            RELAY.remove(game)
            os.replace(part, os.path.join(RELAY.cache, game + '.zip'))
            with open(os.path.join(RELAY.cache, game + '.sha256'), 'w', encoding='ascii') as f:
                f.write(digest.hexdigest())
            RELAY.send_state()
        try:
            os.remove(part)
        except OSError:
            pass

    def handle_any(self):
        found = GAME_PATH.match(self.path.split('?')[0])
        if found and self.command == 'GET':
            return self.game_download(found.group(1).lower())
        return self.forward()

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_PATCH = handle_any


class ToPeers(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        address, _, query = self.path.partition('?')
        found = ARCHIVE_PATH.match(address)
        path = os.path.join(RELAY.cache, found.group(1) + '.zip') if found and RELAY.cache else None
        # From another PC's relay, in a header; from a launcher the organiser's frontal sent here, in the address
        # (a launcher does not take a header along a redirect)
        by_frontal = urllib.parse.parse_qs(query).get('ticket', [''])[0]
        ticket = self.headers.get('X-Alanbix-Ticket') or by_frontal
        if not path or not ticket or not RELAY.share_url or not os.path.exists(path):
            self.send_response(404)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        try:
            RELAY.call('/ticket', {'ticket': ticket, 'game': found.group(1)})
        except (OSError, ValueError):
            self.send_response(403)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        RELAY.sending += 1
        try:
            with open(path, 'rb') as f:
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Length', str(os.fstat(f.fileno()).st_size))
                self.end_headers()
                # The player's match began: the send stops, the other PC takes the game from elsewhere (a copy cut
                # short is not a bad one, see the launcher side)
                while not RELAY.paused:
                    chunk = f.read(1 << 20)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                done = f.tell() == os.fstat(f.fileno()).st_size
            if done:
                RELAY.sent += 1
        except OSError:
            done = False
        finally:
            RELAY.sending -= 1
        if by_frontal and not self.headers.get('X-Alanbix-Ticket'):
            try:   # nobody else tells Alanbix this send is over: its slot frees now
                RELAY.call('/sent', {'ticket': ticket, 'ok': done})
            except (OSError, ValueError):
                pass
