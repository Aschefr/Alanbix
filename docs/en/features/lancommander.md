# 🎮 LANCommander game server and Alanbix Pilote

[LANCommander](https://github.com/LANCommander/LANCommander) is an open-source server that hands out, installs and launches the games of a LAN, with its own game launcher on each PC. Alanbix can link to it: each player then sees what is left to install for their tournaments, and **Alanbix Pilote** sets their PC up for them.

The link is **optional**. As long as no server address is entered, Alanbix behaves exactly as before.

Who does what:
* **Alanbix** knows who the player is and which tournaments they are in, so which games they need.
* **LANCommander** installs and launches those games.
* **Alanbix Pilote** is a small program the player downloads from Alanbix. It installs the LANCommander launcher, signs it in to the player's account and has it install the games of their tournaments.

The whole path was tried end to end with LANCommander 2.2.1, on a Windows 10 PC and on a Linux PC (Ubuntu 24.04).

---

## ⚡ Quick setup in 5 steps

1. **Start LANCommander** with sign-ups open (without admin approval). In Docker, mount **both volumes** `/app/Data` and `/root/.aspnet/DataProtection-Keys` — or run `docker compose -f docker-compose.prod.yml --profile lancommander up -d` directly (see "What you need" and "LANCommander in Docker: keep its keys"). For a LAN without Internet, put the launcher archives in `Data/Launcher`.
2. **Link Alanbix** in **Administration → Settings → Services → LANCommander game server**: enter the **host's LAN IP address** (e.g. `http://192.168.1.50:1337`, never `http://lancommander:1337`) and switch the link on (see "Linking Alanbix to LANCommander").
3. **Add the webhook** in LANCommander (**Settings → Integrations → Webhooks**) with the endpoint (`http://alanbix:41481/lancommander/webhook` when both containers share the same Compose stack), the signing secret and the three event types shown by Alanbix (see "Install tracking").
4. **Link your games** in the drop-down list below the webhook; if you also want Alanbix to run dedicated match servers, give the `Administrator` role to `alanbix-service` in LANCommander (see "Linked games" and "Game servers for the matches").
5. **Check before the LAN** by clicking **Check the link**, then pick the game sharing level (**Verified** by default; for the **Full** level with Caddy, see "Games installed from the LANCommander client (Full level)" and "Checking the link").

---

## ✅ What you need

* A LANCommander server that both the Alanbix server **and** the players' PCs can reach, at the same address. Enter an IP address (for example `http://192.168.1.50:1337`): a LAN venue often has no DNS.
* In LANCommander, sign-ups open without approval by an administrator: Alanbix opens the players' accounts.
* For a LAN without Internet, the launcher must be stored on the LANCommander server. Otherwise the server sends players to the Internet to download it. Put `LANCommander.Launcher-Windows-x64-v<version>.zip` in the server's `Data/Launcher` folder, and `LANCommander.Launcher-Linux-x64-v<version>.zip` if some players come with Linux, then restart it.
* The LANCommander server must be able to reach Alanbix, to report installs (see "Install tracking").
* **LANCommander in Docker**: besides `/app/Data`, mount the `/root/.aspnet/DataProtection-Keys` folder in a volume. Without it, the first time the container is re-created (update, port change) install tracking stops (see "LANCommander in Docker: keep its keys").

---

## 🔗 Linking Alanbix to LANCommander

![LANCommander link settings](../../../screenshots/en/lancommander_settings.png)

In **Administration**, **Settings** tab, **Services** section, **LANCommander game server** block (the same block is the fifth, optional, step of the guided server setup):

1. Enter the server address.
2. Click **Link off** to switch it on, or **Save and test**.
3. Alanbix tries the server and shows the result. A server that does not answer does not prevent saving the address.

On the first successful try, Alanbix opens its own account on LANCommander (`alanbix-service`). It uses it to read the list of games and, if you give it the right, to run the match servers (see "Game servers for the matches").

As soon as the link is on, the **My games** entry appears in every player's menu.

### Install tracking

For Alanbix to know which games are installed, LANCommander has to tell it. The block shows three values to copy into LANCommander, under **Settings**, **Integrations**, **Webhooks**, **Add webhook**:

| In Alanbix | In LANCommander |
| --- | --- |
| Address | Endpoint |
| Signing secret | Signing secret |
| Events | Event types: `launcher.game.install.completed`, `launcher.game.install.failed`, `launcher.game.uninstall.completed` |

The address shown is the one you are reading Alanbix at. If LANCommander cannot reach Alanbix at that address (for example when both run in Docker on the same machine), enter the one that works, keeping the ending `/lancommander/webhook`.

Alanbix only accepts calls signed with this secret, and less than five minutes old. Without the webhook everything else works, but games stay shown as "To install".

### Linked games

Under the install tracking, each game of Alanbix is tied to its LANCommander game with a drop-down list. A game left "Not linked" is not handled by Alanbix Pilote: it is installed another way, as explained on your Info page.

### Checking the link

The **Check the link** button, at the top of the block, looks over what must be ready before the players come and says it line by line:

* LANCommander answers, at an address the players' PCs will be able to reach;
* the launcher for Windows and the one for Linux are stored on the server (otherwise LANCommander has them downloaded from the Internet, or does not have them);
* the games of the open or running tournaments are linked, and none is linked to a game LANCommander no longer has;
* the install tracking has already received a report, with its date;
* at the **Full** sharing level, the frontal answers at a LAN-reachable address, asks Alanbix before downloads (`forward_auth`) and reaches LANCommander behind it;
* the match servers: Alanbix's right to run them, how many there are, and the Join action of the games concerned.

A green tick: it is in place. A triangle: it works, but something will get in some players' way. A cross: it does not work. An "i": nothing to do for now.

---

## 🧑‍💻 For the player: the "My games" page

A player who arrives signs up for tournaments during the welcome (the **My Tournaments** step, where those whose game goes through LANCommander say "Game installed by Alanbix Pilote"). At the last step, before the guided tour, a **Get your PC ready** card leads to this page with the number of games to install; with nothing to install, the card simply says the **My games** page will offer Alanbix Pilote once they sign up. The guided tour also shows the **My games** menu entry. Neither appears while the link is off.

![My games page](../../../screenshots/en/lancommander_preparation.png)

![My games on a phone](../../../screenshots/en/mobile_lancommander_preparation.png)

The **My games** page shows three blocks:

* **My tournaments**: the number of games to get ready. Only the open or running tournaments the player is in count, alone or in a team.
* **My PC**: the **Download Alanbix Pilote** button, then the program's progress, live. Once Alanbix Pilote has run, a bar shows the games disk: the LAN games, the copies kept for the other players, other files and the free room. When a game of the player's tournaments does not fit, the bar says how much is missing.
* **Games of the LAN**: a table of every game LANCommander hands out, the games of the player's tournaments first, then the others (finished tournaments are named), then the games installed another way. Each row gives the state (To install, Installed, Install failed, Removed, Another way), the download size, its **Source** (another player's PC, over the LAN, or the server; for a game not installed yet, how many PCs of the LAN have it), its **Sharing** (copy shared, how many times it was sent, or removed for lack of room) and an **Install**, **Try again** or **Uninstall** button. Filters (All, My tournaments, To do) and the total left to download sit above it. On a phone each row becomes a card.

