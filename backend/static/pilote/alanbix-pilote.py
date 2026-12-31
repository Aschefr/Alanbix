#!/bin/sh
''':'
# Alanbix Pilote (Linux). Start it with:   bash Alanbix-Pilote.sh
# These few lines are shell: they hand this very file to python3. Everything below them is Python,
# readable in any text editor.
command -v python3 >/dev/null 2>&1 || { echo "Alanbix Pilote: python3 is missing on this PC."; exit 1; }
exec python3 "$0" "$@"
'''
"""Alanbix Pilote (Linux) - prepares this PC for a LAN run with Alanbix and LANCommander.

Alanbix hands this file out with its own address and a one-time code already filled in.
What it does, in order (the same as its Windows twin, alanbix-pilote.ps1):
  1. trades the code with Alanbix for the player's LANCommander session and the games of their tournaments;
  2. with the player's agreement, sets the network up for the LAN (see below);
  3. installs the LANCommander launcher from the LAN's server, in the user's own folders;
  4. signs the launcher in and has it install those games.
It tells Alanbix where it is, so the player's "My games" page follows along. After the LAN it can take
back what it did: the network, the launcher, and (only if asked) the games.

The network step only works with NetworkManager, and only after the player agreed to the list shown:
the other connections are switched off (games look for matches on the wrong one otherwise), a fixed address
on the LAN card gives way to an automatic one, and an active firewall (ufw or firewalld) lets the PCs of
the LAN in. That last change is the only one that asks for administrator rights. The state before is saved.

It needs python3, and shows a window when GTK 3 for Python is there (it is on most desktops);
otherwise everything happens in the terminal.
"""
import argparse
import datetime
import ipaddress
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ALANBIX_URL = '__ALANBIX_URL__'
CODE = '__CODE__'
LANG = '__LANG__'
#__TEXTS__# the texts (fr, en, es) live in texts.json; Alanbix puts them here when it hands this file out
try:
    TEXTS
except NameError:   # the file as it sits in the repository, started by hand for a test
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'texts.json'), encoding='utf-8') as _f:
        TEXTS = json.load(_f)

parser = argparse.ArgumentParser(description='Alanbix Pilote')
parser.add_argument('--install-root', help='where the launcher goes (default: ~/.local/share/LANCommander/LANCommander.Launcher)')
parser.add_argument('--games-dir', help='games folder; given, no question is asked')
parser.add_argument('--zips-dir', help='folder of game zips the player already has; the window also lets them choose it')
parser.add_argument('--terminal', action='store_true', help='no window, even when one could be shown')
parser.add_argument('--link', help='an alanbix-pilote:// link, handed over by the desktop')
# The rest is for tests
parser.add_argument('--no-menu-entry', action='store_true', help='tests: no entry in the applications menu, no lancommander:// links declared')
parser.add_argument('--simulation', action='store_true', help='tests: the network step lists what it would change and changes nothing')
parser.add_argument('--network-server', help='tests: plan the network step as if the LAN server were at this address')
parser.add_argument('--network-answer', choices=('apply', 'skip'), help='tests: instead of asking')
parser.add_argument('--network-keep', default='', help="tests: connections to leave on, separated by '|', as if unticked")
parser.add_argument('--cleanup', default='', help="tests: once the work ends, clean up with these boxes ticked ('network|launcher|games')")
parser.add_argument('--capture', help='tests: saves a picture of the window once everything ends, then closes')
parser.add_argument('--capture-panel', help='tests: saves a picture of the network agreement panel, then answers apply')
parser.add_argument('--show-details', action='store_true', help='tests: opens the detail of the changes before the picture')
parser.add_argument('--share-on', help='tests: shares games on this address only (127.0.0.1), whatever the firewall says')
parser.add_argument('--page-file', help='tests: the address of the page where the player agrees goes to this file, no browser is opened')
ARGS = parser.parse_args()

if LANG not in TEXTS:
    LANG = (os.environ.get('LANG') or 'en')[:2].lower()
if LANG not in TEXTS:
    LANG = 'en'
T = TEXTS[LANG]

DATA_HOME = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
STATE_HOME = os.environ.get('XDG_STATE_HOME') or os.path.expanduser('~/.local/state')
# The launcher keeps its settings and session in a "Data" folder under the folder it is started from, and
# under <user data>/LANCommander/LANCommander.Launcher when that folder cannot be written to: the case of a
# lancommander:// link opened from a browser. Installed right there, both are one folder.
LAUNCHER_DIR = os.path.abspath(ARGS.install_root) if ARGS.install_root else os.path.join(DATA_HOME, 'LANCommander', 'LANCommander.Launcher')
EXE = os.path.join(LAUNCHER_DIR, 'LANCommander.Launcher')
SETTINGS = os.path.join(LAUNCHER_DIR, 'Data', 'Settings.yml')
# What lets this PC come back without a code, next to the launcher that already holds the player's session
LINK_FILE = os.path.join(os.path.dirname(LAUNCHER_DIR), 'alanbix-pilote.json')
MENU_ENTRY = os.path.join(DATA_HOME, 'applications', 'alanbix-lancommander.desktop')
# The file the launcher itself writes, the first time its window opens, to tell the desktop that
# lancommander:// links are for it
LINK_HANDLER = os.path.join(DATA_HOME, 'applications', 'lancommander-url-handler.desktop')
LINK_KIND = 'x-scheme-handler/lancommander'
STEPS = ('pair', 'network', 'launcher', 'games')
# A button of the player's "My games" page opens Alanbix Pilote with one of these two links, and nothing else:
# install one game of the LAN, or free up space. Whatever the link asks, the window shows it and the player
# says yes first. The desktop starts the fixed copy of this script for them (see register_link).
LINK_PATTERN = r'^alanbix-pilote://(?:install/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})|(free-space))/?$'
LINK_KIND_PILOTE = 'x-scheme-handler/alanbix-pilote'
PILOTE_LINK_HANDLER = os.path.join(DATA_HOME, 'applications', 'alanbix-pilote-link.desktop')
# Beside the launcher: the fixed copy of this script the links start, and the games the player removed
PILOTE_HOME = os.path.join(os.path.dirname(LAUNCHER_DIR), 'AlanbixPilote')
SCRIPT_FILE = os.path.abspath(sys.argv[0])
OPENER =urllib.request.build_opener(urllib.request.ProxyHandler({}))   # the LAN is reached directly, never through a proxy


def http_json(url, body=None, token=None, timeout=60):
    headers = {'Content-Type': 'application/json; charset=utf-8'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = json.dumps(body).encode('utf-8') if body is not None else None
    with OPENER.open(urllib.request.Request(url, data=data, headers=headers), timeout=timeout) as answer:
        return json.loads(answer.read().decode('utf-8') or 'null')


def run(command, timeout=120):
    """(exit code, output) of a command; a missing or stuck one counts as failed."""
    try:
        done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        return done.returncode, done.stdout.decode('utf-8', 'replace').strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, str(error)



def open_launcher_window():
    """Opens the launcher's window as its menu entry does, in a unit of its own when the desktop has systemd: the
    launcher must outlive this window. Steam (a Deck, Bazzite) ends what a program it started leaves behind, and so
    does a desktop that starts a program in a unit of its own, a new session not withstanding."""
    data_dir = os.path.join(LAUNCHER_DIR, 'Data')
    if shutil.which('systemd-run'):
        passed = ['--setenv=%s=%s' % (name, os.environ[name]) for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'XAUTHORITY', 'LANG')
                  if os.environ.get(name)]
        if run(['systemd-run', '--user', '--collect', '--quiet', '--working-directory=' + LAUNCHER_DIR,
                '--setenv=LANCOMMANDER_DATA_DIR=' + data_dir] + passed + [EXE], timeout=15)[0] == 0:
            return
    subprocess.Popen([EXE], cwd=LAUNCHER_DIR, env=dict(os.environ, LANCOMMANDER_DATA_DIR=data_dir),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def launcher_address(setup):
    """The address the launcher keeps: the organiser's frontal when there is one (the launcher's own game downloads
    may then come from a PC of the LAN), else the server. This script itself always talks to the server."""
    return (setup.get('launcher_url') or setup['server_url']).rstrip('/')

class Refused(RuntimeError):
    """The player did not give the administrator rights: prompt closed, wrong password."""


def run_as_root(command, fine=(0,)):
    """For the changes that need it (a firewall). sudo when it asks nothing, else the desktop's own prompt.
    Gives the command's exit code back, one of `fine`."""
    asked = None
    if os.geteuid() != 0:
        if run(['sudo', '-n', 'true'])[0] == 0:
            command = ['sudo', '-n'] + command
        elif shutil.which('pkexec'):
            command, asked = ['pkexec'] + command, 'pkexec'
        else:
            command, asked = ['sudo'] + command, 'sudo'
    code, output = run(command, timeout=300)
    if code in fine:
        return code
    # pkexec: 126 = its prompt was closed, 127 = not authorised; sudo says so under its own name
    if (asked == 'pkexec' and code in (126, 127)) or (asked == 'sudo' and output.startswith('sudo:')):
        raise Refused(output)
    raise RuntimeError(output or 'administrator rights refused')


def to_request(link):
    """What a link asks, or None when it is not one of the two."""
    found = re.match(LINK_PATTERN, (link or '').strip(), re.IGNORECASE)
    if not found:
        return None
    return {'kind': 'install', 'ids': [found.group(1).lower()]} if found.group(1) else {'kind': 'free-space'}


def size_text(count):
    text = '%.1f' % (count / 1e9) if count >= 1e9 else '%d' % round(count / 1e6)
    return T['size_gb' if count >= 1e9 else 'size_mb'].format(text.replace('.', ',') if LANG in ('fr', 'es') else text)


def folder_size(path):
    total = 0
    for folder, _, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(folder, name)).st_size
            except OSError:
                pass
    return total


def claim_window(text):
    """One window at a time. Opened again (a second link, the file run twice), this run hands what it was asked
    to the open one and gives None; the first one gets a socket that the others reach. An abstract socket:
    no file to clean up, gone with the process."""
    name = '\0alanbix-pilote-%d' % os.getuid()
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        server.bind(name)
    except OSError:
        try:
            other = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            other.settimeout(3)
            other.connect(name)
            other.sendall((text or 'show').encode('utf-8')[:400])
            other.close()
        except OSError:
            pass
        return None
    server.listen(4)
    server.setblocking(False)
    return server


def forget_handler(kind, handler):
    """The desktop's note that links of this kind go to that file, once the file is gone."""
    config = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'mimeapps.list')
    try:
        with open(config, encoding='utf-8') as f:
            lines = f.read().split('\n')
        kept = [line for line in lines if not (line.startswith(kind + '=') and os.path.basename(handler) in line)]
        if kept != lines:
            with open(config, 'w', encoding='utf-8') as f:
                f.write('\n'.join(kept))
    except OSError:
        pass


def reachable(host, port, seconds=1.5):
    try:
        socket.create_connection((host, port), timeout=seconds).close()
        return True
    except OSError:
        return False


#__RELAY__# the relay that lets the PCs of the LAN share games lives in relay.py; Alanbix puts it here when it hands this file out
try:
    RELAY
except NameError:   # the file as it sits in the repository, started by hand for a test
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'relay.py'), encoding='utf-8') as _f:
        exec(_f.read())
# "Share my games with the LAN": ticked by default (sharing is usual at a LAN), unticked is remembered on this PC
SHARE_MARK = os.path.join(PILOTE_HOME, 'share.off')


