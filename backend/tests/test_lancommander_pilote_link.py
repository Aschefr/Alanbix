"""The alanbix-pilote:// links: Alanbix Pilote declares them on the player's PC and says so, the "My games" page
then offers buttons that open it; what such a run is given; the only links the scripts accept."""
import re

from app import models

from test_lancommander import GAME_A, GAME_B, _as, _enable, _player, _tournament, server  # noqa: F401  (server: the fixture)
from test_lancommander_pc_link import _first_setup, _script


def test_pilote_says_it_declared_its_links_and_the_page_knows(client, db_session, server):
    _enable(client)
    player, first = _first_setup(client, db_session)
    _as(player)
    assert client.get("/lancommander/me").json()["pilote_link"] is False

    _script()
    said = {"token": first["report_token"], "declared": True}
    assert client.post("/lancommander/pilote-link", json=said).status_code == 200
    _as(player)
    assert client.get("/lancommander/me").json()["pilote_link"] is True
    # kept in the database: an Alanbix restart forgets the report token, not the links on the PC
    db_session.expire_all()
    assert db_session.get(models.LanCommanderAccount, player.id).pilote_link is True

    _script()
    assert client.post("/lancommander/pilote-link", json={**said, "token": "someone-else"}).status_code == 404
    assert client.post("/lancommander/pilote-link", json={**said, "declared": False}).status_code == 200
    _as(player)
    assert client.get("/lancommander/me").json()["pilote_link"] is False


def test_the_cleaning_that_forgets_the_pc_takes_the_buttons_away(client, db_session, server):
    _enable(client)
    player, first = _first_setup(client, db_session)
    client.post("/lancommander/pilote-link", json={"token": first["report_token"], "declared": True})
    assert client.post("/lancommander/unlink", json={"link": first["link"]}).status_code == 200
    _as(player)
    assert client.get("/lancommander/me").json()["pilote_link"] is False


def test_pilote_learns_every_game_of_the_lan_and_which_are_over_for_the_player(client, db_session, server):
    _enable(client)
    player = _player(db_session)
    _tournament(db_session, player)                                                              # still to play
    _tournament(db_session, player, game_name="Zeta Racer", lc_id=GAME_B, status="DONE", name="Old cup")   # over
    _tournament(db_session, _player(db_session, "Player2"), game_name="Gamma Golf",
                lc_id="0c000000-0000-4000-8000-00000000000c", name="Other cup")                     # not theirs
    _, setup = _first_setup(client, db_session)
    assert setup["games"] == [{"id": GAME_A, "name": "Alpha Arena"}]
    assert sorted(setup["lan_games"], key=lambda g: g["name"]) == [
        {"id": GAME_A, "name": "Alpha Arena", "finished": False},
        {"id": "0c000000-0000-4000-8000-00000000000c", "name": "Gamma Golf", "finished": False},
        {"id": GAME_B, "name": "Zeta Racer", "finished": True},
    ]


def test_a_run_from_a_link_leaves_the_last_full_run_on_the_page(client, db_session, server):
    _enable(client)
    player, first = _first_setup(client, db_session)
    step = {"token": first["report_token"], "step": "network", "state": "done", "detail": ""}
    client.post("/lancommander/progress", json=step)

    again = client.post("/lancommander/setup", json={"link": first["link"], "purpose": "request"}).json()
    _as(player)
    assert client.get("/lancommander/me").json()["pilote"]["steps"]["network"]["state"] == "done"
    _script()
    # its own token reports, the earlier run's stopped working
    assert client.post("/lancommander/progress", json={**step, "token": again["report_token"], "step": "games"}).status_code == 200
    assert client.post("/lancommander/progress", json=step).status_code == 404
    # a full run starts from a clean slate, as before
    client.post("/lancommander/setup", json={"link": first["link"]})
    _as(player)
    assert client.get("/lancommander/me").json()["pilote"]["steps"] == {}


def _pattern(content, start, end):
    return content.split(start, 1)[1].split(end, 1)[0]