The site never acts on the PC itself: a row's button unfolds what the player can do, with Alanbix Pilote or with the game launcher (**Open in the launcher**).

**The direct button to Alanbix Pilote.** On a PC where Alanbix Pilote declared its links (see "The alanbix-pilote:// links"), the unfolded help starts with a primary button: **Install with Alanbix Pilote** for Install and Try again, **Free up space with Alanbix Pilote** for Uninstall. The click opens Alanbix Pilote on that PC, which asks the player to confirm. The button does not show on a phone, nor before Alanbix Pilote has declared its links; it goes away after the cleaning after the LAN.

The page updates by itself: a finished install turns to "Installed" without a reload.

The **Open in the launcher** buttons work as soon as Alanbix Pilote is done, even if the launcher has never been opened yet. The browser asks first: Firefox shows "Allow this site to open the lancommander link with LANCommander.Launcher?". Tick "Always allow" to stop being asked.

---

## 🎚️ For the organisers: "Players getting ready"

![Live control: players getting ready and match servers](../../../screenshots/en/lancommander_regie.png)

In **Administration**, **Live control** tab, the **Players getting ready** block shows as soon as the link is on. It lists the players who are in an open or running tournament whose game is linked to LANCommander, those who need an organiser first:

| State | What it means |
| --- | --- |
| **Stuck** | A game failed to install, or a step of Alanbix Pilote failed. The line says which, with the program's message. |
| **In progress** | Alanbix Pilote is at work on the player's PC. The line shows the step. |
| **Not ready** | Some games are still to install. The line tells the player who never started Alanbix Pilote from the one who has. |
| **Ready** | All their linked games are installed. These players are hidden until you click **Also show the players who are ready**. |

Each line shows the number of games installed out of the number to install. The name opens the player's profile; the pin, when they have picked a seat, shows it on the room map. The block updates by itself.

Good to know:

* "Installed" comes from LANCommander, through the webhook. Without a webhook, nobody becomes "Ready".
* A failed step of Alanbix Pilote keeps the player "Stuck" even with their games installed: without the network step, the others may not see their games. They leave that state by running Alanbix Pilote again, or when Alanbix restarts, as it does not keep the program's progress.
* A program that has reported nothing for fifteen minutes is no longer counted "In progress".
* Games that are not linked are not followed: a player who only has "Another way" games is not listed.

---

## 🖥️ Game servers for the matches

LANCommander can also run the dedicated servers of a game (its **Servers** menu). Alanbix can give one to each match:

1. it picks a free server of the tournament's game and starts it;
2. it sends it the commands you wrote for that game, with the name of the match and the number of players;
3. it tells the players of the match and shows them, on their home page, the server and a **Join the match** button;
4. once the score is in, it stops the server, which is free again for another match.

### What you need in LANCommander

* **Servers attached to their game.** In each server's page, the game field must name the game linked to Alanbix. The number of servers of a game sets how many matches are served at once.
* **An action of type Join on the game**, whose arguments contain `{ServerHost}` and `{ServerPort}`. It is the one the **Join the match** button has the player's launcher run.
* **The Administrator role for Alanbix's account.** LANCommander keeps the running of its servers for its administrators. The name of the account to promote is shown in Alanbix (Administration, Settings, Services, **Game servers for the matches**); give it the role in LANCommander (Settings, Users). Nothing to redo on the Alanbix side afterwards.

Good to know: that account can then do everything a LANCommander administrator can. Its password is generated by Alanbix and kept in its database, like those of the players' accounts.

### The settings, game by game

In the same place, each linked game that has servers shows:

* **the mode**: "The organisers start the servers from Live control" (the default), or "A server is started as soon as a match is ready". In the second case Alanbix serves the ready matches in the order of the rounds, as long as a server is free, and never calls a player to two servers at once: in a championship, where every match is known from the start, each player has one at a time;
* **the commands** sent to the server when each match starts, one per line. A line starting with `#` is a note. These words are replaced:

| Word | Replaced by |
| --- | --- |
| `{tournament}` | the name of the tournament |
| `{match}` | the opponents, for example `Alice vs Bob` |
| `{players}` | the number of players of the match (the members of both teams in a team tournament) |
| `{teams}` | the number of sides |
| `{team1}`, `{team2}` | the name of each side |
| `{server}` | the name of the server in LANCommander |

Example, for a game whose console understands `hostname` and `maxplayers`:

```
hostname "{tournament}: {match}"
maxplayers {players}
```