class Pilote:
    """The work, and what it shares with whatever shows it (window or terminal)."""

    def __init__(self):
        self.code = CODE
        self.games_dir = os.path.abspath(ARGS.games_dir) if ARGS.games_dir else None
        self.zips_dir = os.path.abspath(ARGS.zips_dir) if ARGS.zips_dir else self.read_memory()['zips'] or None
        self.state_file = os.path.join(STATE_HOME, 'alanbix-pilote', 'network-state.json')
        if ARGS.simulation:   # a simulation keeps its own state, away from the real one
            self.state_file = os.path.join(STATE_HOME, 'alanbix-pilote', 'simulation', 'network-state.json')
        self.keep = [name for name in ARGS.network_keep.split('|') if name]
        self.installed = []
        self.setup = None          # what Alanbix answered to the code, kept for "Try again": a code only works once
        self.code_spent = False    # the code of the file was refused: it is not sent again
        self.approval = None       # {'url', 'word'} while the player is asked to agree on their page
        self.request = None        # what a link (or a button of the window) asks: {'kind': 'install', 'ids'} or {'kind': 'free-space'}
        self.windowed = False      # shown in a window (else in a terminal)
        self.listener = None       # where a second run hands its request over (see claim_window)
        self.share = not os.path.exists(SHARE_MARK)
        self.relay_set = False     # the relay knows the player's session: sharing may start
        self.reset()

    def reset(self):
        self.steps = {}            # name -> (state, detail)
        self.progress = -1         # 0..100, or -1 while it only knows it is busy
        self.finished = None       # 'ok' / 'failed'
        self.ask = None            # 'network' / 'folder': the work waits for the answer
        self.answer = ARGS.network_answer
        self.plan = None
        self.disable = None        # the connections the player left ticked
        self.log = []              # what was changed on this PC, line by line
        self.report_token = None
        self.clean = None          # the boxes ticked in the cleaning panel, while it runs
        self.clean_state = ''
        self.clean_result = None
        self.confirm = None        # what the player is asked about the request, and their answer
        self.confirm_answer = None
        self.offered = []          # games of their tournaments the player removed: offered, not installed again

    # ------------------------------------------------------------------ small tools
    def step(self, name, state, detail=''):
        self.steps[name] = (state, detail)

    def report(self, name, state, detail=''):
        """Alanbix shows this on the player's page; a lost report never stops the work."""
        if not self.report_token:
            return
        try:
            http_json(ALANBIX_URL.rstrip('/') + '/lancommander/progress',
                      {'token': self.report_token, 'step': name, 'state': state, 'detail': detail}, timeout=15)
        except (OSError, ValueError):
            pass

    def launcher(self, *arguments, while_running=None):
        """Runs the launcher without its window and waits for it."""
        process = subprocess.Popen([EXE] + list(arguments), cwd=LAUNCHER_DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        while process.poll() is None:
            time.sleep(1)
            if while_running:
                try:
                    while_running()
                except Exception:   # an estimate of the progress never stops an install
                    pass

    def wait_while_launcher_writes(self, pids, on_wait):
        """Closing a launcher that downloads or installs loses the game: it is left to finish. One that writes
        nothing for 5 s is idle; a busy one is waited for until it has been quiet for a minute."""
        def written():
            total = 0
            for pid in pids:
                try:
                    with open('/proc/%d/io' % pid) as f:
                        total += int(re.search(r'(?m)^write_bytes:\s*(\d+)', f.read()).group(1))
                except (OSError, AttributeError):
                    pass   # gone, or not readable: taken as idle
            return total

        quiet, needed, before = 0, 1, written()
        while quiet < needed:
            time.sleep(5)
            now = written()
            if now - before > 1048576:
                if needed == 1:
                    needed = 12
                    on_wait()
                quiet = 0
            else:
                quiet += 1
            before = now

    def stop_launcher(self, on_wait):
        """Its settings and library are about to change. on_wait: tells the player why nothing moves."""
        mine = []
        for pid in filter(str.isdigit, os.listdir('/proc')):
            try:
                if os.path.realpath('/proc/%s/exe' % pid) == os.path.realpath(EXE):
                    mine.append(int(pid))
            except OSError:
                pass
        if mine:
            self.wait_while_launcher_writes(mine, on_wait)
        for pid in mine:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        for _ in range(25):
            if not any(os.path.exists('/proc/%d' % pid) for pid in mine):
                return
            time.sleep(0.2)
        for pid in mine:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass

    def games_dirs(self):
        try:
            with open(SETTINGS, encoding='utf-8') as f:
                found = re.search(r'(?m)^\s*InstallDirectories:\s*\n((?:[ \t]*-[ \t]*.+\n?)+)', f.read())
        except OSError:
            return []
        if not found:
            return []
        return [d for d in (re.sub(r'^\s*-\s*', '', line).strip().strip('\'"').replace("''", "'")
                            for line in found.group(1).split('\n')) if d]

    def launcher_games(self):
        """The game folders that carry the launcher's mark: (name, path, games folder, ids)."""
        games = []
        for folder in self.games_dirs():
            if not os.path.isdir(folder):
                continue
            for name in sorted(os.listdir(folder)):
                mark = os.path.join(folder, name, '.lancommander')
                if os.path.isdir(mark):
                    ids = [i for i in os.listdir(mark) if re.fullmatch(r'[0-9a-fA-F-]{36}', i)]
                    games.append((name, os.path.join(folder, name), folder, ids))
        return games

    def game_installed(self, game_id):
        return any(game_id in ids for _, _, _, ids in self.launcher_games())

    # ---- game sharing between the PCs of the LAN (relay.py). The copies kept for the others live on the games
    # disk, in a folder of the games folder that the launcher does not know (it carries no .lancommander mark).
    def copies_dir(self):
        folders = self.games_dirs()
        return os.path.join(folders[0], '.alanbix-partage') if folders else None

    def set_relay(self, setup):
        RELAY.setup(setup['server_url'], setup['report_token'], self.copies_dir())
        RELAY.allowed = setup.get('sharing') is not False
        self.relay_set = True

    def set_server_address(self, address):
        """The launcher's server address: the relay on this PC while it installs, then the LAN's server again."""
        with open(SETTINGS, encoding='utf-8') as f:
            text = f.read()
        text = re.sub(r'(?m)^(  ServerAddress:).*$', lambda found: found.group(1) + ' ' + address + '/', text)
        with open(SETTINGS, 'w', encoding='utf-8') as f:
            f.write(text)

    def share_allowed(self):
        """Other PCs can reach the sharing port: no firewall is on, or the network step opened it to the LAN."""
        state = self.read_state() or {}
        if any(state.get(key) for key in ('ufw', 'ufw_seen', 'firewalld', 'firewalld_seen')):
            return True
        try:
            with open('/etc/ufw/ufw.conf', encoding='utf-8') as f:
                if re.search(r'(?m)^\s*ENABLED\s*=\s*yes', f.read()) and shutil.which('ufw'):
                    return False
        except OSError:
            pass
        return not (shutil.which('firewall-cmd') and run(['systemctl', 'is-active', 'firewalld'])[1] == 'active')

    def switch_sharing(self, on):
        """Ticked or unticked in the window. Unticked, the copies kept for the others have no use left: they go."""
        self.share = on
        try:
            if not on:
                os.makedirs(PILOTE_HOME, exist_ok=True)
                open(SHARE_MARK, 'w').close()
            elif os.path.exists(SHARE_MARK):
                os.remove(SHARE_MARK)
        except OSError:
            pass
        if not on and self.relay_set:
            RELAY.stop_sharing()
            RELAY.drop_all('freed')

    # ---- what Alanbix Pilote remembers on this PC: the games the launcher had at its last run, and the ones the
    # player removed since (in "Free up space", or in the launcher). A removed game is not installed again by
    # itself: the window offers it.
    def read_memory(self):
        try:
            with open(os.path.join(PILOTE_HOME, 'state.json'), encoding='utf-8') as f:
                saved = json.load(f)
            return {'installed': [i for i in saved.get('installed') or [] if i], 'removed': [i for i in saved.get('removed') or [] if i],
                    'zips': str(saved.get('zips') or '')}
        except (OSError, ValueError, AttributeError):
            return {'installed': [], 'removed': [], 'zips': ''}

    def save_memory(self, memory):
        try:
            os.makedirs(PILOTE_HOME, exist_ok=True)
            with open(os.path.join(PILOTE_HOME, 'state.json'), 'w', encoding='utf-8') as f:
                saved = {key: list(dict.fromkeys(memory[key])) for key in ('installed', 'removed')}
                saved['zips'] = self.zips_dir or memory.get('zips') or ''
                json.dump(saved, f)
        except OSError:
            pass   # only a game removed earlier might be offered as new

    def installed_ids(self):
        return [i.lower() for _, _, _, ids in self.launcher_games() for i in ids]

    def save_installed(self):
        memory = self.read_memory()
        memory['installed'] = self.installed_ids()
        self.save_memory(memory)

    # ------------------------------------------------------------------ network (NetworkManager)
    def read_state(self):
        try:
            with open(self.state_file, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def write_state(self, state):
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        with open(self.state_file, 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=1)

    def change(self, text, command=None, root=False):
        """Every change goes through here, said in the player's language once it is made: in simulation it is only listed."""
        if command and not ARGS.simulation:
            if root:
                run_as_root(command)
            else:
                self.network_manager(command)
        self.log = self.log + [text]

    def network_manager(self, command):
        """One change asked of NetworkManager. A desktop session may change its own network; where this PC is
        stricter, the same change is made with administrator rights."""
        code, output = run(command)
        if code != 0 and 'not authorized' in output:
            run_as_root(command)
        elif code != 0:
            raise RuntimeError(output or ' '.join(command))

    def network_plan(self, server_url):
        """What would change, read without any right."""
        address = ARGS.network_server
        if not address:
            address = socket.gethostbyname(urllib.parse.urlparse(server_url).hostname)
            if ipaddress.ip_address(address).is_loopback:
                return {'skip': T['net_local']}
        if not shutil.which('nmcli') or run(['nmcli', '-t', '-f', 'RUNNING', 'general'])[1] != 'running':
            return {'skip': T['net_no_nm']}
        route = re.search(r'\bdev (\S+)', run(['ip', '-4', 'route', 'get', address])[1])
        if not route:
            return {'skip': T['net_no_nm']}
        lan = route.group(1)
        devices = [line.split(':') for line in run(['nmcli', '-t', '-f', 'DEVICE,TYPE,STATE', 'device'])[1].split('\n') if line.count(':') >= 2]
        kinds = {d[0]: d[1] for d in devices}
        if kinds.get(lan) in ('tun', 'wireguard', 'vpn') or re.match(r'(tun|tap|wg|tailscale|zt)', lan):
            return {'skip': T['net_vpn']}
        # only what NetworkManager itself connected: bridges of containers and such are left alone
        others = [{'name': d[0], 'label': '%s (%s)' % (d[0], d[1])} for d in devices
                  if d[0] != lan and d[2] == 'connected' and d[1] in ('wifi', 'ethernet', 'wireguard', 'tun', 'vpn', 'gsm')]
        uuid = run(['nmcli', '-g', 'GENERAL.CON-UUID', 'device', 'show', lan])[1].strip()
        static = ''
        if uuid and run(['nmcli', '-g', 'ipv4.method', 'connection', 'show', uuid])[1].strip() == 'manual':
            static = run(['nmcli', '-g', 'ipv4.addresses', 'connection', 'show', uuid])[1].strip()
        # A firewall that is on gets one opening: the PCs of the LAN's own network (Linux firewalls know no programs)
        inet = re.search(r'\binet (\S+)', run(['ip', '-4', '-o', 'addr', 'show', 'dev', lan])[1])
        subnet = str(ipaddress.ip_interface(inet.group(1)).network) if inet else ''
        try:
            with open('/etc/ufw/ufw.conf', encoding='utf-8') as f:
                enabled = re.search(r'(?m)^\s*ENABLED\s*=\s*yes', f.read()) is not None
        except OSError:
            enabled = False
        # Not asked twice: what an earlier run opened is in its saved state. The firewall's own settings are not
        # read here: reading them may ask for the administrator's password, before the player agreed to anything.
        state = self.read_state() or {}
        ufw = subnet if enabled and shutil.which('ufw') and subnet not in (state.get('ufw'), state.get('ufw_seen')) else ''
        firewalld = ''
        if subnet and shutil.which('firewall-cmd') and run(['systemctl', 'is-active', 'firewalld'])[1] == 'active':
            if subnet not in (state.get('firewalld'), state.get('firewalld_seen')):
                firewalld = subnet
        if not others and not static and not ufw and not firewalld:
            return {'ready': True}
        return {'lan': lan, 'lan_label': '%s (%s)' % (lan, kinds.get(lan, '?')), 'uuid': uuid, 'others': others, 'static': static,
                'ufw': ufw, 'firewalld': firewalld}

    def apply_network(self, plan, disable):
        if not self.read_state():
            # Saved once: a second run must not take the LAN settings for the player's own
            saved = {'date': datetime.datetime.now().isoformat(timespec='seconds'), 'lan': plan['lan'], 'uuid': plan['uuid'],
                     'disconnected': [], 'ipv4': None, 'ufw': '', 'firewalld': ''}
            if plan['static']:
                values = run(['nmcli', '-g', 'ipv4.addresses,ipv4.gateway,ipv4.dns', 'connection', 'show', plan['uuid']])[1].split('\n')
                values += [''] * 3
                saved['ipv4'] = {'addresses': values[0], 'gateway': values[1], 'dns': values[2]}
            self.write_state(saved)
        state = self.read_state()
        for name in disable:
            # its connection is noted first: a VPN's card is gone once it is switched off
            uuid = run(['nmcli', '-g', 'GENERAL.CON-UUID', 'device', 'show', name])[1].strip()
            self.change(T['log_dev_off'].format(name), ['nmcli', 'device', 'disconnect', name])
            state['disconnected'] = [d for d in state['disconnected'] if d['name'] != name] + [{'name': name, 'uuid': uuid}]
            self.write_state(state)
        if plan['static']:
            self.change(T['log_dhcp'].format(plan['lan']),
                        ['nmcli', 'connection', 'modify', plan['uuid'], 'ipv4.method', 'auto', 'ipv4.addresses', '', 'ipv4.gateway', '', 'ipv4.dns', ''])
            self.change(T['log_renew'].format(plan['lan']), ['nmcli', 'connection', 'up', plan['uuid']])
        if plan['ufw']:
            # One command, so one question for the rights. It looks first, with those rights: the rule of an
            # earlier run (it carries this script's name) is taken back as its own, one the player had set
            # themself (exit 9) stays theirs, and the cleaning will not take it away.
            rule = 'ufw allow from ' + plan['ufw']
            script = ('ufw show added | grep -Fqx "{0} comment \'Alanbix Pilote\'" && exit 0; '
                      'ufw show added | grep -Eq "^{1}( comment .*)?$" && exit 9; '
                      '{0} comment "Alanbix Pilote"').format(rule, rule.replace('.', '[.]'))
            if ARGS.simulation or run_as_root(['sh', '-c', script], fine=(0, 9)) == 0:
                self.log = self.log + [T['log_ufw_allow'].format(plan['ufw'])]
                state['ufw'] = plan['ufw']
            state['ufw_seen'] = plan['ufw']
            self.write_state(state)
        if plan['firewalld']:
            # Its "trusted" zone, now and after a restart: one command, so one question for the rights. It looks
            # first, with those rights: a source the player had set themself (exit 9) stays theirs, and the
            # cleaning will not take it away.
            script = ('firewall-cmd -q --permanent --zone=trusted --query-source={0} && exit 9; '
                      'firewall-cmd -q --permanent --zone=trusted --add-source={0} && '
                      'firewall-cmd -q --zone=trusted --add-source={0}').format(plan['firewalld'])
            if ARGS.simulation or run_as_root(['sh', '-c', script], fine=(0, 9)) == 0:
                self.log = self.log + [T['log_firewalld_allow'].format(plan['firewalld'])]
                state['firewalld'] = plan['firewalld']
            state['firewalld_seen'] = plan['firewalld']
            self.write_state(state)

    def undo_network(self):
        state = self.read_state()
        if not state:
            self.log = self.log + [T['log_nothing']]
            return
        for item in state.get('disconnected') or []:
            name = item['name']
            if not ARGS.simulation:
                try:
                    try:
                        # A card that is still there may connect by itself again: at once when its network is around
                        # (a home Wi-Fi is not, at the LAN), by itself later otherwise
                        self.network_manager(['nmcli', 'device', 'set', name, 'autoconnect', 'yes'])
                        run(['nmcli', 'device', 'connect', name])
                    except RuntimeError:
                        if not item.get('uuid'):
                            raise
                        self.network_manager(['nmcli', 'connection', 'up', item['uuid']])   # a VPN: its connection is started again
                except RuntimeError as error:
                    # one connection that will not come back never keeps the rest of the cleaning from being done
                    self.log = self.log + [T['log_dev_failed'].format(name, error)]
                    continue
            self.log = self.log + [T['log_dev_on'].format(name)]
        ipv4 = state.get('ipv4')
        if ipv4 and ipv4.get('addresses'):
            def clean(value):
                return ','.join(part.strip() for part in re.split(r'[,|]', value) if part.strip())
            self.change(T['log_static_back'].format(state['lan']),
                        ['nmcli', 'connection', 'modify', state['uuid'], 'ipv4.addresses', clean(ipv4['addresses']),
                         'ipv4.gateway', ipv4.get('gateway', '').strip(), 'ipv4.dns', clean(ipv4.get('dns', '')), 'ipv4.method', 'manual'])
            self.change(T['log_renew'].format(state['lan']), ['nmcli', 'connection', 'up', state['uuid']])
        if state.get('ufw'):
            self.change(T['log_ufw_back'].format(state['ufw']), ['ufw', 'delete', 'allow', 'from', state['ufw']], root=True)
        if state.get('firewalld'):
            self.change(T['log_firewalld_back'].format(state['firewalld']),
                        ['sh', '-c', 'firewall-cmd -q --permanent --zone=trusted --remove-source={0}; '
                                     'firewall-cmd -q --zone=trusted --remove-source={0}'.format(state['firewalld'])], root=True)
        self.log = self.log + [T['log_state_removed']]
        if not ARGS.simulation:
            os.remove(self.state_file)
            try:
                os.rmdir(os.path.dirname(self.state_file))   # nothing of this script stays on the PC
            except OSError:
                pass

    # ------------------------------------------------------------------ whose PC this is
    def read_link(self):
        try:
            with open(LINK_FILE, encoding='utf-8') as f:
                saved = json.load(f)
            return saved['link'] if saved.get('url') == ALANBIX_URL else None
        except (OSError, ValueError, KeyError, AttributeError):
            return None

    def write_link(self, link):
        if not link:
            return
        try:
            os.makedirs(os.path.dirname(LINK_FILE), exist_ok=True)
            with open(os.open(LINK_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as f:
                json.dump({'url': ALANBIX_URL, 'link': link}, f)
        except OSError:
            pass   # this PC will only be asked again next time

    def forget_link(self, tell=False):
        link = self.read_link()
        if tell and link:
            try:
                http_json(ALANBIX_URL.rstrip('/') + '/lancommander/unlink', {'link': link}, timeout=10)
            except (OSError, ValueError):
                pass
        try:
            os.remove(LINK_FILE)
        except OSError:
            pass

    def open_page(self):
        if self.approval and ARGS.page_file:
            with open(ARGS.page_file, 'w', encoding='utf-8') as f:
                f.write(self.approval['url'] + '\n')
        elif self.approval and shutil.which('xdg-open'):
            subprocess.Popen(['xdg-open', self.approval['url']], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def pair(self):
        """The player's session, with whatever this PC holds: the code of the downloaded file (once, for ten
        minutes), else what an earlier run left here, else the player's agreement on their own page.
        Nothing is typed. A refusal is an HTTPError the caller turns into words."""
        base = ALANBIX_URL.rstrip('/') + '/lancommander/'
        # A run for a link's request leaves the steps of the last full run on the player's page
        purpose = 'request' if self.request else 'run'
        if not self.code_spent and self.code:   # the fixed copy the links start holds none
            try:
                return http_json(base + 'setup', {'code': self.code, 'purpose': purpose})
            except urllib.error.HTTPError as error:
                if error.code not in (404, 429):   # 429: too many wrong codes from this address, which is not this PC's doing
                    raise
                self.code_spent = True
        link = self.read_link()
        if link:
            try:
                return http_json(base + 'setup', {'link': link, 'purpose': purpose})
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
                self.forget_link()
        asked = http_json(base + 'approval', {})
        self.approval = {'url': ALANBIX_URL.rstrip('/') + '/dashboard/games?pilote=' + asked['request'], 'word': asked['word']}
        self.step('pair', 'running', T['pair_waiting'].format(asked['word']))
        self.open_page()
        until = time.time() + asked['expires_in']
        while time.time() < until:
            time.sleep(2)
            answer = http_json(base + 'setup', {'request': asked['request'], 'purpose': purpose})
            if not answer.get('pending'):
                return answer
        raise urllib.error.HTTPError(base + 'setup', 404, 'expired', None, None)

    # ------------------------------------------------------------------ the launcher's settings
    def write_session(self, setup):
        """Signs the launcher in: the session goes into its settings, so the player types no password."""
        expiration = datetime.datetime.fromisoformat(str(setup['token']['expiration']).replace('Z', '+00:00'))
        if expiration.tzinfo:
            expiration = expiration.astimezone(datetime.timezone.utc)
        expires = expiration.strftime('%Y-%m-%dT%H:%M:%S.') + '%07dZ' % (expiration.microsecond * 10)
        session = ['Authentication:', '  ServerAddress: %s/' % launcher_address(setup), '  Token:',
                   '    AccessToken: %s' % setup['token']['access_token'], '    RefreshToken: %s' % setup['token']['refresh_token'],
                   '    Expiration: %s' % expires]
        lines = []
        if os.path.exists(SETTINGS):
            with open(SETTINGS, encoding='utf-8') as f:
                old = f.read().split('\n')
            found, i = False, 0
            while i < len(old):
                if re.fullmatch(r'Authentication:\s*', old[i]):
                    found = True
                    lines += session
                    i += 1
                    while i < len(old) and not re.match(r'\S', old[i]):
                        # the block's other settings stay; its address and session are the new ones
                        if re.match(r'  (?!ServerAddress:|Token:)\S', old[i]):
                            lines.append(old[i])
                        i += 1
                else:
                    lines.append(old[i])
                    i += 1
            if not found:
                lines = session + lines
        else:
            lines = session
        if self.games_dir:
            # The folder the player just chose becomes the launcher's games folder
            folder = "  - '%s'" % self.games_dir.replace("'", "''")
            at = next((n for n, line in enumerate(lines) if re.match(r'\s+InstallDirectories:', line)), -1)
            if at >= 0:
                while at + 1 < len(lines) and re.match(r'\s*-\s', lines[at + 1]):
                    del lines[at + 1]
                lines[at] = '  InstallDirectories:'
                lines.insert(at + 1, folder)
            elif 'Games:' in lines:
                lines[lines.index('Games:') + 1:lines.index('Games:') + 1] = ['  InstallDirectories:', folder]
            else:
                lines += ['Games:', '  InstallDirectories:', folder]
        os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
        with open(SETTINGS, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines).rstrip('\n') + '\n')

    def write_menu_entry(self):
        """An entry in the applications menu, and the lancommander:// links declared to the desktop.

        Two traps of the launcher on Linux are closed here. It only declares its links the first time its window is
        opened: written now, the links of Alanbix work at once. And it keeps its session under whatever folder it is
        started from, so a link opened from a browser found a launcher that asked for the server again: both entries
        name the data folder outright. The launcher writes the links file again, without that, each time its window
        opens: the file is made read-only, which the launcher only notes in its log."""
        os.makedirs(os.path.dirname(MENU_ENTRY), exist_ok=True)
        command = 'env LANCOMMANDER_DATA_DIR="%s" "%s"' % (os.path.join(LAUNCHER_DIR, 'Data'), EXE)
        with open(MENU_ENTRY, 'w', encoding='utf-8') as f:
            f.write('\n'.join(['[Desktop Entry]', 'Type=Application', 'Name=LANCommander', 'Comment=Alanbix Pilote', 'Exec=' + command,
                               'Path=%s' % LAUNCHER_DIR, 'Icon=lancommander', 'Terminal=false', 'Categories=Game;', '']))
        if os.path.exists(LINK_HANDLER):
            os.chmod(LINK_HANDLER, 0o644)
        with open(LINK_HANDLER, 'w', encoding='utf-8') as f:
            f.write('\n'.join(['[Desktop Entry]', 'Type=Application', 'Name=LANCommander Launcher', 'Comment=Opens lancommander:// links',
                               'Exec=' + command + ' %u', 'Icon=lancommander', 'Terminal=false', 'NoDisplay=true', 'MimeType=%s;' % LINK_KIND, '']))
        os.chmod(LINK_HANDLER, 0o444)
        run(['xdg-mime', 'default', os.path.basename(LINK_HANDLER), LINK_KIND])
        run(['update-desktop-database', os.path.dirname(MENU_ENTRY)])

    def remove_menu_entry(self):
        """Takes back what leads to this launcher, and nothing that leads elsewhere."""
        for path, text in ((MENU_ENTRY, T['log_menu_removed']), (LINK_HANDLER, T['log_link_removed_linux'])):
            try:
                with open(path, encoding='utf-8') as f:
                    mine = '"%s"' % EXE in f.read()
            except OSError:
                continue
            if mine:
                os.remove(path)
                self.log = self.log + [text]
                if path == LINK_HANDLER:
                    forget_handler(LINK_KIND, LINK_HANDLER)
        run(['update-desktop-database', os.path.dirname(MENU_ENTRY)])

    def register_link(self):
        """The alanbix-pilote:// links, for this user only (no administrator). The desktop starts a fixed copy of this
        script (the downloaded file may move or go), the link given as one argument that only ever has to match
        LINK_PATTERN. Without a window (no GTK for Python), the link opens a terminal."""
        os.makedirs(PILOTE_HOME, exist_ok=True)
        copy = os.path.join(PILOTE_HOME, 'alanbix-pilote.sh')
        if os.path.realpath(SCRIPT_FILE) != os.path.realpath(copy):
            with open(SCRIPT_FILE, encoding='utf-8') as f:
                text = f.read()
            # without the one-time code of the download: it is spent, and the copy is started again and again
            with open(copy, 'w', encoding='utf-8') as f:
                f.write(re.sub(r"(?m)^CODE = '[^']*'", "CODE = ''", text, count=1))
        os.makedirs(os.path.dirname(PILOTE_LINK_HANDLER), exist_ok=True)
        with open(PILOTE_LINK_HANDLER, 'w', encoding='utf-8') as f:
            f.write('\n'.join(['[Desktop Entry]', 'Type=Application', 'Name=Alanbix Pilote', 'Comment=Opens alanbix-pilote:// links',
                               'Exec=python3 "%s" --link %%u' % copy, 'Terminal=%s' % ('false' if self.windowed else 'true'),
                               'NoDisplay=true', 'MimeType=%s;' % LINK_KIND_PILOTE, '']))
        run(['xdg-mime', 'default', os.path.basename(PILOTE_LINK_HANDLER), LINK_KIND_PILOTE])
        run(['update-desktop-database', os.path.dirname(PILOTE_LINK_HANDLER)])
        # The player's "My games" page now offers buttons that open this window
        self.tell_link(True)

    def tell_link(self, declared):
        if self.report_token:
            try:
                http_json(ALANBIX_URL.rstrip('/') + '/lancommander/pilote-link', {'token': self.report_token, 'declared': declared}, timeout=15)
            except (OSError, ValueError):
                pass

    def remove_link(self):
        """Takes back the alanbix-pilote:// links and the fixed copy they start, when they are this script's."""
        try:
            with open(PILOTE_LINK_HANDLER, encoding='utf-8') as f:
                mine = PILOTE_HOME in f.read()
        except OSError:
            mine = False
        if mine:
            os.remove(PILOTE_LINK_HANDLER)
            forget_handler(LINK_KIND_PILOTE, PILOTE_LINK_HANDLER)
            run(['update-desktop-database', os.path.dirname(PILOTE_LINK_HANDLER)])
            self.log = self.log + [T['log_pilote_link_removed']]
        self.tell_link(False)
        shutil.rmtree(PILOTE_HOME, ignore_errors=True)
        if os.path.exists(PILOTE_HOME):
            raise RuntimeError(PILOTE_HOME)

    # ------------------------------------------------------------------ the work
    def work(self):
        try:
            if self.clean:
                self.work_clean()
            else:
                self.installed = [g[0] for g in self.launcher_games()]   # what the cleaning can offer, even if the rest fails
                self.work_setup()
        except Exception as error:   # nothing may leave the window waiting for ever
            if self.clean:
                self.clean_result = str(error)
            else:
                self.finish('failed')

    def finish(self, result):
        self.installed = [g[0] for g in self.launcher_games()]
        self.save_installed()
        if self.relay_set and self.setup:   # the room on the games disk, for the "My PC" bar of the player's page
            self.set_relay(self.setup)
            RELAY.send_state()
        self.progress = -1
        self.finished = result

    def work_setup(self):
        # ---- 1. the code against the player's session
        setup = self.setup   # "Try again" after a later step failed: the code is used up, its answer still holds
        if not setup:
            self.step('pair', 'running', T['pair_running'])
            try:
                setup = self.pair()
            except urllib.error.HTTPError as error:
                words = {403: T['pair_refused'], 404: T['pair_expired'], 429: T['pair_too_many']}
                self.step('pair', 'failed', words.get(error.code) or T['pair_failed_net'].format(error))
                return self.finish('failed')
            except (OSError, ValueError, KeyError) as error:
                self.step('pair', 'failed', T['pair_failed_net'].format(getattr(error, 'reason', error)))
                return self.finish('failed')
            finally:
                self.approval = None
            self.setup = setup
            self.write_link(setup.get('link'))
        self.report_token = setup['report_token']
        self.step('pair', 'done', T['pair_done'].format(setup['username']))
        self.set_relay(setup)

        # A game the launcher had at the last run and has no longer was removed by the player (in the launcher, or here)
        lan_games = {str(g['id']).lower(): g for g in setup.get('lan_games') or []}
        memory = self.read_memory()
        if os.path.exists(EXE):
            now = self.installed_ids()
            memory['removed'] = memory['removed'] + [i for i in memory['installed'] if i not in now]
            memory['installed'] = now
            self.save_memory(memory)

        # ---- what a link (or a button of the window) asks: the player says yes, or ticks, before anything is done
        request = self.request
        if request:
            self.step('network', 'skipped', T['req_kept'])
            if request['kind'] == 'install':
                ids = [i for i in request['ids'] if i in lan_games]   # only a game of the LAN
                if not ids:
                    self.step('launcher', 'skipped', T['req_kept'])
                    self.step('games', 'failed', T['req_unknown_game'])
                    return self.finish('failed')
                request['ids'] = ids
                self.confirm = {'kind': 'install', 'names': [lan_games[i]['name'] for i in ids]}
            else:
                # The installed games, those whose tournaments are over for the player first, then those of no
                # tournament of theirs, then those they still play
                mine = {str(g['id']).lower() for g in setup.get('games') or []}
                listing = []
                # The copies kept for the other PCs of the LAN come before any game, ticked
                if RELAY.games():
                    count = RELAY.copies_size()
                    listing.append({'name': '', 'path': '::copies', 'ids': [], 'order': -1, 'bytes': count, 'ticked': True,
                                    'label': T['free_copies'].format(len(RELAY.games()), size_text(count))})
                for name, path, _, ids in self.launcher_games():
                    ids = [i.lower() for i in ids]
                    order = 2 if mine & set(ids) else 0 if any(lan_games.get(i, {}).get('finished') for i in ids) else 1
                    count = folder_size(path)
                    label = (T['free_game_finished'], T['free_game_other'], T['free_game_mine'])[order].format(name, size_text(count))
                    listing.append({'name': name, 'path': path, 'ids': ids, 'order': order, 'bytes': count, 'label': label})
                listing.sort(key=lambda g: (g['order'], -g['bytes']))
                folder = next((d for d in self.games_dirs() if os.path.isdir(d)), None)
                disk = T['free_disk'].format(folder, size_text(shutil.disk_usage(folder).free)) if folder else ''
                self.confirm = {'kind': 'free-space', 'games': listing, 'disk': disk}
            if request.get('confirmed'):
                self.confirm_answer = 'go'   # a button of the window: the click was the yes
            else:
                self.confirm_answer = None
                self.ask = 'confirm'
                while self.confirm_answer is None:
                    time.sleep(0.2)
            if self.confirm_answer == 'cancel':
                self.step('launcher', 'skipped', T['req_cancelled'])
                self.step('games', 'skipped', T['req_cancelled'])
                return self.finish('cancelled')
            if request['kind'] == 'free-space':
                return self.free_space(memory)

        # ---- 2. the network, only with the player's agreement. Whatever happens here, the rest goes on.
        try:
            self.step('network', 'running', T['net_checking'])
            # a request leaves the network as it is: the first run set it up
            plan = {'skip': T['req_kept']} if request else self.network_plan(setup['server_url'])
            if plan.get('skip'):
                self.step('network', 'skipped', plan['skip'])
                if not request:
                    self.report('network', 'skipped')
            elif plan.get('ready'):
                self.step('network', 'done', T['net_ready'])
                self.report('network', 'done')
            else:
                self.plan = plan
                if not self.answer:
                    self.step('network', 'running', T['net_asking'])
                    self.ask = 'network'
                    while not self.answer:
                        time.sleep(0.2)
                if self.answer != 'apply':
                    self.step('network', 'skipped', T['net_skipped'])
                    self.report('network', 'skipped')
                else:
                    self.step('network', 'running', T['net_applying_linux'])
                    self.report('network', 'running')
                    disable = self.disable if self.disable is not None else [o['name'] for o in plan['others'] if o['name'] not in self.keep]
                    self.apply_network(plan, disable)
                    server = urllib.parse.urlparse(setup['server_url'])
                    for _ in range(30):   # a new address may take a moment: wait until the LAN's server answers again
                        if reachable(server.hostname, server.port or 80, 1):
                            break
                        time.sleep(1)
                    self.step('network', 'done', T['net_done'])
                    self.report('network', 'done')
        except Refused:
            self.step('network', 'failed', T['net_rights_refused'])
            self.report('network', 'failed', 'rights refused')
        except Exception as error:
            self.step('network', 'failed', str(error))
            self.report('network', 'failed', str(error))

        # ---- 3. the launcher, from the LAN's own server
        try:
            def busy():
                self.step('launcher', 'running', T['launcher_busy'])
                self.report('launcher', 'running')
            self.stop_launcher(busy)
            fresh = not os.path.exists(EXE)
            if not fresh:
                self.step('launcher', 'done', T['launcher_present'])
            else:
                self.step('launcher', 'running', T['launcher_download'].format(0))
                self.report('launcher', 'running')
                machine = 'arm64' if os.uname().machine in ('aarch64', 'arm64') else 'x64'
                os.makedirs(LAUNCHER_DIR, exist_ok=True)
                archive = os.path.join(LAUNCHER_DIR, 'launcher.zip.part')
                with OPENER.open(setup['server_url'] + '/api/Launcher/Download?platform=Linux&architecture=' + machine, timeout=60) as answer, \
                        open(archive, 'wb') as out:
                    total, done = int(answer.headers.get('Content-Length') or 0), 0
                    while True:
                        block = answer.read(1048576)
                        if not block:
                            break
                        out.write(block)
                        done += len(block)
                        if total:
                            self.progress = int(100 * done / total)
                            self.step('launcher', 'running', T['launcher_download'].format(self.progress))
                self.progress = -1
                self.step('launcher', 'running', T['launcher_extract'])
                root = os.path.realpath(LAUNCHER_DIR) + os.sep
                with zipfile.ZipFile(archive) as z:
                    for entry in z.infolist():
                        target = os.path.realpath(os.path.join(LAUNCHER_DIR, entry.filename))
                        if not target.startswith(root):   # an entry stays inside the folder
                            continue
                        z.extract(entry, LAUNCHER_DIR)
                os.remove(archive)
                os.chmod(EXE, 0o755)   # the archive does not carry the right to run it
                self.step('launcher', 'done', T['launcher_done'])
            # A games folder that exists is kept: the player chose it. Settings without one (a launcher only
            # ever opened, still on its default folder) are treated like no settings: the player chooses.
            if not self.games_dir and not any(os.path.isdir(d) for d in self.games_dirs()):
                self.ask = 'folder'   # whatever shows the work asks; the work waits for the answer
                while not self.games_dir:
                    time.sleep(0.2)
            if self.games_dir:
                os.makedirs(self.games_dir, exist_ok=True)
            self.write_session(setup)
            if not ARGS.no_menu_entry:
                self.write_menu_entry()
                if not request:   # its own links, on a run from the downloaded file: a run for a link has them already
                    try:
                        self.register_link()
                    except OSError:
                        pass   # without them, the page only explains
            self.report('launcher', 'done')
        except Exception as error:
            self.step('launcher', 'failed', str(error))
            self.report('launcher', 'failed', str(error))
            return self.finish('failed')

        # ---- 4. the games of the player's tournaments, but the ones they removed: offered in the window, not installed again
        games = setup.get('games') or []
        if request:
            # The game asked for, into the player's library first (LANCommander only hands the launcher those): it is
            # no longer one the player removed
            games = [{'id': i, 'name': lan_games[i]['name']} for i in request['ids']]
            for game_id in request['ids']:
                try:
                    http_json('%s/api/Library/AddToLibrary/%s' % (setup['server_url'], game_id), {}, token=setup['token']['access_token'], timeout=30)
                except (OSError, ValueError):
                    pass
            memory['removed'] = [i for i in memory['removed'] if i not in request['ids']]
            self.save_memory(memory)
        else:
            self.offered = [g for g in games if str(g['id']).lower() in memory['removed']]
            games = [g for g in games if str(g['id']).lower() not in memory['removed']]
        if not games:
            self.step('games', 'done', T['games_none'])
            self.report('games', 'done')
            return self.finish_setup()
        try:
            self.step('games', 'running', T['games_sync'])
            self.report('games', 'running')
            self.launcher('Sync')
            # The installs go through the relay on this PC: it takes each game from another PC of the LAN when one
            # shares it. Without it, the launcher takes everything from the server, as before.
            try:
                self.set_relay(setup)
                self.set_server_address('http://127.0.0.1:%d' % RELAY.start_launcher())
            except (OSError, RuntimeError):
                RELAY.stop_launcher()
            ready, failed = 0, []
            for number, game in enumerate(games, 1):
                self.progress = int(100 * (number - 1) / len(games))
                self.step('games', 'running', T['game_installing'].format(game['name'], number, len(games)))
                self.report('games', 'running', '%s (%d/%d)' % (game['name'], number, len(games)))
                # A game folder left by an earlier launcher is unknown to a launcher installed just now:
                # only a launcher that was already there is trusted on what it has installed
                if not fresh and self.game_installed(game['id']):
                    ready += 1
                    continue
                if RELAY.port:
                    try:
                        self.use_local_zip(game, number, len(games))
                    except Exception:   # whatever goes wrong with the player's own zip, the game comes from the LAN
                        pass
                self.launcher('Install', '--GameId', game['id'], while_running=self.install_watch(setup, game, number, len(games)))
                if self.game_installed(game['id']):
                    ready += 1
                else:
                    failed.append(game['name'])
            self.end_relay(setup)
            if failed:
                self.step('games', 'failed', T['games_failed'].format(ready, ', '.join(failed)))
                self.report('games', 'failed', ', '.join(failed))
                return self.finish('failed')
            self.step('games', 'done', T['games_done'].format(ready))
            self.report('games', 'done')
            self.finish_setup()
        except Exception as error:
            self.step('games', 'failed', str(error))
            self.report('games', 'failed', str(error))
            self.finish('failed')
        finally:
            self.end_relay(setup)

    def end_relay(self, setup):
        """Whatever happened, the launcher talks to the LAN's server again."""
        if RELAY.port:
            try:
                self.set_server_address(launcher_address(setup))
            except OSError:
                pass
            RELAY.stop_launcher()

    def free_space(self, memory):
        """The launcher uninstalls each game the player ticked (Alanbix hears it from LANCommander)."""
        self.stop_launcher(lambda: self.step('launcher', 'running', T['launcher_busy']))   # its library is about to change
        self.step('launcher', 'skipped', T['req_kept'])
        gone, freed = 0, 0
        if '::copies' in self.confirm_answer:
            freed += RELAY.copies_size()
            self.share = False   # unticked in the window: nothing left to share
            RELAY.stop_sharing()
            RELAY.drop_all('freed')
        for game in [g for g in self.confirm['games'] if g['path'] != '::copies' and g['path'] in self.confirm_answer]:
            self.step('games', 'running', T['free_running'].format(game['name']))
            if os.path.exists(EXE):
                for game_id in game['ids']:
                    self.launcher('Uninstall', '--GameId', game_id)
            shutil.rmtree(game['path'], ignore_errors=True)
            if os.path.exists(game['path']):
                self.log = self.log + [T['log_game_kept'].format(game['name'])]
            else:
                gone, freed = gone + 1, freed + game['bytes']
                memory['removed'] = memory['removed'] + game['ids']
        self.save_memory(memory)
        self.step('games', 'done', T['free_done'].format(gone, size_text(freed)))
        self.finish('ok')

    def finish_setup(self):
        """Everything is installed. Before it starts a game the launcher reads the screens with xrandr, and
        gives up without a word when that program is missing (LANCommander 2.2.1, seen on Fedora 45): the
        player is told now, not at their first match."""
        if not shutil.which('xrandr'):
            self.step('launcher', 'failed', T['launcher_needs_xrandr'])
            self.report('launcher', 'failed', 'xrandr')
            return self.finish('failed')
        self.finish('ok')

    def use_local_zip(self, game, number, count):
        """A zip of this game the player already has (taken before the LAN): the relay installs from it. Only the
        very archive of the server is used: same size, then same SHA-256, which Alanbix computes the first time."""
        folder = self.zips_dir
        if not folder or not os.path.isdir(folder):
            return

        def ask():
            return http_json('%s/lancommander/share/reference' % ALANBIX_URL.rstrip('/'), {'token': RELAY.token, 'game': game['id']})

        ref = ask()
        zips = []
        for root, folders, files in os.walk(folder):
            if root[len(folder):].count(os.sep) >= 2:
                folders[:] = []
            for name in files:
                path = os.path.join(root, name)
                if (name.lower().endswith('.zip') and os.path.isfile(path) and os.path.getsize(path) == ref.get('size')
                        and not os.path.exists(path + '.aria2')):   # not still downloading
                    zips.append(path)
        if not zips:
            return
        self.step('games', 'running', T['zip_checking'].format(game['name'], number, count))
        until = time.time() + 600
        while not ref.get('sha256') and time.time() < until:
            time.sleep(3)
            ref = ask()
        if not ref.get('sha256'):
            return
        for path in zips:
            digest = hashlib.sha256()
            with open(path, 'rb') as f:
                for block in iter(lambda: f.read(4 << 20), b''):
                    digest.update(block)
            if digest.hexdigest() == ref['sha256']:
                RELAY.use_file(game['id'], path, ref['sha256'], ref.get('installed') or 0)
                return

    def install_watch(self, setup, game, number, count):
        """How far an install is. The launcher does not say while it works, but it writes the game straight into
        its folder: the room lost on that disk, against the size the server gives, is a fair estimate
        (other programs writing on the same disk at that moment blur it)."""
        try:
            archives = http_json('%s/api/Games/%s' % (setup['server_url'], game['id']), token=setup['token']['access_token'], timeout=15).get('archives') or []
            size = int(sorted(archives, key=lambda a: a.get('createdOn') or '')[-1].get('uncompressedSize') or 0)
            folder = self.games_dirs()[0]
            free = shutil.disk_usage(folder).free
        except Exception:
            size, folder, free = 0, None, 0
        watch = {'told': 0, 'at': time.time()}

        def tick():
            percent = -1
            if size > 0:
                percent = int(max(0, min(99, 100 * (free - shutil.disk_usage(folder).free) / size)))
                self.progress = int(100 * (number - 1 + percent / 100) / count)
                source = (' ' + T['game_from_peer'].format(RELAY.current)) if RELAY.current else ''
                if RELAY.from_file:
                    source = ' ' + T['game_from_zip']
                self.step('games', 'running', T['game_installing_pct'].format(game['name'], number, count, percent) + source)
            # Alanbix hears about it every ten points, and every five minutes at least: a long install is not a silent one
            if percent >= watch['told'] + 10 or time.time() - watch['at'] >= 300:
                if percent >= 0:
                    watch['told'] = percent - percent % 10
                watch['at'] = time.time()
                self.report('games', 'running', '%s (%d/%d)' % (game['name'], number, count) + (' %d %%' % percent if percent >= 0 else ''))
        return tick

    # ---- after the LAN: the boxes the player ticked. Only what the launcher and this script put on the PC
    # goes: the launcher's own folder, and the game folders that carry its mark.
    def work_clean(self):
        choice = self.clean
        try:
            installed = self.launcher_games()   # read first: the launcher's settings name the games folders
            if choice.get('network'):
                self.clean_state = T['undo_running_linux']
                self.undo_network()
                self.step('network', 'skipped', T['undo_done'])   # the step no longer says "ready"
                self.report('network', 'removed')
            if choice.get('games') or choice.get('launcher'):
                self.stop_launcher(lambda: setattr(self, 'clean_state', T['launcher_busy']))
                # The copies kept for the other PCs go first, and sharing stops
                copies = self.copies_dir()
                if copies and os.path.isdir(copies):
                    RELAY.setup((self.setup or {}).get('server_url'), self.report_token, copies)
                    self.share = False
                    RELAY.stop_sharing()
                    count = RELAY.drop_all('cleaning')
                    shutil.rmtree(copies, ignore_errors=True)
                    self.log = self.log + [T['log_copies_removed'].format(count)]
            if choice.get('games'):
                # A launcher that reaches its server uninstalls for good: the server, and Alanbix, hear about it.
                # At home, away from the LAN, the folders are simply deleted.
                online = False
                if os.path.exists(EXE) and os.path.exists(SETTINGS):
                    with open(SETTINGS, encoding='utf-8') as f:
                        found = re.search(r'(?m)^\s*ServerAddress:\s*(\S+)', f.read())
                    if found:
                        server = urllib.parse.urlparse(found.group(1).strip('\'"'))
                        online = bool(server.hostname) and reachable(server.hostname, server.port or 80)
                gone = 0
                for name, path, _, ids in installed:
                    self.clean_state = T['clean_running_game'].format(name)
                    if online:
                        for game_id in ids:
                            self.launcher('Uninstall', '--GameId', game_id)
                    shutil.rmtree(path, ignore_errors=True)
                    if os.path.exists(path):
                        self.log = self.log + [T['log_game_kept'].format(name)]
                    else:
                        gone += 1
                        self.log = self.log + [T['log_game_removed'].format(name)]
                for folder in sorted({g[2] for g in installed}):   # a games folder left empty goes too
                    try:
                        os.rmdir(folder)
                    except OSError:
                        pass
                self.save_installed()   # deleted by the cleaning, not removed by the player: offered as new next time
                self.step('games', 'skipped', T['clean_games_done'].format(gone))
                self.report('games', 'removed')
            if choice.get('launcher') and os.path.exists(EXE):
                self.clean_state = T['clean_running_launcher']
                self.remove_menu_entry()
                self.forget_link(tell=True)   # the session leaves with the launcher: this PC asks again next time
                self.remove_link()
                shutil.rmtree(LAUNCHER_DIR, ignore_errors=True)
                if os.path.exists(LAUNCHER_DIR):
                    raise RuntimeError(LAUNCHER_DIR)
                try:
                    os.rmdir(os.path.dirname(LAUNCHER_DIR))   # .../LANCommander, once nothing else is left in it
                except OSError:
                    pass
                self.log = self.log + [T['log_launcher_removed'].format(LAUNCHER_DIR)]
                self.step('launcher', 'skipped', T['clean_launcher_done'])
                self.report('launcher', 'removed')
            self.clean_result = 'ok'
        except Exception as error:
            self.clean_result = str(error)
        self.installed = [g[0] for g in self.launcher_games()]

    # ------------------------------------------------------------------ what both the window and the terminal need
    def start(self, clean=None, request=None):
        if clean is None:
            self.reset()
            self.request = request
        else:
            self.clean_result, self.clean_state, self.clean = None, '', clean
        threading.Thread(target=self.work, daemon=True).start()

    def clean_choices(self):
        """One box for each thing this script can take back; the games unticked, because deleting them also
        deletes what a game keeps in its own folder."""
        choices = []
        if os.path.exists(self.state_file):
            choices.append(('network', T['clean_network_linux'], True))
        if os.path.exists(EXE):
            choices.append(('launcher', T['clean_launcher_linux'], True))
        if self.installed:
            choices.append(('games', T['clean_games'].format(', '.join(self.installed)), False))
        return choices

    def plan_lines(self):
        plan = self.plan
        lines = [T['net_plan_card'].format(plan['lan_label'])]
        if plan['static']:
            lines.append(T['net_plan_dhcp'].format(plan['static']))
        if plan['ufw']:
            lines.append(T['net_plan_ufw'].format(plan['ufw']) + '. ' + T['net_plan_root'])
        if plan['firewalld']:
            lines.append(T['net_plan_firewalld'].format(plan['firewalld']) + '. ' + T['net_plan_root'])
        return lines

    def default_games_dir(self):
        return os.path.join(os.path.expanduser('~'), T['games_folder'])

    def details(self):
        lines = ['• ' + line for line in self.log]
        if ARGS.simulation and lines:
            lines.insert(0, T['details_simulation'])
        return '\n'.join(lines)


# ====================================================================== the terminal
def run_terminal(app):
    print('ALANBIX Pilote - ' + T['subtitle'])
    print(T['term_hint'] + '\n')
    marks = {'running': '..', 'done': 'OK', 'failed': '!!', 'skipped': '--'}
    shown = {}

    def answer(question):
        """What the player types; nothing when no keyboard is behind this terminal (the defaults then apply)."""
        try:
            return input(question).strip()
        except EOFError:
            return ''

    def follow(until):
        last = 0
        while True:
            over = until()   # read first: what changed just before the end is still printed
            for name in STEPS:
                current = app.steps.get(name)
                # a percentage moves all the time: one line every few seconds is enough
                if current and current != shown.get(name) and (over or current[0] != shown.get(name, ('',))[0] or time.time() - last > 4):
                    shown[name] = current
                    last = time.time()
                    print('[%s] %s : %s' % (marks.get(current[0], '  '), T['step_' + name], current[1]))
            if app.approval and app.approval is not shown.get('approval'):
                shown['approval'] = app.approval
                print('\n' + T['approve_terminal'])
                print('  ' + app.approval['url'])
                print(T['approve_word'].format(app.approval['word']) + '\n')
            if app.ask == 'network':
                app.ask = None
                print('\n' + T['net_plan_title'])
                for line in app.plan_lines():
                    print('  - ' + line)
                others = app.plan['others']
                keep = []
                if others:
                    print('  - ' + T['net_plan_cards'])
                    for number, other in enumerate(others, 1):
                        print('      %d. %s' % (number, other['label']))
                    keep = answer(T['term_keep']).split()
                print(T['net_plan_undo'])
                app.disable = [o['name'] for n, o in enumerate(others, 1) if str(n) not in keep]
                app.answer = 'skip' if answer(T['term_apply']).lower() in ('n', 'no', 'non') else 'apply'
                print()
            if app.ask == 'confirm':
                app.ask = None
                confirm = app.confirm
                if confirm['kind'] == 'install':
                    print('\n' + T['req_install_text'].format(', '.join(confirm['names'])))
                    app.confirm_answer = 'cancel' if answer(T['term_install']).lower() in ('n', 'no', 'non') else 'go'
                else:
                    print('\n' + T['free_title'])
                    print('  ' + (T['free_text'] if confirm['games'] else T['free_none']))
                    for number, game in enumerate(confirm['games'], 1):
                        print('  %d. %s' % (number, game['label']))
                    for line in (confirm['disk'], T['free_note'] if confirm['games'] else ''):
                        if line:
                            print('  ' + line)
                    numbers = answer(T['term_free']).split() if confirm['games'] else []
                    ticked = [g['path'] for n, g in enumerate(confirm['games'], 1) if str(n) in numbers]
                    app.confirm_answer = ticked or 'cancel'
                print()
            if app.ask == 'folder':
                app.ask = None
                default = app.default_games_dir()
                print('\n' + T['folder_question'])
                app.games_dir = os.path.abspath(os.path.expanduser(answer(T['term_folder'].format(default)) or default))
                if not app.zips_dir:
                    picked = answer(T['term_zips'])
                    app.zips_dir = os.path.abspath(os.path.expanduser(picked)) if picked else None
            if over:
                return
            time.sleep(0.2)

    app.start(request=app.request)
    follow(lambda: app.finished)
    if app.offered:
        print('\n' + T['offer_text'].format(', '.join(g['name'] for g in app.offered)))
    while True:
        choices = app.clean_choices()
        wanted = set(ARGS.cleanup.split('|')) if ARGS.cleanup else None
        ARGS.cleanup = ''
        if wanted is None:
            if not choices:
                break
            print('\n' + T['clean_title'])
            for number, (_, text, _) in enumerate(choices, 1):
                print('  %d. %s' % (number, text))
            print('  ' + T['clean_note'])
            numbers = answer(T['term_clean']).split()
            wanted = {key for number, (key, _, _) in enumerate(choices, 1) if str(number) in numbers}
        wanted &= {key for key, _, _ in choices}
        if not wanted:
            break
        app.start(clean={key: True for key in wanted})
        follow(lambda: app.clean_result)
        print(T['clean_done'] if app.clean_result == 'ok' else T['clean_failed'].format(app.clean_result))
        app.clean = None
    if app.log:
        print('\n' + app.details())
    return 0 if app.finished == 'ok' else 1


# ====================================================================== the window (GTK 3)
CSS = b"""
window.pilote { background-color: #0E1220; }
.pilote label { color: #E8EBF5; }
.pilote headerbar { background-image: none; background-color: #0E1220; border: none; box-shadow: none; min-height: 36px; }
.pilote .card { background-color: #161B2C; border: 1px solid #242B42; border-radius: 13px; padding: 6px 16px; }
.pilote .panel { background-color: #161B2C; border: 1px solid #5B7CFF; border-radius: 13px; padding: 13px 16px; }
.pilote .details { background-color: #12172A; border: 1px solid #242B42; border-radius: 10px; padding: 9px 12px; }
.pilote .details label, .pilote .panel-text { color: #C3C9DB; font-size: 12.5px; }
.pilote .muted, .pilote .panel .muted { color: #8D95AE; font-size: 12px; }
.pilote .panel-title, .pilote .step-title { font-size: 14px; font-weight: 600; color: #F3F5FB; }
.pilote .step-title.pending { color: #8D95AE; }
.pilote .step-detail { color: #8D95AE; font-size: 12.5px; }
.pilote .step-detail.bad { color: #EF4444; }
.pilote .logo { background-image: linear-gradient(135deg, #5B7CFF, #8A5BFF); border-radius: 12px; color: #FFFFFF; font-weight: 800; font-size: 24px; }
.pilote .mark { border: 2px solid #3A4262; border-radius: 12px; font-size: 11px; font-weight: 800; color: #8D95AE; }
.pilote .mark.running { border-color: #5B7CFF; color: #5B7CFF; }
.pilote .mark.running.dim { color: rgba(91, 124, 255, 0.45); }
.pilote .mark.done { background-color: #10B981; border-color: #10B981; color: #FFFFFF; }
.pilote .mark.failed { background-color: #EF4444; border-color: #EF4444; color: #FFFFFF; }
.pilote button { background-image: none; background-color: #1C2236; color: #E8EBF5; border: 1px solid #2B3350; border-radius: 9px;
         padding: 7px 16px; font-weight: 600; box-shadow: none; text-shadow: none; -gtk-icon-shadow: none; }
.pilote button label { color: #E8EBF5; font-size: 13px; }
.pilote button:hover { opacity: 0.86; }
.pilote button.primary { background-color: #4C6FFF; border-color: #4C6FFF; }
.pilote button.primary label { color: #FFFFFF; }
.pilote button.link { background-color: transparent; border: none; padding: 0; }
.pilote button.link label { color: #7C97FF; font-size: 12px; font-weight: 600; }
.pilote headerbar button { background-color: transparent; border: none; border-radius: 6px; padding: 4px; min-width: 22px; min-height: 22px; }
.pilote headerbar button:hover { background-color: #1C2236; opacity: 1; }
.pilote checkbutton label { color: #C3C9DB; font-size: 12.5px; }
.pilote checkbutton check { background-image: none; background-color: #0E1220; border: 1px solid #4A5375; border-radius: 4px; min-width: 16px; min-height: 16px;
                    padding: 0; margin-right: 6px; color: #FFFFFF; }
.pilote checkbutton check:checked { background-color: #4C6FFF; border-color: #4C6FFF; }
.pilote .word { color: #F3F5FB; font-size: 26px; font-weight: 800; letter-spacing: 6px; }
.pilote progressbar trough { background-image: none; background-color: #1D2439; border: none; border-radius: 3px; min-height: 5px; }
.pilote progressbar progress { background-image: none; background-color: #5B7CFF; border: none; border-radius: 3px; min-height: 5px; }
.pilote progressbar.ok progress { background-color: #10B981; }
.pilote scrolledwindow, .pilote scrolledwindow viewport { background-color: transparent; border: none; }
.pilote scrollbar { background-color: transparent; border: none; }
.pilote scrollbar slider { background-color: #3A4262; border-radius: 4px; min-width: 6px; }
"""


def run_window(app):
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gdk, GLib, Gtk

    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    ui = {'tick': 0, 'captured': False, 'cleanup': 0, 'settle': 0, 'errors': 0, 'close_ok': False}

    def label(text='', css=None, width=48):
        widget = Gtk.Label(label=text, xalign=0)
        widget.set_line_wrap(True)
        widget.set_max_width_chars(width)
        for name in (css or '').split():
            widget.get_style_context().add_class(name)
        return widget

    def button(text, css=None, action=None):
        widget = Gtk.Button(label=text)
        for name in (css or '').split():
            widget.get_style_context().add_class(name)
        if action:
            widget.connect('clicked', lambda _: action())
        return widget

    def box(vertical=True, spacing=0, css=None, **margins):
        widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=spacing)
        for name in (css or '').split():
            widget.get_style_context().add_class(name)
        for side, value in margins.items():
            getattr(widget, 'set_margin_' + side)(value)
        return widget

    def tick_box(text, key, on):
        widget = Gtk.CheckButton()
        widget.add(label(text, width=44))
        widget.set_active(on)
        widget.key = key
        return widget

    window = Gtk.Window(title='Alanbix Pilote')
    window.get_style_context().add_class('pilote')   # the styles above stop at this window: a folder dialog keeps the desktop's own
    window.set_resizable(False)
    window.set_position(Gtk.WindowPosition.CENTER)
    window.connect('destroy', lambda _: RELAY.stop_sharing(wait=True))   # Alanbix hears at once that this PC no longer serves its copies
    window.connect('destroy', Gtk.main_quit)
    root = box(spacing=0, top=24, bottom=22, start=26, end=26)
    root.set_size_request(418, -1)
    display = Gdk.Display.get_default()
    screen = (display.get_primary_monitor() or display.get_monitor(0)).get_workarea()
    scroll = Gtk.ScrolledWindow()   # on a small screen the window stops at the screen's height and its content scrolls
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.set_propagate_natural_height(True)
    scroll.set_max_content_height(max(300, screen.height - 40))   # the title bar takes the rest
    scroll.add(root)
    window.add(scroll)

    # ---- header (drawn with styles only: the drawing library of GTK for Python is not on every desktop)
    header = box(vertical=False, spacing=13)
    logo = Gtk.Label(label='^')
    logo.get_style_context().add_class('logo')
    logo.set_size_request(40, 40)
    header.pack_start(logo, False, False, 0)
    names = box()
    names.set_valign(Gtk.Align.CENTER)
    title = Gtk.Label(xalign=0)
    title.set_markup('<span foreground="#7C97FF" weight="bold" size="14500">ALANBIX</span><span foreground="#F3F5FB" weight="bold" size="14500"> Pilote</span>')
    names.pack_start(title, False, False, 0)
    names.pack_start(label(T['subtitle'], 'muted'), False, False, 0)
    header.pack_start(names, False, False, 0)
    root.pack_start(header, False, False, 0)

    # ---- one row per step: a round mark, a title, a line of detail
    rows = {}

    SIGNS = {'running': chr(0x25CF), 'done': chr(0x2713), 'failed': chr(0x2715), 'skipped': chr(0x2013)}

    card = box(css='card')
    card.set_margin_top(20)
    for name in STEPS:
        row = box(vertical=False, spacing=13, top=10, bottom=10)
        mark = Gtk.Label()
        mark.get_style_context().add_class('mark')
        mark.set_size_request(24, 24)
        mark.set_valign(Gtk.Align.START)
        texts = box(spacing=2)
        step_title, step_detail = label(T['step_' + name], 'step-title', 42), label(T['waiting'], 'step-detail', 42)
        texts.pack_start(step_title, False, False, 0)
        texts.pack_start(step_detail, False, False, 0)
        row.pack_start(mark, False, False, 0)
        row.pack_start(texts, True, True, 0)
        card.pack_start(row, False, False, 0)
        rows[name] = (mark, step_title, step_detail)
    root.pack_start(card, False, False, 0)

    bar = Gtk.ProgressBar()
    bar.set_margin_top(16)
    bar.set_pulse_step(0.06)
    root.pack_start(bar, False, False, 0)

    # ---- the network agreement
    net_panel = box(css='panel', spacing=7)
    net_panel.set_margin_top(16)
    net_lines, net_cards_label, net_cards = label('', 'panel-text'), label('• ' + T['net_plan_cards'], 'panel-text'), box()
    net_cards.set_margin_start(10)
    net_buttons = box(vertical=False, spacing=8)
    net_buttons.set_halign(Gtk.Align.END)

    def answer_network(answer):
        app.disable = [child.key for child in net_cards.get_children() if child.get_active()]
        net_panel.hide()
        app.answer = answer   # the work waits for the answer: it comes last

    net_buttons.pack_start(button(T['btn_skip'], action=lambda: answer_network('skip')), False, False, 0)
    net_buttons.pack_start(button(T['btn_apply'], 'primary', lambda: answer_network('apply')), False, False, 0)
    for widget in (label(T['net_plan_title'], 'panel-title'), net_lines, net_cards_label, net_cards, label(T['net_plan_undo'], 'muted'), net_buttons):
        net_panel.pack_start(widget, False, False, 0)
    root.pack_start(net_panel, False, False, 0)

    # ---- the cleaning after the LAN
    clean_panel = box(css='panel', spacing=7)
    clean_panel.set_margin_top(16)
    clean_boxes = box()
    clean_buttons = box(vertical=False, spacing=8)
    clean_buttons.set_halign(Gtk.Align.END)

    def start_clean():
        ticked = {child.key: True for child in clean_boxes.get_children() if child.get_active()}
        clean_panel.hide()
        if ticked:
            app.start(clean=ticked)

    clean_buttons.pack_start(button(T['btn_cancel'], action=clean_panel.hide), False, False, 0)
    clean_buttons.pack_start(button(T['btn_clean_go'], 'primary', start_clean), False, False, 0)
    for widget in (label(T['clean_title'], 'panel-title'), clean_boxes, label(T['clean_note'], 'muted'), clean_buttons):
        clean_panel.pack_start(widget, False, False, 0)
    root.pack_start(clean_panel, False, False, 0)

    def show_clean_panel():
        for child in clean_boxes.get_children():
            clean_boxes.remove(child)
        for key, text, on in app.clean_choices():
            clean_boxes.pack_start(tick_box(text, key, on), False, False, 3)
        clean_panel.show_all()

    # ---- the player's agreement, asked on their page when this PC holds no valid code
    code_panel = box(spacing=8, css='panel')
    code_panel.set_margin_top(16)
    word_label = label('', 'word')
    word_label.set_xalign(0.5)
    page_buttons = box(vertical=False, spacing=8)
    page_buttons.set_halign(Gtk.Align.END)
    page_buttons.pack_start(button(T['btn_open_page'], action=app.open_page), False, False, 0)
    for widget in (label(T['approve_title'], 'panel-title'), label(T['approve_text'], 'panel-text', 44), word_label, page_buttons):
        code_panel.pack_start(widget, False, False, 0)
    root.pack_start(code_panel, False, False, 0)

    # ---- what a link (or a button of this window) asks, shown for the player's yes: one game to install, or the
    # installed games to tick for removal. Nothing is done before the answer.
    req_panel = box(css='panel', spacing=7)
    req_panel.set_margin_top(16)
    req_title, req_text, req_boxes, req_note = label('', 'panel-title'), label('', 'panel-text', 44), box(), label('', 'muted')
    req_buttons = box(vertical=False, spacing=8)
    req_buttons.set_halign(Gtk.Align.END)

    def answer_request(go):
        ticked = [child.key for child in req_boxes.get_children() if child.get_active()]
        req_panel.hide()
        app.confirm_answer = 'cancel' if not go else 'go' if app.confirm['kind'] == 'install' else ticked or 'cancel'

    req_go = button('', 'primary', lambda: answer_request(True))
    req_buttons.pack_start(button(T['btn_cancel'], action=lambda: answer_request(False)), False, False, 0)
    req_buttons.pack_start(req_go, False, False, 0)
    for widget in (req_title, req_text, req_boxes, req_note, req_buttons):
        req_panel.pack_start(widget, False, False, 0)
    root.pack_start(req_panel, False, False, 0)

    def show_front():
        # Asked from a browser, the window must come out from behind it. A plain present() is refused by the
        # focus-stealing guard of window managers (seen on XFCE): on X11 it gets the server's time, which counts
        # as fresh, and it stays above for a moment, longer than the browser's own refocus.
        window.deiconify()
        window.set_keep_above(True)
        try:
            gi.require_version('GdkX11', '3.0')
            from gi.repository import GdkX11
            window.present_with_time(GdkX11.x11_get_server_time(window.get_window()))
        except (ImportError, ValueError, TypeError):
            window.present()
        GLib.timeout_add(2000, lambda: window.set_keep_above(False) or False)

    def show_request_panel():
        confirm = app.confirm
        for child in req_boxes.get_children():
            req_boxes.remove(child)
        if confirm['kind'] == 'install':
            req_title.set_text(T['req_install_title'])
            req_text.set_text(T['req_install_text'].format(', '.join(confirm['names'])))
            req_note.set_text('')
            req_go.set_label(T['btn_install'])
        else:
            req_title.set_text(T['free_title'])
            req_text.set_text(T['free_text'] if confirm['games'] else T['free_none'])
            for game in confirm['games']:
                req_boxes.pack_start(tick_box(game['label'], game['path'], game.get('ticked', False)), False, False, 3)
            req_note.set_text('\n'.join(line for line in (confirm['disk'], T['free_note'] if confirm['games'] else '') if line))
            req_go.set_label(T['btn_uninstall'])
        req_panel.show_all()
        set_visible(req_note, bool(req_note.get_text()))
        set_visible(req_go, confirm['kind'] == 'install' or bool(confirm['games']))
        show_front()

    # ---- the games of their tournaments the player removed: offered, never installed by themselves
    offer_panel = box(css='card', spacing=8)
    offer_panel.set_margin_top(16)
    offer_text = label('', 'panel-text', 44)
    offer_text.set_margin_top(8)
    offer_buttons = box(vertical=False, spacing=8, bottom=8)
    offer_buttons.set_halign(Gtk.Align.END)
    offer_buttons.pack_start(button(T['btn_offer'], action=lambda: app.start(request={
        'kind': 'install', 'ids': [str(g['id']).lower() for g in app.offered], 'confirmed': True})), False, False, 0)
    offer_panel.pack_start(offer_text, False, False, 0)
    offer_panel.pack_start(offer_buttons, False, False, 0)
    root.pack_start(offer_panel, False, False, 0)

    # ---- the zips the player already has: offered while games are still to be installed
    def pick_zips():
        chooser = Gtk.FileChooserDialog(title=T['zips_question'], transient_for=window, action=Gtk.FileChooserAction.SELECT_FOLDER)
        chooser.add_buttons(T['btn_cancel'], Gtk.ResponseType.CANCEL, T['btn_choose'], Gtk.ResponseType.ACCEPT)
        size = (min(900, screen.width - 80), min(560, screen.height - 140))
        chooser.connect('map', lambda dialog: dialog.resize(*size))
        chooser.set_current_folder(app.zips_dir or os.path.expanduser('~'))
        if chooser.run() == Gtk.ResponseType.ACCEPT:
            app.zips_dir = chooser.get_filename()
        chooser.destroy()

    zips_panel = box(css='card', spacing=8)
    zips_panel.set_margin_top(16)
    zips_text = label('', 'panel-text', 44)
    zips_text.set_margin_top(8)
    zips_buttons = box(vertical=False, spacing=8, bottom=8)
    zips_buttons.set_halign(Gtk.Align.END)
    zips_buttons.pack_start(button(T['btn_zips'], action=pick_zips), False, False, 0)
    zips_panel.pack_start(zips_text, False, False, 0)
    zips_panel.pack_start(zips_buttons, False, False, 0)
    root.pack_start(zips_panel, False, False, 0)

    # ---- "Share my games with the LAN": the relay serves the copies while this window is open, from the LAN's own
    # network (the network step opened the firewall to it; without that step, nothing could reach the PC)
    share_panel = box(css='card', spacing=3)
    share_panel.set_margin_top(16)
    share_box = Gtk.CheckButton()
    share_box.add(label(T['share_box'], 'step-title', 44))
    share_box.set_active(app.share)
    share_box.set_margin_top(8)
    share_note = label('', 'muted', 46)
    share_note.set_margin_start(28)
    share_note.set_margin_bottom(8)

    def toggle_share(widget):
        if widget.get_active() != app.share:
            app.switch_sharing(widget.get_active())
            ui['tick'] = 0   # the next refresh looks again at once

    share_box.connect('toggled', toggle_share)
    keep_open = label(T['share_keep_open'], 'panel-text', 46)
    keep_open.set_margin_start(28)
    keep_open.set_margin_bottom(8)
    share_panel.pack_start(share_box, False, False, 0)
    share_panel.pack_start(share_note, False, False, 0)
    share_panel.pack_start(keep_open, False, False, 0)
    root.pack_start(share_panel, False, False, 0)

    # ---- closing stops the sharing: said first, with Minimise as the answer by default
    close_panel = box(css='card', spacing=8)
    close_panel.set_margin_top(16)
    close_text = label('', 'panel-text', 44)
    close_text.set_margin_top(8)
    close_buttons = box(vertical=False, spacing=8, bottom=8)
    close_buttons.set_halign(Gtk.Align.END)

    def minimise():
        close_panel.hide()
        window.iconify()

    def close_anyway():
        ui['close_ok'] = True
        window.close()

    close_minimise = button(T['btn_minimize'], 'primary', minimise)
    close_buttons.pack_start(button(T['btn_close'], action=close_anyway), False, False, 0)
    close_buttons.pack_start(close_minimise, False, False, 0)
    close_panel.pack_start(close_text, False, False, 0)
    close_panel.pack_start(close_buttons, False, False, 0)
    root.pack_start(close_panel, False, False, 0)

    def on_close(*_):
        # Said once: a second close goes through (a logout that asks politely is never held back), and so does a
        # window that shares nothing
        if ui['close_ok'] or close_panel.get_visible() or not RELAY.share_url or not ui.get('copies'):
            return False
        close_text.set_text(T['close_share'].format(ui['copies']))
        close_panel.show_all()
        keep_open.hide()
        window.deiconify()
        window.present()
        close_minimise.grab_focus()
        return True   # the window stays

    window.connect('delete-event', on_close)

    def update_sharing():
        if not app.relay_set:
            return
        # Every two minutes Alanbix hears from this PC, and answers whether the organisers still let the PCs share
        # and whether the player is in a match; every thirty seconds during a match, to share again soon after it
        if ui['tick'] % 800 == 400 or (RELAY.paused and ui['tick'] % 200 == 100):
            RELAY.send_state()
        if not RELAY.allowed:
            # The organisers turned game sharing between PCs off (before this window opened, or since): nothing
            # offered, nothing served, and the copies kept for the others give their room back (the box is hidden)
            if RELAY.share_url:
                RELAY.stop_sharing()
                RELAY.drop_all('freed')
                ui['copies'] = 0
            set_visible(share_panel, False)
            return
        if ui['tick'] % 20 == 1:
            ui['share_ok'], ui['copies'] = bool(ARGS.share_on) or app.share_allowed(), len(RELAY.games())
            ui['copies_size'] = RELAY.copies_size() if ui['copies'] else 0
            # The card that leads to the LAN's server, looked at again as cables come and go: on Wi-Fi, this PC
            # takes the games of the others but does not share its own
            ui['ip'] = ARGS.share_on or RELAY.lan_address(urllib.parse.urlparse(app.setup['server_url']).hostname)
            ui['wifi'] = not ARGS.share_on and bool(ui['ip']) and RELAY.wireless(ui['ip'])
        serve = app.share and ui.get('share_ok') and not ui.get('wifi') and ui.get('ip')
        if serve and not RELAY.share_url:
            RELAY.start_sharing('http://%s:%d' % (ui['ip'], RELAY.SHARE_PORT), ARGS.share_on or '0.0.0.0')
        elif not serve and RELAY.share_url:
            RELAY.stop_sharing()
        set_visible(share_panel, True)
        if share_box.get_active() != app.share:
            share_box.set_active(app.share)
        if not ui.get('share_ok'):
            note = T['share_needs_network']
        elif ui.get('wifi'):
            note = T['share_wifi']
        elif RELAY.share_url and RELAY.paused:
            note = T['share_paused']
        elif RELAY.share_url:
            note = T['share_on'].format(ui.get('copies', 0), size_text(ui.get('copies_size', 0)), RELAY.sent, RELAY.sending)
        else:
            note = T['share_off']
        if share_note.get_text() != note:
            share_note.set_text(note)
        # Once the games are ready, the moment players close the window: it serves the others as long as it stays open
        set_visible(keep_open, app.finished == 'ok' and bool(RELAY.share_url) and not RELAY.paused
                    and bool(ui.get('copies')) and not close_panel.get_visible())

    footer = label(T['footer'], 'muted')
    footer.set_margin_top(14)
    root.pack_start(footer, False, False, 0)

    links = box(vertical=False, spacing=18)
    links.set_margin_top(10)
    free_link = button(T['btn_free_space'], 'link', lambda: app.start(request={'kind': 'free-space'}))
    links.pack_start(free_link, False, False, 0)
    clean_link = button(T['btn_clean'], 'link', show_clean_panel)
    details_text = label('', width=50)
    details_panel = box(css='details')
    details_panel.set_margin_top(10)
    scroller = Gtk.ScrolledWindow()
    scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroller.set_max_content_height(150)
    scroller.set_propagate_natural_height(True)
    scroller.add(details_text)
    details_panel.pack_start(scroller, False, False, 0)

    def toggle_details():
        if details_panel.get_visible():
            details_panel.hide()
            details_link.set_label(T['btn_details'])
        else:
            details_panel.show_all()
            details_link.set_label(T['btn_details_hide'])

    details_link = button(T['btn_details'], 'link', toggle_details)
    links.pack_start(clean_link, False, False, 0)
    links.pack_start(details_link, False, False, 0)
    root.pack_start(links, False, False, 0)
    root.pack_start(details_panel, False, False, 0)

    def retry():
        footer.set_text(T['footer'])
        app.start(request=app.request)   # the same request again, if it was one

    def open_launcher():
        open_launcher_window()
        # While this PC shares its games, the window steps aside instead of closing (closing would stop the sharing)
        if RELAY.share_url and ui.get('copies'):
            window.iconify()
        else:
            window.destroy()

    buttons = box(vertical=False, spacing=8)
    buttons.set_margin_top(18)
    buttons.set_halign(Gtk.Align.END)
    retry_button, open_button = button(T['btn_retry'], action=retry), button(T['btn_open'], 'primary', open_launcher)
    for widget in (retry_button, open_button, button(T['btn_close'], action=window.close)):
        buttons.pack_start(widget, False, False, 0)
    root.pack_start(buttons, False, False, 0)

    def save_picture(path):
        surface = window.get_window()
        Gdk.pixbuf_get_from_window(surface, 0, 0, surface.get_width(), surface.get_height()).savev(path, 'png', [], [])

    def set_visible(widget, visible):
        if visible != widget.get_visible():
            widget.show_all() if visible else widget.hide()

    def tick():
        ui['tick'] += 1
        update_sharing()
        # Started again while this window is open (a second link, the file run twice): the other run handed its
        # request over and left. This window comes to the front and takes the request once the work in hand is over.
        try:
            other, _ = app.listener.accept() if app.listener else (None, None)
        except OSError:
            other = None
        if other:
            try:
                other.settimeout(2)
                asked = to_request(other.recv(500).decode('utf-8', 'replace'))
            except OSError:
                asked = None
            other.close()
            show_front()
            if asked:
                ui['waiting'] = asked
        if ui.get('waiting') and app.finished and not app.clean and not clean_panel.get_visible():
            asked, ui['waiting'] = ui['waiting'], None
            footer.set_text(T['footer'])
            app.start(request=asked)
            return True
        if app.ask == 'confirm':
            app.ask = None
            show_request_panel()

        # The window grows with its panels: it moves up rather than let its buttons slip below the screen
        frame = window.get_window().get_frame_extents()   # the window with its title bar
        below = frame.y + frame.height - (screen.y + screen.height)
        if below > 0 and frame.y > screen.y:
            window.move(frame.x, max(screen.y, frame.y - below))
        for name, (mark, step_title, step_detail) in rows.items():
            state, detail = app.steps.get(name, ('pending', T['waiting']))
            if step_detail.get_text() != detail:
                step_detail.set_text(detail)
            for css, on in ((step_title, state == 'pending'), (step_detail, state == 'failed')):
                context = css.get_style_context()
                (context.add_class if on else context.remove_class)('pending' if css is step_title else 'bad')
            if mark.get_text() != SIGNS.get(state, ''):
                mark.set_text(SIGNS.get(state, ''))
            context = mark.get_style_context()
            for css in ('running', 'done', 'failed', 'skipped'):
                (context.add_class if css == state else context.remove_class)(css)
            (context.add_class if state == 'running' and ui['tick'] // 4 % 2 else context.remove_class)('dim')   # a slow pulse while it works

        if app.ask == 'network':
            # The player reads what would change before anything is touched
            app.ask = None
            net_lines.set_text('\n'.join('• ' + line for line in app.plan_lines()))
            for child in net_cards.get_children():
                net_cards.remove(child)
            # One box per other connection, ticked: the player unticks the ones to keep (a VPN for work)
            for other in app.plan['others']:
                net_cards.pack_start(tick_box(other['label'], other['name'], other['name'] not in app.keep), False, False, 3)
            net_panel.show_all()
            set_visible(net_cards_label, bool(app.plan['others']))
            if ARGS.capture_panel:
                GLib.timeout_add(400, lambda: (save_picture(ARGS.capture_panel), answer_network('apply')) and False)

        if app.ask == 'folder':
            app.ask = None
            chooser = Gtk.FileChooserDialog(title=T['folder_question'], transient_for=window, action=Gtk.FileChooserAction.SELECT_FOLDER)
            chooser.add_buttons(T['btn_cancel'], Gtk.ResponseType.CANCEL, T['btn_choose'], Gtk.ResponseType.ACCEPT)
            # GTK gives this dialog a size of its own (1096 x 822 on a PC that never opened one), whatever the
            # default size asked: on a 1366 x 768 screen its buttons were below the screen. Resized as it shows.
            size = (min(900, screen.width - 80), min(560, screen.height - 140))
            chooser.connect('map', lambda dialog: dialog.resize(*size))
            chooser.set_current_folder(os.path.expanduser('~'))
            picked = chooser.get_filename() if chooser.run() == Gtk.ResponseType.ACCEPT else None
            chooser.destroy()
            # No answer, or the home folder itself: a folder of its own in it
            home = os.path.realpath(os.path.expanduser('~'))
            app.games_dir = picked if picked and os.path.realpath(picked) != home else app.default_games_dir()

        # The bar: a share when the work knows it, a sliding block while it only knows it is busy
        context = bar.get_style_context()
        if app.finished and not app.clean:
            bar.set_fraction(1 if app.finished == 'ok' else 0)
            context.add_class('ok')
        elif app.progress >= 0 and not app.clean:
            context.remove_class('ok')
            bar.set_fraction(app.progress / 100)
        else:
            context.remove_class('ok')
            bar.pulse()

        # What was changed on this PC is on offer as soon as there is something to tell
        set_visible(details_link, bool(app.log))
        if not app.log:
            details_panel.hide()
        elif details_panel.get_visible() and details_text.get_text() != app.details():
            details_text.set_text(app.details())

        # The cleaning after the LAN: where it is, then how it ended
        if app.clean:
            if not app.clean_result:
                if app.clean_state:
                    footer.set_text(app.clean_state)
            else:
                footer.set_text(T['clean_done'] if app.clean_result == 'ok' else T['clean_failed'].format(app.clean_result))
                app.clean = None

        busy = bool(app.clean)
        done = bool(app.finished)
        set_visible(open_button, done and app.finished == 'ok' and os.path.exists(EXE) and not busy)
        set_visible(retry_button, done and app.finished == 'failed' and not busy)
        if app.approval:
            word_label.set_text(app.approval['word'])
        set_visible(code_panel, bool(app.approval) and not done)
        # Once the work is over, the cleaning is on offer whenever something of the LAN is left on this PC
        set_visible(clean_link, done and not busy and not clean_panel.get_visible() and bool(app.clean_choices()))
        # and room to free whenever games of the launcher are on it
        set_visible(free_link, done and not busy and not clean_panel.get_visible() and bool(app.installed or ui.get('copies')))
        if app.offered:
            offer_text.set_text(T['offer_text'].format(', '.join(g['name'] for g in app.offered)))
        set_visible(offer_panel, done and not busy and bool(app.offered))
        zips_text.set_text(T['zips_chosen'].format(app.zips_dir) if app.zips_dir else T['zips_offer'])
        set_visible(zips_panel, not app.finished and not app.clean and (app.request or {}).get('kind') != 'free-space')
        if not done or busy:
            return True
        if ARGS.cleanup and ui['cleanup'] < 2:
            ui['cleanup'] += 1
            if ui['cleanup'] == 1:
                show_clean_panel()
                for child in clean_boxes.get_children():
                    child.set_active(child.key in ARGS.cleanup.split('|'))
            else:   # one tick later, so that the picture shows the window as the player sees it
                if ARGS.capture:
                    save_picture(ARGS.capture + '.cleanup.png')
                start_clean()
            return True
        if ARGS.capture and not ui['captured']:
            if ARGS.show_details and app.log and not details_panel.get_visible():
                toggle_details()
                return True   # the next ticks fill the detail, then take the picture
            ui['settle'] += 1
            if ui['settle'] > 3:   # a few ticks for the window to settle
                ui['captured'] = True
                save_picture(ARGS.capture)
                if app.log:
                    with open(ARGS.capture + '.network.txt', 'w', encoding='utf-8') as f:
                        f.write('\n'.join(app.log) + '\n')
                window.destroy()
        return True

    window.show_all()
    for widget in (net_panel, clean_panel, code_panel, details_panel, details_link, clean_link, retry_button, open_button,
                   req_panel, offer_panel, zips_panel, free_link, share_panel, close_panel):
        widget.hide()

    def safe_tick():
        # A refresh that raises would end the timer: the window would stay on screen and never move again
        try:
            return tick()
        except Exception:
            if ui['errors'] < 20:
                ui['errors'] += 1
                traceback.print_exc()
            return True

    GLib.timeout_add(150, safe_tick)
    app.start(request=app.request)
    Gtk.main()
    return 0 if app.finished == 'ok' else 1


def main():
    app = Pilote()
    if ARGS.link is not None:
        app.request = to_request(ARGS.link)
        if not app.request:
            return 0   # a link that is not one of the two: nothing at all
    app.listener = claim_window(ARGS.link)
    if not app.listener:
        return 0   # the open window takes it from here
    if not ARGS.terminal and (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        try:
            import gi
            gi.require_version('Gtk', '3.0')
            from gi.repository import Gtk
            if Gtk.init_check(sys.argv)[0]:
                app.windowed = True
                return run_window(app)
        except (ImportError, ValueError):
            pass
    return run_terminal(app)


if __name__ == '__main__':
    sys.exit(main())