def test_both_scripts_accept_only_an_install_of_one_game_or_free_space(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    origin = {"origin": "http://lan-site.test:41481", "lang": "fr"}
    windows = client.post("/lancommander/pilote", json={"platform": "windows", **origin}).json()["content"]
    linux = client.post("/lancommander/pilote", json={"platform": "linux", **origin}).json()["content"]
    pattern = _pattern(windows, "$LinkPattern = '", "'")
    assert pattern == _pattern(linux, "LINK_PATTERN = r'", "'")
    link = re.compile(pattern, re.IGNORECASE)   # PowerShell's -match ignores case too

    assert link.match(f"alanbix-pilote://install/{GAME_A}").group(1) == GAME_A
    assert link.match(f"ALANBIX-PILOTE://install/{GAME_A.upper()}/")   # what some browsers hand over
    assert link.match("alanbix-pilote://free-space").group(2) == "free-space"
    assert link.match("alanbix-pilote://free-space/")
    for bad in ("alanbix-pilote://uninstall/" + GAME_A, "alanbix-pilote://install/" + GAME_A + "/x",
                "alanbix-pilote://install/not-a-game", "alanbix-pilote://install/" + GAME_A + "\" -Cleanup \"games",
                "alanbix-pilote://free-space?then=format", "alanbix-pilote://clean", "lancommander://game/" + GAME_A,
                " alanbix-pilote://free-space", "alanbix-pilote://free-space\nalanbix-pilote://clean", ""):
        assert not link.match(bad), bad


def test_the_windows_work_keeps_the_link_request_and_names_its_links(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    windows = client.post("/lancommander/pilote", json={"platform": "windows", "origin": "http://lan-site.test:41481", "lang": "fr"}).json()["content"]
    # The work reads the request of a link into $request: a first install of the launcher once took that name for its
    # download, so the run declared no link and took the download for a link to follow (seen in a Windows VM)
    work = [line.strip() for line in windows.splitlines() if re.match(r"\s*\$request\s*=", line)]
    assert work == ["$request = Get-Content -LiteralPath $file -Raw -Encoding UTF8 | ConvertFrom-Json",   # the network part's own
                    "$request = $S.Request"]
    # The browser names it when it asks whether to open the link ("Windows PowerShell" otherwise)
    assert "-Name 'FriendlyAppName' -Value 'Alanbix Pilote'" in windows


def test_the_windows_window_spots_the_block_rules_windows_left_on_powershell(client, db_session, server):
    _enable(client)
    _as(_player(db_session))
    windows = client.post("/lancommander/pilote", json={"platform": "windows", "origin": "http://lan-site.test:41481", "lang": "fr"}).json()["content"]
    # The tests of a function on a firewall rule as the registry keeps it ("|" around it); a broken pattern once
    # made Get-PowerShellBlocks find none, so the window offered sharing that the Block rule stopped (seen in a Windows VM)
    def tests_of(name):
        function = windows[windows.index("function " + name + "("):]
        return [re.compile(p, re.IGNORECASE) for p in re.findall(r"\$rule -match '([^']+)'", function[:function.index("\n}")])]

    tests = tests_of("Get-PowerShellBlocks")
    assert len(tests) == 4

    def blocks(rule):
        return all(test.search("|" + rule + "|") for test in tests)

    powershell = r"App=C:\windows\system32\windowspowershell\v1.0\powershell.exe"
    assert blocks("v2.30|Action=Block|Active=TRUE|Dir=In|Protocol=6|Profile=Public|" + powershell + "|Name=Windows PowerShell")
    assert blocks(r"v2.31|Action=Block|Active=TRUE|Dir=In|App=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe")
    for other in ("v2.30|Action=Block|Active=FALSE|Dir=In|" + powershell, "v2.30|Action=Allow|Active=TRUE|Dir=In|" + powershell,
                  "v2.30|Action=Block|Active=TRUE|Dir=Out|" + powershell,
                  r"v2.30|Action=Block|Active=TRUE|Dir=In|App=C:\Program Files\PowerShell\7\pwsh.exe",
                  r"v2.30|Action=Block|Active=TRUE|Dir=In|App=C:\Jeux\powershell.exe.bak"):
        assert not blocks(other), other

    # The window cannot ask Get-NetFirewallRule (refused without administrator rights): it reads the sharing rule there too
    share = tests_of("Test-ShareRule")
    assert share and "Get-NetFirewallRule" not in windows[windows.index("function Update-Sharing"):windows.index("function Get-Size")]

    def shares(rule):
        return all(test.search("|" + rule + "|") for test in share)

    rule = "v2.30|Action=Allow|Active=TRUE|Dir=In|Protocol=6|Profile=Domain|Profile=Private|LPort=47200|RA4=LocalSubnet|Name=Alanbix Pilote - partage|EmbedCtxt=Alanbix Pilote"
    assert shares(rule)
    assert not shares(rule.replace("Active=TRUE", "Active=FALSE"))
    assert not shares(rule.replace("Name=Alanbix Pilote - partage", "Name=Alanbix Pilote - ping"))