The commands reach the input of the server's console, or its RCON console if it has one in LANCommander. Names are cleaned before they are sent: only letters, digits, spaces and a few signs remain, so that a nickname cannot slip a command in.

### In Live control

The **Match servers** block appears as soon as a linked game has a server. It shows each server (free, taken by which match, starting, stopped or in error) and, below, the ready matches without a server, with a **Start a server** button. On a server in use, two buttons: send the match settings again, and stop the server to free it.

Good to know:

* a server started by hand in LANCommander is marked as such and Alanbix leaves it alone;
* a match replayed with other players, a tournament finished or deleted: the server is stopped and freed;
* a hidden tournament gets no server by itself, and its servers are shown to the organisers only;
* if a server stops under its match (a crash, LANCommander restarting), the block says so; stop it in the block to free the match, which can then get another one;
* a server LANCommander could not stop stays with its match, marked "stopped or in error": Alanbix tries the stop again by itself and does not give it to another match meanwhile;
* when LANCommander no longer answers, the block stays on screen with the message and the servers already given;
* a free-for-all is over once all its scores are in (a 0 counts), or once you move on to the next round;
* "match settings not received": the server runs and can be joined, but its console did not take the commands, or LANCommander gave no answer when they were sent. The resend button sends them again;
* the address shown to the players is the one typed in the server's page (Host and Port). Without a Host, it is the address of the LANCommander server.

### An address given by hand

Not every server goes through LANCommander: a machine in the room hosting the game, a server started elsewhere. In the **Match servers** block, each ready match has a **Give an address** button (a link icon next to "Start a server"). Write the address and the port, for example `192.168.1.50:27015`, then confirm.

* The players of the match get the address, the notification and the **Join the match** button, as for a LANCommander server.
* Alanbix starts nothing, sends no command and stops nothing: it keeps the address until the score comes in. The cross takes it off before that.
* The ready matches of a linked game that has no server in LANCommander sit under a folded line, "Ready matches of games without a LANCommander server": the block therefore shows for them too.
* The address is a name or an IPv4 address followed by its port. It is written into the link handed to the launcher: Alanbix refuses any other character.
* The last address typed for a game is offered for the next match, as long as the page stays open.

### For the player

![Join the match button on the home page](../../../screenshots/en/lancommander_join.png)

Under their ready match, the player sees "Your match is played on…", the address of the server, and the **Join the match** button. The button starts the game through the LANCommander launcher of their PC, straight on the server. On a phone, only the address is shown. The player also gets a "Server ready" notification.

A tournament's page shows, above the bracket, the servers of its current matches: everyone sees which match is played where, and the players of a match find the **Join the match** button there too.

On the **Projector**, the "Matches to play" view shows the matches being called, with the name and address of the server for those that have one.

![Projector: matches to play](../../../screenshots/en/spectator_matches.png)

The AI assistant knows as well: on a LAN linked to LANCommander, it knows the games go through the My games page, how many the player has installed, and which server their match is played on. A player can ask it "where is my match played?".

### Score read on the server

For some games, Alanbix can read a match's result on its server and **propose** it: the score shows under the match with where it comes from, and it goes into the bracket once **a player of each side** has accepted it (**Accept this score**), or as soon as an organiser has from Live control. One side alone cannot keep the result of a match the other wants to play again. Nothing goes into the bracket without that: a warm-up round, a map restarted by hand or a player under another name would otherwise give a wrong result.

* It is set game by game, in **Read the score on the server** (LANCommander settings, game servers part): **Xonotic**, **Quake III** for the games built on its engine (OpenArena, Urban Terror, Quake 3…), or **Half-Life / Source** for those of Valve's engines (Counter-Strike 1.6 and Source, Day of Defeat, HL2 Deathmatch, Team Fortress…).
* Alanbix reads what the server printed since it was given to the match (LANCommander keeps its last 1,000 lines) and proposes the last complete final table. For Xonotic it sends the server the settings that have this table printed (`sv_eventlog 1`, `sv_eventlog_console 1`, `sv_logscores_console 1`) before the game's own commands.
* **The name in the game comes from a LANCommander script.** Alanbix gives each player, in LANCommander, an alias equal to their Alanbix name; the game's **Name Change** script (the game's page in LANCommander, Scripts tab) copies it into the game's settings, and the launcher runs it at start whenever the alias changed. Without that script the player keeps the name of their own settings and no score is proposed ("not in the table"). For Xonotic, this script does it:

  ```powershell
  $cfg = Join-Path (Join-Path $InstallDirectory 'data') 'autoexec.cfg'
  New-Item -ItemType Directory -Force -Path (Split-Path $cfg) | Out-Null
  $keep = @()
  if (Test-Path $cfg) { $keep = @(Get-Content $cfg | Where-Object { $_ -notmatch '^\s*seta?\s+_cl_name\s' }) }
  $name = ($NewPlayerAlias -replace '[";]', '')
  Set-Content -Path $cfg -Value ($keep + ('seta _cl_name "' + $name + '"'))
  ```
* Players are recognised **by their name**: the name in the game must be the Alanbix name (colour codes and case do not count). A player of the match missing from the table, a draw where draws are not allowed, or a match where nobody scored give no score: the proposal says so, and the score is typed by hand.
* **In teams**, each side of the match must have played in one team of the game, and two sides in different teams. Otherwise there is no score: the proposal shows the team each player played in, and the match is played again with the right teams (or the score is typed by hand). When the game gives a team score (Xonotic, and Quake III games in team mode), that is what counts (captured flags, for instance); otherwise the members' points add up.
* **Half-Life / Source** games print no final table: Alanbix counts each player's kills (less suicides and kills of a team mate) and keeps the last team score ("Team "CT" scored "3""), that is the rounds won in Counter-Strike. It sends the server `log on`, `sv_logecho 1` and `mp_logecho 1` so that this log reaches LANCommander. The match ends at the end-of-game intermission (`Intermission_…`), or when the log closes for the next map.
* **Restarting a match** that went wrong is fine: a server only prints its final table at the real end of a match (time or score limit reached). A restart, a map change or the warm-up print nothing, and the replayed match's table replaces the earlier proposal along with the agreements already given (checked in Xonotic 0.8.6's code and on the bench).
* In win / loss mode, the best total wins. If the tournament counts "lower is better", the proposal gives the places (1 = first). A negative score (suicide) counts as 0.
* In a free-for-all, the score goes in at the first agreement, but a player only fixes their own line; an organiser accepts all of it from Live control.
* Tried with LANCommander 2.2.1: a real player in an Ubuntu virtual machine (Alanbix Pilote, "Join", the Name Change script run by the Linux launcher, a match against a bot, score proposed then accepted), and with bots: Xonotic 0.8.6 end to end (server started by Alanbix, table read, score accepted, server stopped), OpenArena 0.8.8 and Urban Terror 4.3.4 for the Quake III format (both print the same table). Other games of that family, such as Call of Duty, print variants that were not tried. Counter-Strike: Source with bots (2 against 2, 3 rounds) for Half-Life / Source; Counter-Strike 1.6 and HL2 Deathmatch were not tried, as their dedicated servers have no bots, but they print the same standard Valve log.

---

## 🚀 Alanbix Pilote

The downloaded file already holds the address of Alanbix, the player's language and a code valid for ten minutes, once. The player has nothing to type. Alanbix offers the one for the player's system:

* **Windows**: `Alanbix-Pilote.cmd`, a PowerShell script. The player starts it with a double-click and has nothing to type.
* **Linux**: `Alanbix-Pilote.sh`, a Python script. The player opens a terminal in the file's folder and types `bash Alanbix-Pilote.sh` (see "On Linux").

Both can be read in any text editor and do the same thing, with the same window.

What it does, in order:

1. **Connecting to Alanbix**: it gets the player's session and the list of their games, with the file's code, or without it on a PC already set up (see below).
2. **LAN network**: it lists what it offers to change and waits for the player's agreement (see below).
3. **Game launcher**: it downloads it from the LANCommander server, installs it in the player's profile, asks where the games should go and puts a shortcut on the Desktop.
4. **Games of your tournaments**: it signs the launcher in to the player's account, without a password, and has it install each game. The window shows how far each game is as a percentage, and "My games" follows it ten points at a time.

**No code to type.** A PC Alanbix Pilote has already set up keeps what it needs to come back by itself: starting the file again, even days later, goes on without asking anything. That token sits next to the launcher, which already keeps the player's session; the cleaning that removes the launcher removes it too, and it stops working after thirty days without use.

When the file's code is no longer valid and the PC was never set up (a file started more than ten minutes after its download, for instance), Alanbix Pilote opens the "My games" page in the browser: the player types there the four-character word shown in Pilote's window, then clicks **Allow this PC**, and the window goes on. The page never shows that word: an approval link sent by someone else cannot link their PC to the player's account. After five wrong words, the request is refused. If the page asks to sign in, the player signs in, then clicks **Open the page again** in the window. Without a window (a terminal on Linux), the address to open and the word are printed in the terminal.

The word is the guard: a player who receives a link to that page without having started Alanbix Pilote sees that word nowhere on their side, and must refuse. The request is valid for ten minutes and serves once.

The player can start Alanbix Pilote again at any time, for example after joining another tournament: games already installed are not downloaded again.

### The alanbix-pilote:// links

At the end of the "Game launcher" step, Alanbix Pilote keeps a copy of itself next to the launcher and declares the `alanbix-pilote://` links for the player's account, without administrator rights:

* **Windows**: under `HKCU\Software\Classes\alanbix-pilote`. The copy and a small starter script are in `%LOCALAPPDATA%\LANCommander\AlanbixPilote`.
* **Linux**: a desktop entry `alanbix-pilote-link.desktop` for `x-scheme-handler/alanbix-pilote`. The copy is in `~/.local/share/LANCommander/AlanbixPilote`.

It tells Alanbix, which then shows the direct buttons of the "My games" page. The copy holds no connection code: it comes back with the token kept next to the launcher (see "No code to type").

Only two links are accepted, any other is ignored:

* `alanbix-pilote://install/<the game's id in LANCommander>`: installs that game;
* `alanbix-pilote://free-space`: opens "Free up space".

A link never acts by itself: Alanbix Pilote opens its window and asks the player to confirm (**Install** or **Cancel**). A game the LAN does not know is refused. A run started from a link leaves the network alone and leaves the progress of the last full setup on the "My games" page.

Alanbix Pilote opens only once per PC: if its window is already open, clicking a link hands it the request and brings it to the front. The browser first asks for the player's agreement: "This site is trying to open Alanbix Pilote" (Edge), "Allow this site to open the alanbix-pilote link with Alanbix Pilote?" (Firefox).

The browser asks first, as for the launcher's links. The cleaning after the LAN removes the links and the copy.

### Free up space

The **Free up space** link, under the window's list of steps, shows as soon as games of the launcher are installed. It opens the same list as the `alanbix-pilote://free-space` link: the LAN games installed on this PC with the room they take on the disk, games whose tournaments are over first, then the others, then those of the player's coming tournaments. The free room on the games disk is shown too. When the PC keeps copies for the LAN, the list starts with **Copies shared with the LAN**, ticked: they go before any game.

The player ticks the games to remove, then **Uninstall**: Alanbix Pilote closes the launcher if it is open, has it uninstall each game, deletes what is left of the folder, and Alanbix shows them as "Removed".

### A removed game is not installed again behind your back

Alanbix Pilote remembers the games that left the PC (removed by "Free up space", by the launcher or by hand). When it runs again, it does not reinstall such a game of the player's tournaments: the window says so in a line, with an **Install them again** button. An `alanbix-pilote://install/…` link to that game installs it again too, and the game is back to being like the others.

### Sharing games between the PCs of the LAN

A LAN server does not always have the network card or the disks to serve thirty PCs at once. Alanbix Pilote can take a game from another player's PC instead of the server, and keep a copy for the next ones. It is optional, and nothing changes for a player who does not share.

**Taking a game from the LAN.** While Alanbix Pilote installs games, the launcher goes through a small relay on the PC (`127.0.0.1`, ports 47100 to 47119), then gets the server's address back once the games are done. For each game, the relay asks Alanbix where to take it from: a PC that shares the game, else the server. Everything else goes to the server, as before. Games installed later from the launcher come from the server, unless the organisers run a frontal (see below).

**Using one's own zips.** A player who already has the game zips on their PC (taken before the LAN, from a torrent or a USB key) points to their folder with the window's **Choose the folder** button: Alanbix Pilote installs those games from the files, without downloading them again. A zip is only used when it is the server's archive itself: same size, then same SHA-256, which Alanbix computes the first time it is asked (for a big game, the wait is the time the server takes to read the archive again, ten minutes at most). File names do not matter; subfolders are read two levels down; a zip aria2 is still downloading is ignored. In every other case the game comes from the LAN as usual. The folder is remembered for later runs; in terminal mode on Linux it is asked with the games folder, or given with `--zips-dir`.

**A checked copy.** Alanbix computes the SHA-256 of the game's archive on the server once. The relay computes the hash of what it receives as it comes and only hands the last megabyte to the launcher once the hashes match. A damaged or altered copy therefore makes the install fail: the launcher tries again, and Alanbix names another source, the server if need be. The faulty PC is no longer offered for that game. A copy cut short (the other PC's window closed, or that PC left the network) does not count as damaged: that PC only stops being offered until it reports again.

**Sharing your games.** The **Share my games with the other PCs of the LAN** box, in Alanbix Pilote's window, is ticked by default: at a LAN, sharing is the usual way (like the games people already swap peer to peer). Ticked, Alanbix Pilote keeps a copy of each game it installs, in the `.alanbix-partage` folder of the games disk, and serves it to the other PCs while its window is open (port 47200). A PC sends no more than two games at a time. Each transfer needs a ticket Alanbix gives the receiving PC, valid once and for ten minutes. Unticking the box removes the copies, and the choice stays on the PC for the next runs.

![Alanbix Pilote window: sharing box ticked and the reminder to keep the window open](../../../screenshots/en/pilote_share.png)

* **Windows**: Alanbix Pilote only listens on port 47200 once the "Alanbix Pilote - partage" rule is set by the network step, which opens it to the LAN's network only; before that, the window asks to accept the network settings, and Windows asks nothing about PowerShell. A "Cancel" once given to that question leaves Block rules on Windows PowerShell that win over the sharing rule: the window says so, and the network step turns them off (the cleaning turns them back on).
* **Linux**: the network step already opens the firewall to the LAN's network; with no active firewall, the box is offered straight away. In terminal mode, Alanbix Pilote does not share.

**Room.** Copies go first: when a game lacks room, Alanbix Pilote first removes copies (the oldest ones), and the "My games" page shows "Removed (space)". A new copy is only kept if at least 10% of the disk stays free afterwards (1 GB at least).

**PCs on Wi-Fi.** A PC linked to the LAN over Wi-Fi takes games from the other PCs but does not share its own: the server, on a cable, sends a game far faster (5 to 10 MB/s measured on 2.4 GHz Wi-Fi). The Alanbix Pilote window says so under the box, and sharing starts by itself once a network cable is plugged in.

**Keeping the window open.** A PC shares only while its Alanbix Pilote window is open. Once the games are ready, when people usually close the window, a line under the box says so: it can be minimised, and leaving it open lets the other players install their games faster (nothing is said when the PC does not share: box unticked, sharing turned off by the organiser, Wi-Fi). **Open the launcher** then minimises the window instead of closing it. Closing it while the PC keeps copies first asks, in the window, to choose between **Minimise** (the default) and **Close**. A second close goes through without a question: a logoff is never held back, and neither is the cleaning, which removes the copies.

![Closing while sharing: choose between Minimise and Close](../../../screenshots/en/pilote_close.png)

**During the player's match.** As soon as a server is given to one of the player's matches (by Alanbix or by hand in Live control), Alanbix no longer offers their PC to the others and refuses the tickets handed out just before. Their Alanbix Pilote window learns it within two minutes: it cuts the send under way, which the other PC takes up elsewhere (a copy cut short does not count as a damaged one), and shows "Sharing paused during your match". Sharing starts again once the score is in; during the pause, the window asks Alanbix every thirty seconds. A match without a server pauses nothing: Alanbix does not know when it is played (in a round robin every match is ready from the start). This is a precaution: the effect of a send on the game being played (network, disk) was not measured.

![Sharing paused during the player's match](../../../screenshots/en/pilote_paused.png)

### The sharing level the organisers choose

In **Administration → Settings → Services**, under the **LANCommander game server** block, **Game sharing between PCs** part, the organisers choose how far sharing goes:

* **Off**: every game comes from the server, Alanbix Pilote does not offer sharing;
* **Verified** (default, recommended): games installed by Alanbix Pilote may come from a PC that shares them, with the hash checked (see above);
* **Full**: also the games installed from the LANCommander client, through a frontal (see below). On this path the hash is not checked: only the launcher checks the zip's files, and a copy modified on purpose by a malicious player would get through. Keep it for a LAN among people you trust, not a public LAN.

![Administration: level of game sharing between PCs](../../../screenshots/en/lancommander_share_level.png)

**Changing the level during the LAN.** The Alanbix Pilote file keeps no sharing setting: each run asks Alanbix. Switching to **Off** applies at once on Alanbix's side: no PC is offered any more, and the "My games" page stops counting them. Alanbix Pilote windows already open learn it within two minutes: they stop serving, hide the box and drop the copies kept for the others. Going back to **Verified** makes them share again the same way. Launchers set to the frontal (Full level) keep going through Caddy, which then lets everything go to the server.

### Games installed from the LANCommander client (Full level)

Many players also install games themselves, with the Install button of the LANCommander client. Those downloads do not go through Alanbix Pilote's relay: they go to the server. For them to come from a PC of the LAN too, the organisers put a **frontal** before LANCommander and choose the **Full** level.

This level is temporary: LANCommander plans to share games between its clients itself (version 2.3, its issue #150). When it does, the frontal will be removed from Alanbix and Alanbix Pilote.

**How it works.** The frontal is a [Caddy](https://caddyserver.com/) that passes everything to LANCommander, WebSocket included. Before each game download (`GET /api/Games/<id>/Download`), it asks Alanbix where to take it from:

* a PC of the LAN that shares a copy of the current archive, with the right hash when it announced it: Alanbix answers with a redirect to that PC, with a one-use ticket in the address (the launcher does not send its session to another address). Alanbix first checks that this PC answers (one second at most): a silent PC would make the launcher give up at once;
* else the server, as without a frontal: no PC shares the game, Alanbix does not have the archive's hash yet, the call does not come from a launcher signed in to LANCommander, or this PC tried a PC of the LAN for this game in the last ten minutes and the transfer did not finish. When a transfer is cut, the launcher retries through the frontal's address; that second try therefore goes to the server.

A PC still sends no more than two games at a time, counting the relays' and the frontal's.

**Setting it up.** The simplest is to leave the players the address they know: Caddy takes port 1337 and LANCommander moves to another port.

1. Move LANCommander to another port, for example 1339 (with Docker, only change the published port: `1339:1337`).
2. In **Administration → Settings → Services**, **LANCommander game server** block, enter LANCommander's new address (`http://192.168.1.10:1339`) and save. Alanbix and Alanbix Pilote talk to LANCommander directly, never through the frontal: Alanbix refuses the two addresses being the same.
3. **Game sharing between PCs** block: choose **Full**, enter the frontal's address as the PCs reach it (`http://192.168.1.10:1337`) and save. Open **Setting up the frontal** and copy the lines for Caddy: it listens there on that address's port.
4. Run Caddy with those lines, on port 1337 open to the LAN network.
5. In LANCommander, **Settings → Beacon**, enter the frontal's address (`http://192.168.1.10:1337`). Left empty, the discovery beacon (UDP 35891) announces LANCommander's own address and port: launchers that find the server that way would bypass the frontal.

Launchers already set to port 1337 then go through the frontal without changing anything; Alanbix Pilote also gives them that address. Once everything is running, click **Check the link**: Alanbix checks that the frontal answers, asks Alanbix before downloads and reaches LANCommander behind it.

**Shortcut with `docker-compose.prod.yml` (`--profile frontal`).** `docker-compose.prod.yml` embeds the `Caddyfile` inline, already wired to the internal service names (`http://alanbix:41481` and `http://lancommander:1337`, no extra file to download; works with Docker Compose v2+ including Dockge). Uncomment `LANCOMMANDER_PORT=1339` in `.env`, then run `docker compose -f docker-compose.prod.yml --profile frontal up -d` (or in Dockge / Portainer: set `COMPOSE_PROFILES=frontal` and `LANCOMMANDER_PORT=1339` in `.env`): Caddy takes port `1337` and LANCommander moves to `1339` with both volumes mounted (if `docker compose up` reports that port `1337` is already allocated, `LANCOMMANDER_PORT=1339` is missing from `.env`). In Alanbix, always enter the **host's LAN IP addresses** (`http://192.168.1.50:1339` for LANCommander and `http://192.168.1.50:1337` for the frontal — never `http://lancommander:1337`, as those addresses are sent to players' PCs). Note that over a Docker bridge network, UDP Beacon discovery broadcasts (`35891`) do not cross onto the LAN; this does not block Alanbix Pilote, which sets the frontal address directly in the launchers.

**Going back.** Stop Caddy, put LANCommander back on port 1337 (and Alanbix's LANCommander address), empty the beacon address, then choose **Verified**. The launchers find LANCommander again at the address they had.

**Limits.**

* No hash on this path, only the launcher's zip check (see the Full level above). Only PCs whose announced copy has the right hash are offered, but nothing proves what they send.
* The frontal becomes a required hop: if it stops, the launchers that use it no longer reach the server. Restart Caddy, or go back as above.
* Tried with the LANCommander 2.2.1 launcher on Windows, from the command line and with its Install button. Other launcher versions, or the launcher on Linux, may handle the redirect differently: when in doubt, stay at the Verified level.

### Windows warnings

* **Smart App Control** (Windows 11): when on, this protection blocks the game launcher and many games, which are not signed, and keeps Alanbix Pilote from opening its window. "My games" explains how to check it. Alanbix Pilote says so in its console, opens the Windows page if the player presses Enter, and goes on once the protection is off. It never changes the setting: the player decides, and turns it back on after the LAN.
* When it is downloaded, the browser may say the file "could harm your device": pick **Keep**. It then needs a few seconds before it offers to open it.
* Firefox downloads the file without a word, then asks "Open executable file?" when it is opened from its downloads list: answer **OK**.
* When the file is started, Windows shows "The publisher could not be verified" (click **Run**) or "Windows protected your PC" (pick **More info**, then **Run anyway**).
* For the network step, Windows asks for administrator rights. The prompt names **Windows PowerShell**, verified publisher Microsoft: that is the program running the script.

### The network step

It reuses settings proven at LAN parties, and only applies after a click on **Apply**:

* the other network cards are switched off (Wi-Fi, virtual cards, VPN), except Bluetooth and game controllers: otherwise games look for matches on the wrong card;
* the LAN card gets its address automatically;
* NetBIOS is turned off on that card;
* the network becomes "Private";
* the firewall lets the launcher and the installed games in, including the ones the player installs later from the launcher;
* on Windows, port 47200 for game sharing is opened to the LAN's network only (rule "Alanbix Pilote - partage").

Each card to switch off has its own box, ticked in advance: the player unticks the ones to keep on, a VPN they need for example. The rest of the list applies as a whole.

**Skip** leaves the step out: the launcher and the games are installed all the same.

Once the step is done, the link **Detail of the changes** shows, line by line, what was changed on the PC.

The state before is saved: the cleaning after the LAN puts it back (see below).

**Games installed later.** The Windows firewall allows programs, not folders. So that a game installed afterwards from the launcher does not bring the firewall question up at its first start, Alanbix Pilote sets up a scheduled task, "Alanbix Pilote - pare-feu des jeux". Every minute, it gives a rule, for private networks only, to each new program found in a game folder that carries the launcher's mark. Its script can be read in `%ProgramData%\AlanbixPilote`, a folder only administrators can change. The cleaning after the LAN removes the task, its script and the rules.

Good to know: a game started within a minute of its install can still bring the question up. And any program put in a game folder of the launcher gets its rule without Windows asking: that is the point, for the time of the LAN.

It is the only step that asks for administrator rights. The launcher and the games are installed as the player.

### On Linux

It needs `python3`, present on almost every distribution. Alanbix Pilote shows its window when GTK 3 for Python is installed, which is the case of most desktops; otherwise everything happens in the terminal, with the same questions.

What differs from Windows:

* **Network**: the step only works with NetworkManager. It switches the other connections off (Wi-Fi, VPN), one box per connection, replaces a fixed address by an automatic one, and opens the active firewall, `ufw` or `firewalld` ("trusted" zone), to the PCs of the LAN network. Only that last point asks for the administration password, once you have agreed. An opening you had already set yourself in the firewall is not removed by the cleaning. A Linux firewall knows no programs: once open to the LAN network, it lets the games installed later in as well. When there is nothing to change, the step says so and asks nothing.
* **Launcher**: it is installed in `~/.local/share/LANCommander/LANCommander.Launcher`, with a **LANCommander** entry in the applications menu. No Desktop shortcut.
* **Links**: the `lancommander://` links are declared to the desktop. Alanbix Pilote makes that file read-only, because the launcher writes it again each time it opens, in a way that makes it lose its session when started from a browser; the launcher then notes a harmless error in its log.
* **Games folder**: `~/LAN games` by default.

The cleaning after the LAN undoes all this the same way.

Good to know: LANCommander itself says its launcher is mostly tested on Windows, and most games of a LANCommander library are Windows programs. Alanbix Pilote installs the launcher and the games; running a Windows game on Linux remains a matter for the launcher and the distribution.

### After the LAN: cleaning the PC up

Once its work is over, the window offers **After the LAN: clean this PC up**. The link opens three boxes:

* **Put the network back as it was** (ticked): cards switched on again, original address and DNS, NetBIOS, network type, firewall rules and the watch on the games folder removed. Windows asks for administrator rights again.
* **Remove the LANCommander launcher and its shortcut** (ticked): its folder, with its session and settings, the Desktop shortcut, the one the launcher adds to the Start menu, the `lancommander://` links, as well as the `alanbix-pilote://` links and the copy of Alanbix Pilote. Alanbix then takes the direct buttons of the "My games" page away.
* **Delete the games the launcher installed** (not ticked): the game folders that carry the launcher's mark, named in the box. Saves kept inside a game's folder go with it, which is why the box is not ticked in advance.

The copies kept for the LAN go with the second or the third box. Only what the launcher and Alanbix Pilote put on the PC is removed. A games folder that still holds something else stays in place.

The cleaning works without Alanbix, so also once back home: the player starts their Alanbix Pilote file again. Connecting to Alanbix fails, which is normal away from the LAN, and the cleaning link is offered all the same. As long as the LANCommander server can be reached, the games are uninstalled by the launcher and Alanbix shows them as "Removed"; otherwise their folders are simply deleted.

The cleaning is reported to Alanbix: "My games" shows the steps concerned as "Cleaned up after the LAN". On a PC already set up, starting the file again first redoes the setup (a few seconds when everything is in place), then offers the cleaning. If Alanbix no longer answers (back home), the cleaning is still offered, without being reported.

The player's LANCommander account stays on the server: running Alanbix Pilote at the next LAN installs everything again.

---

## 👤 Accounts

Alanbix opens each player's LANCommander account itself, with a password it generates. The player never types it: Alanbix Pilote receives a session directly.

* The name shown in the launcher and in games is the player's Alanbix name.
* If that name is already taken on LANCommander, Alanbix opens the account under another name and keeps the Alanbix name as the displayed one. The existing account is left alone.
* The generated password is kept in Alanbix's database, in clear. It is only used to renew the session with this LANCommander server.

Signing in to Alanbix never depends on LANCommander: if it is stopped, Alanbix works normally.

---

## 🐳 LANCommander in Docker: keep its keys

LANCommander encrypts the webhook secret with keys stored **outside** its data folder, in `/root/.aspnet/DataProtection-Keys`. If the container is re-created without them (update, port change), its log says "Signing key unavailable" and no install reaches Alanbix any more. Administration sessions are lost too.

Mount that folder in a volume, next to `/app/Data`. If the keys are already lost, type the signing secret again in LANCommander's webhook.

The repository's `docker-compose.prod.yml` (`--profile lancommander` or `--profile frontal` on the CLI, `COMPOSE_PROFILES=lancommander` or `frontal` in `.env` for Dockge/Portainer) mounts both volumes automatically (`./lancommander/data:/app/Data` and `./lancommander/keys:/root/.aspnet/DataProtection-Keys`). On that shared Compose network:

* the webhook in LANCommander can point directly to `http://alanbix:41481/lancommander/webhook`;
* LANCommander's address entered in Alanbix must still be the **host's LAN IP** (e.g. `http://192.168.1.50:1337`, or `:1339` with the frontal), because Alanbix sends it verbatim to players' PCs;
* if LANCommander starts **match servers** inside its container (see "Game servers for the matches"), also publish their ports under the `lancommander` service's `ports:` list (for example `"26000:26000/udp"` for Xonotic), otherwise players will not be able to join them;
* automatic UDP Beacon discovery (port `35891`) does not cross a Docker bridge network: Alanbix Pilote sets the server address directly in the launcher, so this is not blocking.

---

## 🩺 Troubleshooting

| What you see | What to check |
| --- | --- |
| "LANCommander does not answer" when saving | The server is on, the address is right, and the Alanbix server can reach it. |
| "LANCommander refused the request" | Sign-ups are open in LANCommander, without approval by an administrator. |
| Games stay "To install" although they are installed | The webhook: address, secret, the three events, and LANCommander's log. |
| The launcher asks for the server address again | It was installed some other way than by Alanbix Pilote, in another folder. Start Alanbix Pilote again. |
| The "Match servers" block does not show in Live control | It shows when a linked game has a server in LANCommander, or a match ready to play. For the servers: in LANCommander, the server is attached to the linked game; in Alanbix's settings, Alanbix's account is an administrator of LANCommander. |
| "Join the match" opens the launcher without starting the game | The game is installed on that PC, and it has in LANCommander an action of type Join with `{ServerHost}` and `{ServerPort}`. |
| On Linux, a click on a link to the launcher does nothing | A browser installed as a snap or a flatpak (Ubuntu's Firefox) goes through the desktop "portal" to open another program. Install `xdg-desktop-portal` and its companion for your desktop (`xdg-desktop-portal-gtk` for example), then start the browser again. Full desktops ship it. |
| On Linux, the launcher opens but the game does not start, with no message | The LANCommander launcher reads the screens with the `xrandr` program before it starts a game, and gives up silently when it is missing (seen with LANCommander 2.2.1 on Fedora 45, which does not ship it). Alanbix Pilote says so at the end of the setup. Install it: `sudo dnf install xrandr` on Fedora, `sudo apt install x11-xserver-utils` on Ubuntu and Debian. |
| The Alanbix Pilote window shows something odd, or a button does nothing | An error in the display no longer closes the window nor stops the setup. On Windows it is written to the file `%TEMP%\AlanbixPilote-errors.log`; on Linux it shows in the terminal the file was run from. Send that text along if you report the problem. |
| Alanbix Pilote fails at "Game launcher" without Internet | The launcher is not stored on the LANCommander server (see "What you need"). |

---

## ⚠️ Known limits

* The match servers were tried with LANCommander 2.2.1: start, commands received, stop when the score comes in, the "by itself" mode. First with fake servers (a program that reads its console), then with a real game, Xonotic 0.8.6: LANCommander starts its dedicated server, the server takes the match's name and the number of players Alanbix sends, and "Join the match" opens the game connected to that server (tried on Linux). Over RCON, the commands reach a server that follows Source's RCON protocol; with the Cuberite server, whose RCON departs from it, LANCommander 2.2.1 never returned: try your game's commands before the LAN. The "Join the match" button was tried with the real launcher on Linux (Firefox) and on Windows 10 (Firefox, Edge and Chrome), with the launcher closed or already open; the browser first asks whether it may open the launcher.
* On Linux, the trial was run on Ubuntu 24.04 (XFCE desktop) and on Fedora 45 (XFCE desktop, then GNOME 51 in a Wayland session): from a terminal and with the window, and from Firefox (downloading Alanbix Pilote, links to the launcher, "Join the match"). On Ubuntu, `firewalld` was installed for the trial. On Fedora, `firewalld` is the stock firewall (`public` zone) and SELinux stayed on. The prompt for the administration password was seen on GNOME, and refusing it was tried; the path where the password is typed was only tried with a `sudo` that asks nothing. The KDE desktop, other browsers and Wi-Fi were not tried.
* On Windows, the watch on the games folder was tried with programs copied into a test game's folder, not with a second game installed from the launcher. It only sees the games folders the launcher knows when Alanbix Pilote runs: after changing the folder in the launcher, start Alanbix Pilote again.
* A game's percentage is an estimate: the launcher says nothing while it installs, so Alanbix Pilote compares the room taken on the games disk with the size the server gives. Another program writing on that disk at the same moment blurs it, and a game reinstalled over its own files stays near 0%. Without a known size, or with games kept on a network folder, the window only says "game 2 of 3".
* Alanbix Pilote installed a test game with no prerequisites and, on Linux, a real 1.2 GB game (Xonotic). LANCommander installing DirectX or Visual C++ was not tried through Alanbix Pilote. On Windows, the network step was tried on a PC with two network cards: the card that leads to the server is kept, the other one switched off, then brought back by the cleaning.
* Game sharing between PCs was tried with LANCommander 2.2.1 and the real launcher: on Windows on a single PC (Windows launcher, Windows relay, the other PC played by the Linux relay on the same PC), and between two Linux virtual machines on the same network, Ubuntu 24.04 with no firewall and Fedora 45 with `firewalld` opened to the LAN's network, both ways (Xonotic, 1.2 GB, from one PC to the other in half a minute, installed files identical), and between a Windows 10 virtual machine and the Ubuntu one, both ways, with Alanbix Pilote's real window on Windows: the sharing box, "Free up space" with a copy kept, the cleaning. A copy altered by one byte was refused, its PC excluded, and the game taken from the server again. Sharing between two Windows PCs and the sharing box of the Linux window were not tried.
* On Windows, a Block rule on Windows PowerShell set by a group policy (not by a "Cancel") is not lifted by the network step: that PC does not share, the others take the games elsewhere.
* A player has only one Alanbix Pilote connected at a time: starting a second one (on another PC) stops the first one's sharing until it is started again.
* LANCommander moves fast. After a server update, run a full trial with one PC before the LAN.
