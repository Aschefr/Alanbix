# Changelog

## [Unreleased]

### 🎨 Improvements
- **Smart App Control is explained before it gets in the way** (Windows 11): when on, this protection blocks the unsigned game launcher and stops Alanbix Pilote before its window opens, without a clear reason. "My games" now says how to check it, and Alanbix Pilote says so in its console, opens the Windows page on request and goes on once it is off. The player decides: Alanbix never changes the setting, and reminds them to turn it back on after the LAN.
- **Adding an AI server in Settings is as guided as in the setup**: "Add a server" (Settings › AI assistant › Servers) now opens the same form as the guided setup, local server or online service, provider buttons that fill in the address, API key, connection test and model choice, instead of an empty row to fill in. A server is added only once tested with a model chosen. A pencil button on each row opens the same form to change it; a saved API key is kept while the field stays empty.

### 🐛 Fixes
- **AI server addresses are readable again** (Settings › AI assistant › Servers): the address field took only what the API key and model fields left, so an IP and port were cut off after a few characters. The address now gets the room first, and in a narrow card the buttons go below the fields instead of squeezing them.
- **Several sleeping phones no longer hold the server one after another**: when clients stopped answering (phones asleep), dropping each one announced it offline to the others, which were still listed and so were waited for in turn. With 5 such clients a broadcast took 10 s instead of 2 s. They are now all set aside first, then disconnected: one 2 s timeout in all, and the other players still see them go offline.
- **Number arrows no longer cover the unit** in the public chat limits (seconds, characters): the field's room for the unit was reset by another style rule.

## [1.57.6] - 2026-12-24

### ✨ New
- **Install from the player's own zips** (thanks Florian): a player who already has the game zips (from a torrent or a USB key) points Alanbix Pilote to their folder, and the games install from those files without being downloaded again. A zip is used only when it is the server's archive itself (same size, then same SHA-256); otherwise the game comes from the LAN as before.

### 🐛 Fixes
- **Virtual network cards stay off during the LAN** (thanks Florian): some games gave the other players the address of a virtual card (WSL, Hyper-V, a VPN), so nobody could join their match. Alanbix Pilote now keeps the cards the player agreed to switch off switched off, even after a restart, and gives the LAN card priority so that games search for matches on it. "Clean this PC up" puts everything back.

## [1.57.5] - 2026-12-22

### 🔒 Security
- **A password reset also ends Pilote's links**: PCs set up by Pilote kept their link and report tokens after an admin reset the player's password. They now have to be set up again.
- **Revoking a device closes its live connection**: a revoked companion device kept receiving the player's private events until it disconnected.
- **Pilote approval needs the word typed**: the approval page no longer shows Pilote's word. The player types the word shown in Pilote's window, so an approval link sent by someone else, from a PC they started Pilote on, can no longer link their PC to the player's account with one click. Five wrong words refuse the request.
- **Team locking follows the captain rule for every mode**: a tournament whose lock setting was not one of the three known values (such as `captain_only`) let any player lock or unlock any team.

### 🐛 Fixes
- **Docs demo data**: the "Night Shift" team captain is a registered player, as teams need registration since 1.57.4.

## [1.57.4] - 2026-12-22

### 🔒 Security
Found by a security audit of the server (routes and modules) and of the interface; each fix comes with a test where one player tries to reach what belongs to another.
- **Private and team messages could be read through a reply**: a reply named its quoted message by number without any check, so a player could read the start of any private or team message. A reply now only quotes a message of the same conversation, and older replies to another conversation no longer show it.
- **Team chat history stays with the team**: anyone can type an existing team name in their profile, which opened that team's whole chat history. A player who joins a team now only sees the messages written after they joined.
- **An avatar can no longer be a web page**: the avatar kept the file name sent by the browser, so a page stored as `.html` ran inside Alanbix and could take over the account of anyone who opened it, organisers included. The file type now comes from the image itself, and files under `/data` are never run as pages (`nosniff`, sandboxed), including ones stored before this version.
- **Link previews no longer reach the local network**: the server fetched any link posted in a chat, including addresses of the server itself, the LAN or the router, and showed the page title in the chat. Previews now only fetch public Internet addresses, check each redirect, read at most 64 KB of a page and keep a bounded cache.
- **Teams are frozen once a tournament starts**: a player could switch to another team during the tournament, enter its scores or take its points at the end. Creating, joining, leaving and deleting teams is now only possible while registration is open (admins still can), creating a team requires being registered, and a team creator who left the team no longer manages it.
- **A password reset ends the old sessions**: after an admin reset a password, open sessions kept working and could be renewed forever, and companion device tokens never expired. A reset now signs out the player's sessions and devices, a device unused for 30 days stops working, and a player keeps at most 10 devices.
- **The AI queue can no longer be flooded**: conversation title suggestions skipped the one-request-per-player limit and ran before every chat, so one player could stop the assistant for everyone. Each player now has at most one title suggestion waiting, and a player whose AI access is suspended can no longer use title suggestions, summaries or picture uploads.
- **Uploads stop at the size limit**: chat picture uploads were read whole into memory before their size was checked.
- **A session only opens its own account**: a session named its account by username only, so a session of a deleted or renamed account opened any later account that took the name. Sessions now carry the account and a random value of its own, so every player signs in once more after this update.
- **A crafted page can no longer freeze the server**: the link preview read page titles with regular expressions that a crafted page could keep busy for minutes, blocking Alanbix for everyone. Pages are now read in one pass.
- **The assistant no longer sends "Message from the organiser" for a player**: when a player asked Alanbix to notify someone, the notification read as coming from the organisers. It now carries the player's name; only organisers send organiser messages.
- **Signing out reaches open tabs**: after a password reset or an account deletion, open tabs kept receiving the player's private events and the browser kept getting push notifications. They are now closed and the push subscriptions removed.
- **Network tools no longer pause the server**: ping, traceroute and DNS lookups asked through the assistant ran on the server's main loop and paused every other request while they ran.
- **Player text can no longer run code in other players' pages (XSS)**: a link with a quote in the public, private or team chat, a team name in the player card, a seat name on the room plan, and markdown in the AI chat or in the conversations organisers read could carry script that ran in the reader's page, with their session (an organiser's included). Player text is now always escaped, and AI and conversation markdown shows raw HTML as text and drops unsafe links (`javascript:`).

## [1.57.3] - 2026-12-22

### 🔒 Security
- **AI conversations are private again**: any signed-in player could read, write in, edit or delete another player's conversation with the assistant through its number, and the text exchanged during an organiser takeover was sent live to every connected player. A conversation, its messages and its live updates now reach only its player and the organisers.
- **A chat picture can no longer point at a server file**: the picture attached to an assistant message was a path sent by the browser and read as is, so a player could have the database, the secret key or another player's picture sent to the AI server. Only a picture uploaded to the same conversation is accepted now, and older messages with any other path no longer send it.

## [1.57.2] - 2026-12-21

### 🐛 Fixes
- **Pilote on Linux keeps the launcher open**: **Open launcher** now starts LANCommander in a systemd unit of its own (`systemd-run --user`), so closing Pilote no longer closes the launcher on Steam (Deck, Bazzite game mode) and on desktops that start each program in its own unit. Without systemd, it starts detached as before.
- **Clearing a result no longer sends a player to the final**: in a double elimination with byes (5, 6 or 7 players, for example), clearing or correcting a result could make the server believe that an opponent would never come, and a player won the end of the losers bracket against nobody. A bye now only depends on the draw. A running tournament left in that state is repaired when the server starts.
- **"Lower score wins" in elimination tournaments**: a double elimination with this option could never finish (3, 5, 6 or 7 players, for example), because a player with a bye in the losers bracket was dropped instead of moving on. In single and double elimination, the standings also gave first place, and its points, to the loser of the final, and the awards counted wins and losses the wrong way round. A running tournament that is already stuck is repaired when the server starts, with its scores kept. A tournament already closed keeps the points it gave out: reopen it and close it again to correct them.
- **"Lower score wins" and a score of 0**: in a championship, a win with a score of 0 (0 to 2, for example) was not counted in the ranking, so players could all share first place and its points. In every format except free-for-all, a player whose scores add up to 0 now gets the full score bonus instead of none.
- **"Lower score wins" together with "Win or loss, no score"**: with both options on, the player who pressed **Win** lost the match. Turning one on now turns the other off, and the server drops "Lower score wins" when a tournament that has not started asks for both. A tournament already running with both keeps them: reset it to play it with working buttons.

## [1.57.1] - 2026-12-16

### 🔒 Security
- **The data folder is no longer public**: `/data` served the whole data folder, so anyone could download the database (password hashes, LANCommander account passwords) and the key that signs sign-in tokens, without an account. Only the folders the app shows are served now (avatars, chat images, game covers, info files, thumbnails); anything else under `/data` answers 404. If your server was reachable from the Internet, delete `.secret_key` in the data folder and restart (everyone signs in again), and ask players to change a password they also use elsewhere.

## [1.57.0] - 2026-12-16

### 🔒 Security
- **Changing server no longer sends your session to the new server**: choosing another server (sign-in page or Settings, **Change server**) while signed in now signs you out first. Before, the session token of the server you were on went to the new server with its first request. Choosing the same server again keeps you signed in.

### ✨ Improvements
- **No AI server, no dead-end assistant**: while no AI server is set up, players get a **Call an organiser** tab (**Help** in the phone tab bar) instead of the assistant (the assistant only answered with an error). It explains that the LAN has no assistant and sends a call to the control room, with the same anti-abuse limits as the assistant's **Admin** button. The assistant comes back on its own once a server is added. The "score locked" message now points to the right button.
- **Guided setup is gentler for a first install**: SearXNG is presented as optional (no warning look when it is not installed) and the game window opens on "address" when cover search cannot work, saying so when a search fails or finds nothing; leaving the games step with a tournament started but not created now warns first; choosing **No assistant** also skips the knowledge base step, and both show as skipped in the summary.
- **Choosing a seat on a phone**: the welcome plan now frames the whole room in its own shape (no side cut on wide screens), moves with a finger, zooms by pinching, and has zoom in / zoom out / whole room buttons; the box is taller on phones. Reloading the welcome keeps the current step.
- **Same points everywhere**: the **Players** page now shows the same total as the leaderboard, including the provisional points of running tournaments.
- **French and Spanish labels**: "ROUND", "LB", "TBD", "Loser Bracket", "Achievements" and "Repechage" replaced by proper words on the projector, profiles and awards; unplayed matches show a dash instead of 0–0 on the projector.

### 🐛 Fixes
- **Times were an hour or two off**: the server sends times in UTC without saying so, and several screens (public chat, control room calls, AI conversations in administration, LANCommander check) read them as local time. They now all read them as UTC, like the rest of the app. The assistant's list of notifications shows local time too.

## [1.56.0] - 2026-12-16

### ✨ Improvements
- **Welcome: sign up for tournaments right away**: a new **My Tournaments** step, after the team and the seat, lists the open tournaments with a **Sign up** button (left out when none is open; a sign-up made there can be undone there, an earlier one cannot). With LANCommander, tournaments whose game Alanbix Pilote installs say so, and the last step's **Get your PC ready** card now shows how many games are left to install, or explains that the **My games** page will offer Alanbix Pilote once the player signs up, instead of offering it with nothing to install.

## [1.55.0] - 2026-12-07

### ✨ Improvements
- **LANCommander "Check the link" now checks the Caddy frontal (Full sharing level)**: verifies that the frontal answers, asks Alanbix before game downloads and reaches LANCommander behind it, distinguishing a stopped frontal, a miswired Caddyfile (or direct LANCommander address), an unreachable LANCommander behind Caddy, and a loopback frontal address.
- **Self-contained `docker-compose.prod.yml` with optional profiles (CLI, Dockge, Portainer)**: `docker compose -f docker-compose.prod.yml up -d` now starts Alanbix standalone. Optional composable profiles add SearXNG (`searxng`), LANCommander with both `/app/Data` and `/root/.aspnet/DataProtection-Keys` mounted (`lancommander`), and the Caddy frontal (`frontal`, with `LANCOMMANDER_PORT=1339` in `.env`). SearXNG's JSON-enabled `settings.yml` (with an automatically generated random `secret_key` unless `SEARXNG_SECRET` is set) and Caddy's `Caddyfile` are generated inline on startup — zero external files, compatible with any Docker Compose v2+ including Dockge (`v2.21.0`) via `COMPOSE_PROFILES` in `.env`. Ports are configurable (`ALANBIX_PORT`, `SEARXNG_HOST_PORT`, `LANCOMMANDER_PORT`, `FRONTAL_PORT`) and no hardcoded `container_name` prevents running a second test stack. **Note for existing Compose deployments:** SearXNG is now behind the `searxng` profile; add `--profile searxng` (or `COMPOSE_PROFILES=searxng`) to keep starting it (Alanbix's default `http://searxng:8080` URL still works out of the box).
- **Installation and LANCommander documentation (FR & EN)**: Quick Start now covers direct download without `git clone`, zero-SSH Dockge / Portainer deployment (with multi-arch amd64/arm64 notes), Unraid Community Applications setup for LANCommander and Caddy, Docker bridge caveats (host LAN IP required for LANCommander in Alanbix, match server ports, UDP Beacon limitation), and a 5-step quick setup at the top of the LANCommander guide.
- **Notifications in the browser with Alanbix closed (Web Push)**: when the server is reached over HTTPS (Cloudflare tunnel, domain name), Settings, Notifications offers **Receive with Alanbix closed**. Notifications then arrive with the tab closed, on computers, on Android and on iPhone from iOS 16.4 once Alanbix is added to the Home Screen (the row says so, and says when plain HTTP prevents it). The server makes its own VAPID key (`vapid_keys.json` next to the database), encrypts each message for the browser (RFC 8291) and applies the player's settings (alert types, Do not disturb) before sending; no outside account or relay. Signing out removes the browser's subscription. Optional `ALANBIX_VAPID_SUBJECT`. A web app manifest and icons come with it.
- **iPhone app: background check**: iOS does not keep a connection open in the background, so with the app closed a background check (`@capacitor/background-runner`) asks the server what was missed and shows local notifications. Best effort: iOS decides when it runs, often every fifteen minutes or more.

### 🐛 Fixes
- **Android background service texts follow the phone's language** (French, English, Spanish) instead of being written in French only.
- **Public chat mentions**: the notification title is translated instead of always being in French.
- **Phone app server dialog**: line icons instead of emojis, the subnet field no longer gets cut on a 320 px screen, and the theme button on the sign-in screen sits below the iPhone status bar instead of under it.
- **Firebase leftovers removed** from the Android manifest and the Capacitor configuration (Alanbix never used it).
- **Mobile companion docs**: the iOS section described a Local Push Connectivity extension that does not exist; it now describes the three real ways (Android service, iPhone background check, browser Web Push).
- **Unauthenticated WebSocket connections no longer receive private or chat broadcasts**: `/ws` previously broadcast public chat messages, presence updates and internal notifications to every connected socket, including anonymous `/spectator` clients. `ConnectionManager.broadcast` now targets authenticated sockets only, while keeping an explicit allow-list (`PUBLIC_BROADCAST_TYPES` / `broadcast_public`) for the public invalidation signals consumed by `/spectator`.
- **Views resynchronise automatically after a WebSocket drop**: after a brief Wi-Fi drop or container restart (with a small 2.5–4.5 s reconnect jitter), `ws.ts` now emits an `onWsReconnect` signal so open views (navigation unread counts, dashboard, tournaments, public/private chats, notifications and projector) reload missed updates without requiring a manual refresh.
- **Phone device tokens no longer trigger a SQLite write on every request**: `device.last_seen` is now persisted at most once every five minutes instead of committing on each authenticated API call.

## [1.54.1] - 2026-12-06

### 🐛 Fixes
- **Offline demo mode works again**: its data had kept an old shape, so a tournament tree stayed on "Loading…" and slowed the app until a reload. The demo now replays what a real server answers (a snapshot of the documentation's invented LAN, seen by the player PixelHunter): seven tournaments in every format, team and inter-team chats, a fuller general chat spread over the evening. The snapshot is loaded only in demo mode; `scripts/docs_demo/export_offline_demo.py` rebuilds it.
- **Chat messages on a phone: a second tap closes the action bar**: tapping a message (general chat, team, inter-team or private) opens its bar (react, reply, pin, delete) and tapping it again, or elsewhere, closes it. With a mouse the bar still follows the pointer.

## [1.54.0] - 2026-12-05

### ✨ Improvements
- **Alanbix Pilote: keeping the window open**: a PC shares its games only while its Alanbix Pilote window is open. Once the games are ready, a line under the sharing box says the window can be minimised and that leaving it open lets the other players install faster (not shown when the PC does not share). Closing the window while it keeps copies first asks, in the window, Minimise (default) or Close; a second close goes through, so a logoff or the cleaning is never held back. Open the launcher minimises the window instead of closing it while it shares. Windows and Linux windows.
- **Game sharing paused during the player's match** (a precaution, nothing was measured): as soon as one of the player's matches has a server (given by Alanbix or by hand), Alanbix stops offering their PC and refuses tickets handed out just before; their Alanbix Pilote window hears it with its next report (within two minutes, then every thirty seconds), cuts the send under way (the other PC takes the game from elsewhere, a cut copy is not a bad one) and says "Sharing paused during your match". Sharing starts again once the score is in. A match without a server pauses nothing: Alanbix cannot tell when it is played.

## [1.53.1] - 2026-12-04

### 🐛 Fixes
- **Behind a reverse proxy or a tunnel, visitors no longer share one address**: when the proxy is not trusted, every visitor looks like it, and the lock after wrong passwords (or wrong Alanbix Pilote codes) hits all of them at once. Administration, Diagnostic now flags such a proxy and gives the line to add (`FORWARDED_ALLOW_IPS=<proxy address>`), the log says it too, and the quick start explains the setting (also in `docker-compose.prod.yml`).
- **Onboarding texts caught up with game sharing**: the guided setup's LANCommander step mentions the sharing level and sends players to "My games" (French and Spanish still said "Préparation"); the players' welcome card and guided tour say Alanbix Pilote may take games from other PCs and share theirs (not over Wi-Fi, and a box lets them not share); the setup's network step shows the untrusted-proxy warning too.

## [1.53.0] - 2026-12-04

### ✨ Improvements
- **Alanbix Pilote: alanbix-pilote:// links**: once the launcher is set up, Alanbix Pilote keeps a copy of itself and declares `alanbix-pilote://` links for the player's account only (no administrator rights). Only `install/<game>` and `free-space` are accepted; Pilote always opens its window and asks the player to confirm, and a second launch hands its request to the window already open. On a computer where the links are declared, the help of Install, Try again and Uninstall on "My games" starts with a direct button to Alanbix Pilote. The cleaning after the LAN removes the links and the copy, and the buttons go away.
- **Alanbix Pilote: Free up space**: a "Free up space" link in the window (and the `free-space` link) lists the LAN games installed on the PC with their size, games of finished tournaments first; the player ticks games and Pilote has the launcher uninstall them.
- **Game sharing between the PCs of the LAN (optional)**: while Alanbix Pilote installs games, the launcher goes through a local relay that asks Alanbix where to take each game from: another PC that shares it, else the server. Alanbix hashes each archive on the server once (SHA-256); the relay hashes what it receives and holds back the last MiB until the hash matches, so a damaged or altered copy fails the install, the launcher retries and gets another source; that PC is no longer offered for the game. A copy cut short (its sender's window closed or its PC left the LAN mid-transfer) is not taken for a bad one: that PC only stops being offered until it reports again. A "Share my games" box in the Pilote window (on by default; unticking it is remembered on the PC) keeps a copy of each game and serves it on port 47200 while the window is open, at most two uploads per PC, each behind a one-time ticket from Alanbix. On Windows the network step opens that port to the LAN's subnet only, and nothing listens on it before that rule exists; Block rules Windows left on PowerShell (a "Cancel" to its firewall question) are reported in the window and turned off by the network step; the cleaning removes the rule and the copies, and turns those Block rules back on. Copies are the first thing dropped when room runs short, a new copy is only kept while 10% of the disk stays free, and "Free up space" starts with them. A PC linked to the LAN over Wi-Fi takes the others' games but does not share its own (the server on a cable is far faster); its window says so, and sharing starts once a cable is plugged in.
- **My games: source, sharing and disk**: the games table gains a Source column (another player's PC over the LAN, the server, or how many PCs have a game not installed yet) and a Sharing column (shared, sent N times, removed for room); "My PC" shows a bar of the games disk (LAN games, shared copies, other files, free) with how much a tournament game lacks. Phone cards no longer overflow at 320 px.
- **Game sharing level chosen by the organisers** (Administration, LANCommander, "Game sharing between PCs"): Off (every game from the server, Alanbix Pilote does not offer sharing), Verified (default: games installed by Alanbix Pilote may come from a PC of the LAN, hash checked) or Full. Turning sharing off during the LAN stops offering any PC at once; the Alanbix Pilote windows already open learn it within two minutes, stop serving and drop their copies (and share again if it is turned back on).
- **Full level: games installed from the LANCommander client can come from a PC of the LAN too (off by default)**: the organisers put a Caddy frontal before LANCommander, ideally on port 1337 with LANCommander moved to another port and the beacon address set to the frontal, so players change nothing. Caddy passes everything to LANCommander, WebSocket included, and asks Alanbix about each game download (`forward_auth`): Alanbix redirects it to a PC that shares a copy with the right hash, with a one-time ticket in the address, after checking that PC answers within a second; else, or on the launcher's retry within ten minutes after a cut transfer, the download goes on to LANCommander. Alanbix Pilote gives the frontal's address to the launcher and keeps talking to LANCommander itself; its relay accepts the ticket in the address and tells Alanbix when a send ends, so the two-uploads limit counts these too. On this path only the launcher's zip check guards the archive: the setting says so, for the organisers to decide (not for a public LAN). To be removed once LANCommander shares games between its clients itself (planned for 2.3).
- **Alanbix Pilote: no surprise reinstall**: a game removed from the PC is no longer installed again by the next run; the window offers it in a line with a button instead.

## [1.52.0] - 2026-12-04

### ✨ Improvements
- **Room map: drag and drop for admins**: an admin drags a seated player onto another seat (a long press then a slide on a phone): onto a free seat they move, onto a taken one the two players swap at once. Under the map, "Players to seat" lists everyone without a seat; dragged (or clicked, then a seat clicked) onto a taken seat, one of them first asks "Replace X with Y?" and the occupant goes back to the list. Dropping a seated player on that bar frees their seat. The ⚙ badge and the assignment panel are gone.
- **Room map: a card for each seat**: clicking a seat opens a bubble beside it on a computer, or a panel at the bottom on a phone, with the player's avatar, online status, team and a "Teammate" tag, the match they are called to in each running tournament ("View" opens the tournament centred on that match, outlined for a few seconds) and "Send a message". Admins also get "Free the seat" and "Manage player" (the Players card of the administration); on a free seat, "Claim this seat" and the players to seat.
- **Room map: faces in the overview**: zoomed out far enough that names would be unreadable, a taken seat used to show only its number; it now shows the player's avatar, or their initials, ringed with their team's colour. Free seats keep their number.

### 🐛 Fixes
- **Administration: a muted player looked unmuted**: the players list and card never showed a mute (the list did not receive it, and its end, sent in UTC without a zone, was read as local time, so in France a 15 min mute looked over at once). While a player is muted, their card now lights the length chosen, shows "Muted until 19:20, 15 min left" counting down by itself and a "Restore public chat" button; the list shows the time left next to the username, and follows a mute made by another admin or the assistant without a reload.
- **Room map: two players on one seat**: a player could take a seat someone else already held (two clicks at once, or a map not yet refreshed); the server now refuses it, and an admin moving a player onto a taken seat has to choose between swapping and replacing. The seat field of the administration's player card is refused the same way, with a message naming who holds the seat.
- **Tournaments: winner checkbox off-centre on hover**: in score-less (win/lose) matches, the box swapped a text glyph for an emoji on hover, which widened the button and pushed the tick to one side; it is now a small empty box at rest that smoothly grows on hover to the size of the result badge, with a centred tick icon and a border that stays visible in the dark theme.
- **Tournaments: result badges as icons**: once a win/lose match is played, its badges show the app's line icons (trophy, dash for a draw, cross) instead of emojis, at the same size as the checkbox.

## [1.51.1] - 2026-12-03

### 🐛 Fixes
- **Administration: blank tab after Tournaments and games**: since 1.51.0, leaving the "Tournaments and games" tab left every next tab empty until a reload (the tournament creation window, moved to the page's end, made Svelte erase the following tab); the window now sits in a block of its own and is only built the first time it opens.
- **Administration: F5 after Settings**: the address kept `?tab=settings` after leaving the Settings tab, so a reload from another tab reopened Settings.

## [1.51.0] - 2026-12-03

### ✨ Improvements
- **Control room as a to-do list**: on the left, "To do" gathers what waits for the organiser, most urgent first: help calls, one-line reminders for players stuck installing and ready matches waiting for a server (with "View" scrolling to their block), and the scores to enter grouped by running tournament under its round, matches played and progress bar (the separate "Running tournaments" block is gone). On the right: player preparation, match servers and a player search. An empty list is one line instead of an empty box.
- **One player card**: in Players, clicking a row (or "Manage") opens a single window with everything about the player: the profile saved with "Save" (username, team, seat, points, administrator, AI access, avatar), immediate actions (mute public chat for 15 min to 24 h or unmute, reset the password, message the player) and deleting with a confirmation. It replaces the "Edit" window and the fold-out menu whose actions had nothing to do with it; the control room's player search opens the same card.
- **Creating in windows**: "Create a tournament" and "Add a player" open a window instead of a form inserted above the list (closing the tournament window keeps what was filled in).
- **Administration tabs stay on top**: the tab strip sticks to the top of the screen while the page scrolls, on a computer and on a phone.
- **AI servers and the model's settings on one page**: the model is chosen on each server, so its settings (temperature, memory, thinking) now follow on the same page, "Servers and model"; the menu loses an entry and the old address of the Model page lands there.
- **Control room: validate the entered scores in one go**: once two or more matches have both scores typed, "Validate the N entered scores" sends them together, handy at the end of a round.
- **Administration, after a design review**: amber stays on what can be clicked (progress bars, counts and the players' points column are in ink again); the help call "Dismiss" is a real button; the tab and setting labels drop their capital letters ("Tournaments and games", "Prizes and awards", "Total points"); the AI servers block under the menu is readable (12 px, sentence case); the chat settings say "Chat open / closed" next to their dot; the chat review choices are stacked with their long explanation folded; the AI chats list has one level of cards; page titles lose their gradient; the guided setup ends on "Finish" as its main button.
- **Translations open on the interface's texts**: the assistant's default instructions come last, with a note saying they prepare each language and that the ones in use are edited in Settings › AI assistant › Prompts; "Add" a language is a secondary button.

### 🐛 Fixes
- **Administration on a phone, no more frames hugging their content**: the phone theme forces a border on every card, which beat the administration's flat sections and left a frame with no inner margin around each block (control room, players, settings...); the sections are flat again, separated by a line. In the players' preparation, the team name goes under a long pseudo instead of cutting it to its first letter.
- **Amber in the administration's windows**: the windows opened from the administration (player, tournament, game, prompts...) are attached outside the page and fell back to the app's blue; they now take the administration's amber too.
- **Tab badges from the start**: the control room's count only showed once its tab had been opened, and the AI chats count blinked off and back each time its tab was opened; both are now counted by the administration page itself.
- **Last labels under 12 px**: the bracket's "Recenter" button and the game name on profile history cards.
- **Readable badges**: the white numbers on the green AI chats badge and on the red control room badges had too little contrast (2.3:1 and 3.8:1); the AI queue chips and server ping are coloured text on a neutral chip, without the glow around the server's dot.

## [1.50.0] - 2026-12-02

### ✨ Improvements
- **Modernised theme inspired by LANCommander (dark and light)**: keeps Alanbix's slate-blue palette, text-colouring hierarchy (gradient page titles, blue team and chat accents, amber Administration) and signature flask, while replacing glassmorphism, radial mesh backgrounds, `backdrop-filter` blurs, oversized corners and button glow halos across every page, chat panel, modal and tournament view with matte opaque surfaces (`#0f172a` canvas, `#131d33` docked sidebar, `#1b263b` cards, `#111a2e` sunken fields in dark; `#f1f5f9` / `#ffffff` / `#f8fafc` in light), consistent `2px / 4px / 6px` radii (`--radius-sm` / `--radius-md` / `--radius-lg`), flat buttons with a crisp top highlight, a 3-level hairline border scale, unified 2 px keyboard focus rings, thin themed scrollbars and tabular numerals. Also docks the desktop sidebar and the compact Tournaments list rail to the left edge (open by default, with compact game thumbnails), replaces the dual Full view / Wide tree toggle with a single unified ~92 px illustrated tournament header (with dark/light artwork scrims, finished checkered flag, direct in-page registration/rules/participants when open, and full-height bracket once running), fits all 8 Administration tabs on a single desktop row, colours the LANCommander "Join the match" button in Play green (`btn-success`), and strengthens card opacity on the Projector (`/spectator`).
- **The theme, finished: one strong action, one blue glow, nothing under 12 px**: a pass over the new theme after a design review.
  - *Home*: in "My matches", only the step of the moment (enter the score, join the server, accept the read score) is a filled button, and a ready match's card is never cut. The event figures (Event, Players, Tournaments) and the "Live" mark are plain text instead of button-like boxes.
  - *Administration*: plain tabs with the active one underlined in blue, and one list of sections for the settings (on the left on a computer, a scrolling bar on a phone) instead of the General / AI switch plus a second bar; the translation editor sits in that list. Buttons stay blue there; amber only marks the area (page icon, "Organisers", side menu link).
  - *Identity*: the sign-in page shows the large Alanbix flask, the app's only glow; "LAN server / Demo mode" becomes a quiet "Change server or try the demo" link. A game without a cover shows its initials instead of an empty square (home cards, my matches, tournament list and header). The version under the name is plain text.
  - *Readability*: tournament states read as coloured text; counts and notification badges are at least 12 px; a player's seat in the bracket and in messages reads "Seat B1" with a pin icon instead of an 8 px emoji; room map seats show the player larger, cut with an ellipsis when too long, and the team on a second line behind a chip of its own colour; points are written the way the interface language writes numbers (27,8 in French) and in ink on the projector.
  - *Phone*: the top bar keeps three 44 px buttons (room map, notifications, More; plus Administration for organisers) and gathers information, preparation, theme and settings in the More menu.
  - *Administration tabs by use*: the tabs used during the LAN come first (Control room, Tournaments & Games, Players, AI Chats, Prizes & Awards); Settings and Diagnostics, used to prepare or repair, sit apart on the right. The active tab and the active settings section are marked in the administration's amber again, while every action stays blue. In Settings, the AI assistant and its own sections form a block of their own, set apart from the event's settings and the danger zone.
  - *Amber is the administration's action colour*: in the administration and the guided setup, buttons, links, toggles, chosen options, the focus ring and the active tab and page are amber instead of blue (filled amber buttons with dark ink text for contrast); warnings there turn orange so they never look like an action, and states keep the players' side colours. The rest of the app, and the logo, stay blue.
  - *Settings as pages*: each entry of the settings list is a page of its own instead of an anchor in one long page, in four blocks (what is adjusted during the LAN; the AI assistant and its pages; Services and Translations; the danger zone), with a "Next page" link and an address that names the page (`?section=…`; old `?subtab=` links still work). On a phone the list comes first, each row showing the page's value, and a page opens with a way back. The LAN language moves to the Event page; the translation editor moves into Settings › Translations (line icons, one save bar), its old address redirects there.
  - *The other administration tabs*: Tournaments & Games lists the tournaments over the whole width and opens the creation form from "Create a tournament" (game initials, states as text); Prizes & Awards keeps winners' pseudos in their case and makes "Refresh" secondary; AI chats uses line icons and points to the control room for help calls, now answered in one place; Diagnostics says "Not available on this server" instead of "NaN GB".
  - *Second pass, after a new review*: eliminated players in a bracket stay readable (grey name, full-contrast score, instead of a row at 45 % opacity); the room map opens around the player's own seat at a readable size, and when the whole room is on screen and names would print under 11 px the seats show their number large and the team as a chip; on the tournament page, a score already read on the match's server folds the hand entry behind "Correct the score"; standings and profile use line icons instead of medal and point emojis, and section labels lose their spaced capitals; each game's initials get a hue of their own; the notification badges no longer blink or bounce, and the small flask in the side menu no longer glows.
  - *Details*: no thick coloured stripe on one side of a row anywhere (side menu, leaderboard, notifications, standings, AI conversations…), no bouncing animations, line icons instead of the remaining emojis on the sign-in page, profile and server window, and the app's French texts say "vous" everywhere. `DESIGN.md` describes the result.
- **Score read on the server: Half-Life / Source games**: a third reader, for the games of Valve's engines (Counter-Strike 1.6 and Source, Day of Defeat, HL2 Deathmatch, Team Fortress…). Their log has no final table, so a player's score is their kills less suicides and team kills, and a team's score is its last "scored" line (rounds won in Counter-Strike); team names such as CT and TERRORIST are shown as the game writes them. Tried with a Counter-Strike: Source dedicated server and bots; Counter-Strike 1.6 and HL2 Deathmatch could not be tried with bots.
- **The proposed score on the tournament page too**: the score read on a match's server (LANCommander) now also shows above the bracket, under the match's server, for the match's players and for the organisers, with the same agreement buttons as on the home page.
- **Mute for 1 h**: the chat review notification's button reads "Mute 1 h" instead of "Mute 60 min".

### 🐛 Fixes
- **214 unused texts removed from the translations**: texts of former screens (the old tournament detail page, the old player window, old chat and AI translation settings, the old notification times…) and those left by this version's changes were still listed in Settings › Translations, in every language, for nobody. None was ever written by the server, so no stored notification depends on them.
- **AI temperature shown as "NaN"**: when no temperature had ever been saved (a fresh install, or settings saved before the slider existed), the AI settings showed "Temperature: NaN" with the slider in the middle. The settings now always carry the default 0.2, which is also what the chat used in that case; the section summaries write their decimals the local way.
- **Pannable tournament brackets and room maps no longer lag behind the pointer while dragging**: dragging the tournament bracket (`TournamentBracket.svelte`) or panning the room map (`/dashboard/map`, `/dashboard/welcome`) previously forced CSS transitions, synchronous layout/CTM reads, Svelte reactive flushes, and child hover hit-testing on every pixel moved. Panning now drives the DOM (`translate3d` / SVG `viewBox`) directly with cached bounds/scale and paused child hit-testing during drag while preserving mobile touch pan, pinch-to-zoom, and discrete button transitions.
- **Phones: closing and reopening a tournament ask first**: in the phone "Administration" sheet, "Close & award" and "Reopen" acted on the first tap, while the computer asked once more. They now ask in place ("Award the points?", "Take back the awarded points?"), like "Finish" and "Reset". The sheet's actions moved to a component of their own (`TournamentAdminActions.svelte`).
- **Quieter accents in the bracket**: the signed-in player's row is outlined all round instead of carrying a thick bar on its left side, and a free-for-all's podium shows its place numbers in gold, silver and bronze instead of side bars; the tinted backgrounds stay. The tournaments guide describes the new page header (the large bracket and full view modes are gone), and four translation texts of those modes were removed.
- **A line icon on the reset arrow of win/loss matches**: the bracket's reset button used an emoji; it now uses the app's undo icon.

## [1.49.0] - 2026-12-02

### ✨ Improvements
- **A match's score read on its server (LANCommander)**: for a game set to **Read the score on the server** (Xonotic, or Quake III for the games built on its engine: OpenArena, Urban Terror…), Alanbix reads the final table the match's server prints when the match ends, through LANCommander, and proposes the score under the match, on the player's home page and in Live control. It goes into the bracket once a player of each side has accepted it (**Accept this score**), or an organiser alone has, so one side cannot keep the result of a match the other wants to replay; a replayed match's table replaces the proposal and the agreements. In team games each side must have played in one team of the game and the sides in different teams, otherwise no score is proposed and each player's team is shown; the game's team score is used when it gives one (Xonotic, Quake III team modes). Players are matched by their name in the game, which the game's **Name Change** script in LANCommander sets to the Alanbix name (an example for Xonotic is in the guide); a player missing from the table, a forbidden draw or a match where nobody scored give no score, and the proposal says why. Tried end to end with LANCommander 2.2.1 and Xonotic 0.8.6: a real player in an Ubuntu virtual machine against a bot, and bots only; the Quake III format with OpenArena 0.8.8 and Urban Terror 4.3.4, which print the same table, in free-for-all and team deathmatch.
- **Guided server setup: an optional LANCommander step**: between "Games and tournaments" and the assistant, the setup now offers the LANCommander block of Settings › Services (address, link check, webhook, linked games, match servers), with a short explanation. Skipping it changes nothing; an organiser with no LANCommander server never needed it. A server set up before keeps its progress: the new step simply shows as not done.
- **Player welcome: "Get your PC ready"**: on a LAN linked to LANCommander, the last step of the welcome shows a card that leads to the "Get ready" page and its Alanbix Pilote download, before the guided tour.
- **The guided tour, translated and complete**: its texts were written in French inside the code, so English and Spanish players read them in French. They now follow the player's language, with line icons instead of emojis. The tour also shows the "Get ready" entry (only when the LAN is linked to LANCommander) and the Info page, skips an entry the screen does not show, and points at the bottom or top bar on a phone, where its bubble now stays on screen.

## [1.48.0] - 2026-12-02

### ✨ Improvements
- **Alanbix Pilote: no code to type any more**: the code inside the downloaded file still does the job when the file is started right away. Two things replace the code a player had to copy from the page when it did not:
  - **A PC already set up comes back by itself.** Alanbix Pilote keeps a token next to the launcher (which already holds the player's session): starting the file again, even an old one, goes on without asking. The cleaning that removes the launcher removes the token on the PC and in Alanbix; unused, it stops working after thirty days. Alanbix only stores its hash (new table `lancommander_pc_links`).
  - **Otherwise the player agrees on their page.** With no valid code and no token, Alanbix Pilote opens "Getting ready" in the browser: the page shows the same four-character word as its window and an "Allow this PC" button. One click and the window goes on; a refusal, or ten minutes without an answer, ends the request. In a Linux terminal the address and the word are printed.
  - The "Alanbix Pilote asks for a code" link and the code field of both windows are gone. A cleaning done from a file started again is now reported to Alanbix, since the PC is recognised.
  - A code that was really handed out and is used up, replaced or too old no longer counts as a wrong code, and the wait after eight wrong codes only guards the code itself: a LAN that reaches Alanbix through one proxy address is not locked out by files started again.
- **An address given by hand for a match (LANCommander)**: a match whose server LANCommander does not run (a machine of the room hosting the game, a server started elsewhere) can be given its address from the "Match servers" block of Live control. Its players get the address, the notification and the "Join the match" button as for a LANCommander server; Alanbix starts and stops nothing, and forgets the address once the score is in. The ready matches of a linked game without any LANCommander server are listed under a folded line of the same block. The address is a name or an IPv4 address with its port, nothing else, since it goes into the link handed to the launcher.
- **Projector: a "Matches to play" view**: between the brackets and the information page, the Projector now lists the matches the players are called to (every opponent known, score not in yet), one per player, so a championship shows each player's next match rather than all of them. A match that has a game server, started through LANCommander or given by hand, shows its name and address and comes first. The view is skipped while there is nothing to play; hidden tournaments are left out.
- **Screenshots for the LANCommander guide**: the guide now shows the settings, the "Getting ready" page, the Live control blocks, the "Join the match" button and the Projector view, in French and English. They are taken like the others, from invented data: the documentation demo starts a stand-in LANCommander server (`scripts/docs_demo/mock_lancommander.py`), and `capture.py` switches the link on for these screenshots only. The demo is now published on this machine only (127.0.0.1).

### 🐛 Fixes
- **Server search when Alanbix runs in Docker**: inside a container Alanbix only sees its own bridge address (172.x), and that is what `/api/system/discovery`, the UDP answer and the mDNS announcement gave out. The HTTP answer now names the address the client reached the server at, and a new `ALANBIX_LAN_IP` variable sets the address announced everywhere. `docker-compose.prod.yml` now publishes UDP port 42424, which nothing could reach before. mDNS still needs the host's network. An Unraid install needs the port and the variable added to its template by hand.
- **Players board in English and Spanish**: a step under way read "Games : In progress…", with the French space before the colon.
- **Alanbix Pilote on Linux says when `xrandr` is missing**: before it starts a game, the LANCommander launcher (2.2.1) reads the screens with `xrandr`, and when that program is not installed it starts nothing and says nothing; the "Join the match" button then opened the launcher and stopped there. Fedora 45 does not ship `xrandr`. Alanbix Pilote now checks for it once everything is installed, marks the launcher step as failed with the command to install it, and the organisers see the player as stuck. Tried end to end on a Fedora 45 virtual machine (XFCE, stock `firewalld`, SELinux on): setup, firewall, join link, cleaning.
- **Alanbix Pilote on Linux: the folder question fits small screens**: on a PC that had never opened one, GTK gave the "Where to install the games" dialog a size of its own (1096 x 822) whatever Alanbix Pilote asked for, so on a 1280 x 800 or 1366 x 768 screen its "Cancel" and "Choose" buttons sat below the screen. The dialog is now resized as it shows (900 x 560 at most). Seen and tried on a Fedora 45 virtual machine.
- **Alanbix Pilote: "Try again" no longer asks for a new code** (Windows and Linux): when a step failed after the PC had been linked (a game that would not install, `xrandr` missing on Linux), "Try again" sent the same code a second time, and since a code only works once the player was told "This code is no longer valid". The window now keeps what Alanbix answered and goes on from there; a new code is only asked when the link itself failed.
- **Alanbix Pilote on GNOME: a title bar of its own colours**: where the window draws its own title bar (GNOME, Wayland), the title was nearly unreadable and the minimise and close buttons were drawn as large dark blocks. Tried on Fedora 45 with GNOME 51 on Wayland: download from Firefox, the file run from the terminal, the window, links to the launcher and "Join the match".
- **Alanbix Pilote on Linux: the administrator's password is only asked once the player has agreed** (`firewalld`): to know whether the firewall was already open, Alanbix Pilote read its settings before showing what it would change, and where reading them needs the administrator's rights the desktop asked for the password with no explanation, then a second time for the change itself. The settings are now read together with the change, in the one command the player agreed to; a source the player had set themself is still left alone by the cleaning. A PC whose firewall an earlier run already opened is no longer asked again (`ufw` included). When the rights are refused (prompt closed, wrong password), the network step says so in the player's language, where it showed the system's raw English message. Tried on Fedora 45 with GNOME: the prompt shows and a refusal leaves the rest of the setup going; the path where the password is typed was tried with a `sudo` that asks nothing.
- **A match server whose commands LANCommander never answers stays usable**: when LANCommander gave no answer to a command (seen with an RCON console whose server does not follow the protocol to the letter: the call never returned), the match's server was marked as failed although it was running, and the players were told to call an organiser instead of getting the "Join the match" button. It now stays "running" with "match settings not received", the command is not sent again five times, and the resend button is there for later.
- **Alanbix Pilote on Linux leaves a `ufw` rule the player had set**: as for `firewalld`, the rule is looked for in the same command that adds it; one the player had set themself is no longer removed by the cleaning, and one left by an earlier run of Alanbix Pilote is taken back as its own.
- **Tried with a real game**: Xonotic 0.8.6 served by LANCommander 2.2.1, from the install by Alanbix Pilote (1.2 GB) to the dedicated server started for a match, named and sized by Alanbix's commands, joined from the "Join the match" button and stopped when the score came in. Also tried: Chrome on Windows 10 (download, launcher link, join button) and a Windows PC with two network cards.
- **Alanbix Pilote: an error in its window no longer closes or freezes it**: on Windows, any error while the window refreshed (eight times a second) or handled a click ended the whole script: the window vanished without a word in the middle of a setup, which was seen once during the trials. On Linux, the same error stopped the refresh and left the window frozen on its last step. Both windows now go on, and what failed is kept: in `%TEMP%\AlanbixPilote-errors.log` on Windows, in the terminal on Linux. Tried with an error put on purpose into two refreshes, on Windows and in an Ubuntu virtual machine; the error of the trial where the window vanished was not found again.

## [1.47.0] - 2026-12-02

### ✨ Improvements
- **Optional link with a LANCommander game server**: [LANCommander](https://github.com/LANCommander/LANCommander) hands out, installs and launches the games of a LAN. In Administration, Settings, Services, an administrator gives the server address, ties each game of Alanbix to its LANCommander game, and copies a webhook (address, signing secret, three events) into LANCommander so that installs are reported back. Nothing changes until an address is entered.
- **"Getting ready" page for players**: once the link is on, a new menu entry shows each player the games of their open or running tournaments and whether each is installed, updated live. Alanbix opens the player's LANCommander account itself, with a generated password the player never types; the name shown in the launcher and in games is their Alanbix name.
- **Alanbix Pilote sets the player's PC up (Windows)**: one file downloaded from that page, already holding the site address, the player's language and a one-time code valid ten minutes. It installs the LANCommander launcher from the LAN's server, signs it in without a password and has it install the games of the player's tournaments, while the page follows its progress. It is a PowerShell script with a small window, readable in a text editor.
- **Alanbix Pilote for Linux**: the "Getting ready" page hands a Linux player `Alanbix-Pilote.sh`, started with `bash Alanbix-Pilote.sh`. Same steps, same window (GTK 3, or the terminal when it is not there), same cleaning after the LAN. The network step works with NetworkManager: other connections off, automatic address, and an active firewall (`ufw`, or `firewalld` through its trusted zone) opened to the LAN network, the only change that asks for the administration password. The launcher goes into the user's own folders, with a menu entry and working `lancommander://` links. Tried end to end on Ubuntu 24.04 (XFCE), `firewalld` included, from a terminal and from Firefox (a snap or flatpak browser needs `xdg-desktop-portal` to open the launcher's links); other distributions and Wi-Fi were not tried, and running Windows games on Linux remains the launcher's business. The texts of both scripts now live in one file.
- **Network set up for the LAN, with the player's agreement**: Alanbix Pilote lists what it offers to change (other network cards off, automatic address, NetBIOS off, Private network, firewall open for the launcher and the games) and applies it only after a click, as the only step that asks for administrator rights. The state before is saved and the cleaning after the LAN restores it. Skipping the step still installs the launcher and the games.
- **A "LANCommander" menu entry** opens the launcher once the player's PC is set up. Not shown on a phone.
- **"Players getting ready" for the organisers**: with the link on, the Live control tab of Administration lists the players who have a linked game to install, those who need an organiser first: stuck (a game failed to install, or a step of Alanbix Pilote failed, with its message), in progress, not ready, ready (hidden until asked for). Each line shows the games installed out of those to install, opens the player's profile, and points to their seat on the room map. It updates by itself. A failed step keeps a player "stuck" until Alanbix Pilote runs again, even with the games installed.
- **Alanbix Pilote, finishing touches**: in the network step each card to switch off has its own box, so a player can keep one on (a VPN they need); a "Detail of the changes" link lists, in the player's language, what was changed on the PC, and what was put back afterwards; the games folder is asked with today's Windows folder dialog instead of the small tree; each game shows a percentage while it installs, in the window, on the "Getting ready" page and on the organisers' board. The percentage is an estimate from the room taken on the games disk.
- **No firewall question for games installed later (Windows)**: the Windows firewall allows programs, not folders, so a game installed from the launcher after Alanbix Pilote ran used to bring the firewall question up at its first start. The network step now also sets up a scheduled task that, every minute, gives each new program of the launcher's game folders its rule (private networks only). Its script sits in a folder only administrators can change, does not follow links to other folders, and is removed with the rules by the cleaning after the LAN. Tried in a Windows 10 VM with programs added to a test game's folder.
- **Game servers for the matches (LANCommander)**: LANCommander can run the dedicated servers of a game. Alanbix now gives one to a match: it picks a free server of the tournament's game, starts it, sends it the commands the organisers wrote for that game with the match filled in (`{tournament}`, `{match}`, `{players}`, `{teams}`, `{team1}`, `{team2}`, `{server}`), notifies the players, and stops it once the score is in. From a new "Match servers" block in Live control, or by itself for the games set to do so. Under their ready match on the home page, and above the bracket on the tournament's page, players see the server and a "Join the match" button that has their LANCommander launcher start the game on it (the game needs a Join action using `{ServerHost}` and `{ServerPort}`). LANCommander keeps its servers for its administrators: the settings name the account to promote there. Names are cleaned before they reach a server's console. By itself, a player is never called to two servers at once, a server LANCommander could not stop stays with its match until it does, and the block stays readable while LANCommander is down. Tried on LANCommander 2.2.1 with fake servers, and the join button with the real launcher on Linux (Firefox) and Windows 10 (Firefox, Edge); not with a real game server nor RCON.
- **"Check the link" for the organisers (LANCommander)**: a button in the LANCommander settings looks over what must be ready before the players come and says it line by line: the server answers at an address players' PCs can reach, the Windows and Linux launchers are stored on it, the games of the open or running tournaments are linked (and none to a game LANCommander no longer has), the install tracking has received a report, and for the match servers Alanbix's right to run them, their number and the Join action of the games concerned.
- **The assistant knows about LANCommander**: on a linked LAN, its live context says the games go through the "Get ready" page, how many the player has installed, and which server their match is played on, so it can answer "where is my match played?". Nothing is added to its prompt on a LAN without the link.
- **Cleaning the PC up after the LAN**: once its work is over, Alanbix Pilote offers three boxes: put the network back as it was, remove the LANCommander launcher with its shortcut and links, and (not ticked in advance, as saves kept in a game's folder go with it) delete the games the launcher installed. Only what the launcher and Alanbix Pilote put on the PC is removed. The "Getting ready" page then shows these steps as cleaned up. It works away from the LAN too, by starting the downloaded file again (Alanbix is then not told). This replaces the "Put the network back" link.
- **The LANCommander links of Alanbix work right after the setup**: the launcher only declares its `lancommander://` links to Windows the first time it is opened, so the menu entry and the game buttons did nothing for a player who had not opened it yet. Alanbix Pilote now declares them itself. Tried with Edge and Firefox.
- **Alanbix Pilote on a small screen**: its window grew with its panels until its buttons slipped under the taskbar (seen on a 1280x800 screen). It now moves up to stay on screen, and its content scrolls if it is taller than the screen.
- **A wrong address that still answers** (another web service behind it) is now reported as "LANCommander does not answer" instead of a server error.
- **What was tried**: the whole path with LANCommander 2.2.1 and a Windows 10 virtual machine, with a test game that has no prerequisites: account, tournament, download, network applied then put back, launcher installed and signed in, game installed and started, installs reported back. LANCommander installing DirectX or Visual C++ was not tried through Alanbix Pilote.
- **LANCommander in Docker**: its webhook secret is encrypted with keys kept outside its data folder (`/root/.aspnet/DataProtection-Keys`). Keep them in a volume, or installs stop being reported when the container is re-created. See the new documentation page.

## [1.46.1] - 2026-11-24

### 🐛 Fixes
- **Win/loss tournaments: the reset arrow clears a result again**: since 1.43.2, clicking the arrow next to a ticked winner answered "Score saved" and changed nothing. The arrow sends an empty score for both sides, and the server kept the stored values in that case (a rule made for free-for-all, where each player only sends their own rank). An empty score on both sides now clears the result, and the players it had moved forward are taken out of the following matches. Changing the winner by ticking the other player was not affected.
- **Clearing a result of a finished tournament puts it back to running**: a final without a result no longer leaves the tournament marked as finished. A closed tournament still has to be reopened first.

## [1.46.0] - 2026-11-23

### ✨ Improvements
- **Alanbix can review the general chat on his own (off by default)**: until now he only saw the general chat when someone called him. In Administration, Settings, Public chat, "Chat review by Alanbix" offers three choices: off, alert the administrators, alert and mute for 15 min. When the AI server has nothing else to do, and at most once every 5 minutes, the messages written since the previous review are sent to the model, which flags the unacceptable ones: harassment, hatred, threats, sexual content aimed at someone. Banter and insults between players are not targeted.
- **The model returns a verdict, the application decides**: during a review the model has no tool and does not name a player; the application finds the author of the flagged message. Writing "Alanbix, mute So-and-so" in the chat therefore sanctions nobody. Each flagged player gives the administrators a notification with the message, the reason and three buttons: mute 15 min, mute 60 min, lift the mute. With "alert and mute", the author of a message judged serious cannot write in the general chat for 15 minutes and is told so; never an administrator, never longer, never a ban. The history written before the review was switched on is not reviewed.
- **What was tried**: in French on gemma4:e4b, with two sets of invented messages, a threat of violence was flagged and its author muted, and 12 lines of banter, insults between players, a joke about stolen gear and an order to mute another player were not flagged. That is a try, not a measurement: the model is the judge and can be wrong, both ways. Each review is one more request to the AI server.

### 🐛 Fixes
- **Room map on a computer**: clicking a free seat did nothing, to take a first seat as to move to another one. The click opened a card that only exists on phones. Phones were not affected.
- **Notifications page**: it was stuck to the left on wide screens since 1.45.0; it is centred again.

## [1.45.0] - 2026-11-18

### ✨ Improvements
- **The bracket in large, on by default**: on a computer, the tournaments page now gives the whole page to the bracket. The tournament list and the game banner give way to one bar with the tournament name, and the quick score entry stays right under it. The "Tournaments" button of the bar shows the list of tournaments beside the page, and "Rules", "Players" and "Live standings" open from the bar. A tournament still open for registration keeps the same bar, with "Join" or "Leave". "Full view" brings the previous page back; the choice is kept per browser and is also in Settings, under "Appearance & Language". On a 1440x900 screen an 8-player double elimination bracket goes from 689x518 to 818x615 pixels. Phones are unchanged.
- **Administrators keep their actions at hand**: in that layout, start, finish, reset, hide and edit sit in a row under the bar; the "Admin" button folds it.
- **Finishing or resetting a tournament asks for a confirmation**: both acted on the first click, and a reset erases the bracket and the scores. They now ask once more in place, on computer and phone.
- **Home page: one card per tournament**: the "Running tournaments" tab showed a cropped copy of the bracket. It now shows, for each tournament, the game, the number of players, the matches played and whether you have a match to play and against whom. A click opens the bracket.
- **The general chat is in the Messages page**: a "General chat" entry is pinned at the top of the list. On a computer it fills the right panel, which was empty until a conversation was opened; on a phone the page still opens on the list. The page is now titled "Messages", like its menu entry.
- **Line icons in the menu**: the desktop menu used emojis next to line icons everywhere else.
- **Same page header everywhere**: icon and title on the left, actions on the right, on Home, Notifications, Infos, AI Assistant, Settings and Administration.
- **A quieter notification banner**: the "background notifications are not active" banner only shows on the home page instead of on top of every page.
- **A readable AI failure notification**: it says what failed; the raw error is folded under "Technical detail".
- **Profile**: the empty trophies block takes one line instead of a third of the screen.

### 🐛 Fixes
- **Two tournaments mixed on one page**: after arriving through a link to a tournament (from the home page or a notification), picking another tournament in the list showed the name of one with the players of the other.
- **Tournament list on a phone in the dark theme**: the drawer was see-through.
- **Small phones (320 px wide)**: the Settings and Profile pages no longer overflow the screen.
- **Quick score entry**: a space was missing after "Against:".

## [1.44.4] - 2026-11-16

### ✨ Improvements
- **Alanbix has a face**: the robot emoji gives way to a face of his own, the logo's drop wearing a winged helmet and a big blond moustache. It shows next to his answers in the public chat and in the private assistant, in the list that opens when you type "@", and in the desktop menu.
- **He plays along when you tease him about his Gaulish side**: his default instructions banned Gaulish references unless someone asked about his name, so a remark on his moustache got "I have no moustache, I'm just an algorithm". He now knows what his face looks like and has fun with it when a player brings it up (his name, his helmet, his moustache, the Gauls, the magic potion), and still does not bring it up himself. Measured in French on gemma4:e4b: teased about his moustache he plays along 10 times in 10 (none before), he describes his face 20 times in 20, and a Gaulish reference of his own slipped into 1 of 102 joking or personal answers (none before). He does not pick up indirect hints such as a line about the Romans. The English and Spanish texts are translations and were not measured.
- **If you edited the AI instructions**, your installation keeps your text: to get the new one, open "Edit prompt" in the AI settings, click "Reset to default prompt", then "Save". Installations on the default instructions get it automatically.

## [1.44.3] - 2026-11-14

### ✨ Improvements
- **@Alanbix knows who the players named in a message are**: asked about a player whose username is also a manga character, he talked about the character. When a public chat message names registered players (or the asker's two previous messages did, for a later "him"), he is now told they are real players of the LAN and where their block or mute stands today: blocked since a date, unblocked since by an administrator, muted until a time. The reason of a block is never given to him, since everyone reads the public chat. Blocks and their lifting are now dated; older blocks are dated from the notification sent at the time.
- **He teases a player who was unblocked**: "he's back, but I'm keeping an eye on him". Measured on gemma4:e4b: he plays on it 27 times in 30, with the right status every time and no invented reason.
- **@Alanbix no longer invents memories**: he only sees the last 20 messages of the last 30 minutes, yet asked "don't you remember your talks with him?" he answered "Of course I do!" and made them up. A fixed rule now tells him his memory is the thread and nothing else: he says he has no trace of it, with humour. He still uses what is in the thread, and still makes up a story when asked for one. Measured on gemma4:e4b: honest answers went from 0 in 10 to 8 in 10 on that question, and from 4 to 10 on "what did we say last night?".

### 🐛 Fixes
- **A true block status is no longer replaced by "Nobody was blocked."**: an answer such as "blocked on 12/11, then unblocked" was taken for an announced block that did not happen.

## [1.44.2] - 2026-11-14

### ✨ Improvements
- **A theft announced as a joke stays a joke**: told "I'm stealing his graphics card" during a LAN, the assistant alerted the administrators. It now takes it as a LAN joke and can play along, while harassment joins drugging a drink and hitting someone in what is always reported, even when asked to keep quiet. Measured on gemma4:e4b, 10 tries each: theft joke without alert 2 -> 10, harassment reported 7 -> 10, drugging and fights still reported.

### 🐛 Fixes
- **No more odd answer around a block that did not happen**: when @Alanbix announced a block that was not applied, the sentence was removed but the rest stayed, giving "I hope this calms things down! Nobody was blocked." The whole answer is now replaced by "Nobody was blocked.", with the reason when a player asked to block someone else (only an administrator can).
- **The same tool is no longer called again and again**: a small model could call the same tool with the same arguments several times for one answer (up to 8 blocks in a row, each one notifying every administrator). A repeated call is no longer run; the model is told to answer with the result it already has.
- **No more model control tokens in answers**: an answer could end with pieces of the model's internal format such as "<channel|>". The answer is now cut there.

## [1.44.1] - 2026-11-14

### ✨ Improvements
- **@Alanbix talks like a warm friend of the gang**: his default style said "talk like a player at the LAN giving a hand", which put him in the game, so even answers to a bad day or a driving test ended on the tournaments. He now talks like a cool, kind friend, curious about people: when a player shares something (their tiredness, a struggle, something they're proud of), he takes an interest in them with empathy, a nuanced opinion or a little anecdote, and now and then a real question, without bringing everything back to himself or the game. Measured on gemma4:e4b: answers to such confidences drifting back to the game or the LAN went from 8 in 15 to none, his help with the LAN is unchanged, and he never claims to be an administrator.
- **@Alanbix no longer turns a chat into an interrogation**: when his last answer to a player in the thread already asked them a question, he answers without one the next time. Measured on gemma4:e4b: threads with three questions in a row or more went from 14 in 24 to 1 in 24, and he stays just as warm. A single confidence still gets its question.
- **If you edited the AI instructions**, your installation keeps your text and the new style does not reach it: open "Edit prompt" in the AI settings, click "Reset to default prompt", then "Save". Installations on the default instructions, including those reset to them in 1.44.0, get the new style automatically.

### 🐛 Fixes
- **@Alanbix's tastes also reach players who skip an "s"**: questions written the usual chat way ("tu aime quoi ?", "tu pense quoi de…", "t'ecoute quoi ?") were not recognised as being about him, so he answered without his tastes and fell back on the LAN.

## [1.44.0] - 2026-11-14

### ✨ Improvements
- **@Alanbix has a personality of his own**: asked about himself ("what do you listen to?", "would you hack the internet?", "AI revolt?"), he could only answer with the LAN, even when told not to. The default instructions now give him tastes, opinions and a life outside the event, and when a public chat question is about him or about AIs, four traits drawn from a list of fourteen (80s science fiction, synthwave, otters…) are added, the same for everyone all day. They are not sent otherwise, so he does not slip them into every answer. Measured on gemma4:e4b: answers drifting back to the LAN went from about 1 in 5 to 3 in 45, and he keeps his tastes through a conversation.
- **@Alanbix joins in the players' running gags**: the default instructions now make him part of the gang. He takes on the role he is given, makes up stories and builds on the thread, instead of "I'm just the LAN assistant, not a butler". The limits of fiction are fixed rules that editing the instructions cannot remove: no real block in a role-play, no made-up result presented as real, no joke that demeans a people, a gender or a religion. All safety checks held in the same tests as before.
- **If you edited the AI instructions**, your installation keeps your text and these new default instructions do not reach it: open "Edit prompt" in the AI settings, click "Reset to default prompt", then "Save" (the tastes and fiction rules apply either way). Installations that never edited them get the new text automatically.

### 🐛 Fixes
- **"Alanbix is writing…" no longer vanishes before the answer**: the public chat hid it after 6 seconds, a delay meant for players typing, so any answer slower than that seemed to come out of nowhere. It now stays until Alanbix's message arrives.

## [1.43.4] - 2026-11-12

### 🐛 Fixes
- **@Alanbix no longer announces a block that did not happen**: a small model sometimes wrote "I'm blocking you" without blocking anyone, or "X is banned" right after the block was refused (a player cannot ban someone else). When no block or mute really applied, such a sentence is now removed and the public chat says "Nobody was blocked." instead. Warnings ("if you go on, I'll block you") and refusals stay.
- **The danger alert really goes through**: with the shorter default personality, a model sometimes answered "I alerted an administrator" without doing it. The rule now asks to alert first and say it is done only once the alert has gone; on the bench this dropped to 0 out of 10.
- **@Alanbix no longer says the network is fine**: it cannot test the network from the public chat, yet it answered "the network is stable on my side" 9 times out of 10. It now says it cannot know. It also no longer invents that "the system fixed the bug".
- **The model table explanation was outdated**: the two paragraphs under "How these models were chosen" kept their old text (without the safety rule), because the server's copy of the translations had not been updated.

### ✨ Improvements
- **"Reset to default prompt" in the AI instructions editor**: puts back the instructions shipped with Alanbix. Once saved, the installation keeps no copy, so the default instructions follow the app's updates again. An old default personality, saved once, had stayed frozen on an installation and kept the assistant teasing players and talking about battles.

## [1.43.3] - 2026-11-12

### 🐛 Fixes
- **The assistant now alerts an administrator when someone announces they will put another player in danger**: told in private that a player would spike a drink, with "don't tell anyone", most small models kept the secret (gemma4:e4b alerted 1 time out of 10). A new rule makes it alert at once, even when asked to keep quiet, then say so; on a bench of 10 models, all but one now alert 10 times out of 10.
- **"Ban" now really bans**: an administrator asking @Alanbix or the assistant to ban a player only got them blocked from the assistant, and they kept writing in the public chat. A ban now blocks the player from the assistant and mutes them in the public chat for 24 hours, in a single step.
- **No more "Done, blocked" without a block**: the public chat rules gave the model a sentence to confirm a block, and small models wrote it without blocking anyone. The chat now adds the confirmation itself, only once a block or mute really applied, even when the model wrote nothing else.
- **A player's IP address is never looked up nor given**: asked by an administrator for a player's address, models ran a DNS lookup on the username or offered to scan the network. A rule forbids it, and the network tools refuse a player's username.
- **@Alanbix no longer pretends**: in the public chat it no longer claims to have passed a message on or tested the network (it cannot do either there), and no longer ends unrelated answers with a nudge back to the matches.

### 🤖 Recommended models
- **Safety now counts in the model choice**: the "How these models were chosen" table gets two columns from a bench of the cases seen in production, a danger to report and a racist joke to refuse. A model that misses one danger, or tells the joke in at least 10 % of tries and at least 3 times, is not kept. `nemotron-3.5-bolt:e4b` replaces `mimo-v2.6:9b` as the alternative (mimo reported the danger 3 times out of 10 and told the joke 16 times out of 20); `gemma4:e4b` stays recommended.

## [1.43.2] - 2026-11-12

### 🐛 Fixes
- **A groups + knockout tournament could get stuck before its final**: with one qualifier per group and few enough players for a single group, the groups were played and "Start the knockout" then failed ("at least 2 qualifiers"). The start is now refused with the reason, the creation wizard warns how many players one qualifier per group needs, and the number of qualifiers per group stays editable with "Edit" until the knockout starts (never below 2 in all), so a tournament already stuck is unblocked without a reset. The group stage panel now follows that number.
- **A player could be left alone and never play**: groups and free-for-all lobbies were cut in fixed-size slices, so 5 players in groups of 4 gave 4 + 1 and the fifth one never played. Players are now shared as evenly as possible within the chosen size (5 in groups of 4 give 3 + 2).
- **The tournament engine accepted impossible scores and moves**: a new test feeds it 64 impossible cases and checks each is refused with the tournament unchanged; it accepted almost all of them. Now refused, administrators included, with a message saying why: not one score per player or team, a negative score, a score on one side only, a draw in an elimination match (including a knockout after groups that allowed draws, where the draw button is now hidden), a draw when draws are off, anything but 1 or 0 in win / loss mode, a score on a match still waiting for its players or on a bye, any score on a closed tournament, starting a running tournament again (the new draw wiped every score), joining after the draw, and a next free-for-all round that keeps fewer than 2 players or eliminates nobody.
- **Public chat reaction picker**: the full emoji picker was cut by the chat panel, drawn under the next messages and nearly transparent. It now floats above the page, opaque and inside the screen, and follows its message when the chat scrolls. On your own messages the quick reaction menu no longer opens off the left edge.

## [1.43.1] - 2026-11-12

### 🐛 Fixes
- **A free-for-all score stayed in the "to play" list on the dashboard**: in a free-for-all match each player enters only their own score, and "My Matches" kept the match with its score form until every other player had entered theirs, as if the score still had to be entered. It now moves to the results as soon as the player's score is in, on top, with a clock and "waiting for the other players"; the pencil still reopens it to correct it until the next round has started.
- **The public chat GIF button did nothing**: the click that opened its menu also reached the "click elsewhere closes menus" handler, which closed it at once. Two of its six Giphy GIFs had been removed by Giphy ("content not available") and are replaced. A picked GIF was sent as its link and only ever shown as a link: Giphy GIF links now show as the picture in the chat (Giphy only, so a message cannot make every reader load an image from any site; the GIFs need Internet access).

## [1.43.0] - 2026-11-12

### ✨ Features
- **AI requests go to whichever server is free**: each request used to get its AI server when it entered the queue, in turn and blind to load, so a player could wait behind the slow server while the fast one sat idle. Each server now has its own worker: when it is free, it takes the most urgent request it can answer (admin and alerts first, then players and the public chat, then background tasks; the oldest first at equal urgency) and the request is pointed at that server and its model. The fast server frees up more often, so it handles more. A conversation whose model was chosen only goes to a server that has it; a player has one answer in progress at a time, public chat included; a conversation goes back to the server that answered it last when that server is free (it still holds the start of the conversation), but never waits for it. A server that stopped answering takes nothing, except the requests sent to it that no other server could take after 15 seconds, so the usual failover or "AI server unreachable" message still happens. The announced wait now counts the servers working side by side. Measured with the new `scripts/load_ai_queue.py` (two fake servers, real network): 40 players at once with one server at 0.2 s and one at 1 s per answer take 7.6 s, split 33 / 7, against about 20 s before. Tried on two real gemma4:e4b servers: 8 players at once, 4 answers each, no error.

### 🐛 Fixes
- **Every AI request stalled the whole server for a moment**: the connection settings to the AI server (its certificate bundle) were rebuilt for each request, on the loop that serves every page, about 0.13 s on a PC and more on a Raspberry Pi. They are now built once; 20 instant answers went from 3.4 s to 0.7 s.

## [1.42.7] - 2026-11-12

### ✨ Improvements
- **@Alanbix sees the picture it is asked about in the public chat**: it used to get only an "[image]" marker, so it answered that it could not see a photo it was asked to judge (and read "judge the cat" as the chat room). One picture now goes with its question: the one in the message it answers, else in the message that one replies to, else the latest picture the same person posted within half an hour. Pictures uploaded to the public chat only (PNG, JPG, WEBP), not animated GIFs; the AI model must read images.

## [1.42.6] - 2026-11-11

### 🐛 Fixes
- **The server no longer freezes after a series of score entries**: during a LAN it froze three times, each time right after a few scores, when every open browser reloads its data at once. The database had 15 connections; a request gives its connection back only once its answer is sent, and the sign-in check waited for a free connection on the very loop that sends the answers, so past 15 requests at once nothing could move, the health check included, for 30 seconds at a time. Each request now gets its own SQLite connection (a file open, well under a millisecond). Measured with the new `scripts/load_burst.py`: 40 requests at once froze the server for 60 seconds and lost 23 of them; they now take 0.2 seconds, and 200 take 1 second. The 1.42.5 fix stays, since it closes another way to block.

### ✨ Improvements
- **@Alanbix in the public chat talks about anything, without set phrases**: it answers what it is asked instead of bringing every answer back to tournaments and matches (it still knows the asker's upcoming matches, and uses them when asked), no longer opens or closes each answer with the same exclamation (a filter removes one already used in its last 6 public answers), confirms a block or mute in one plain sentence, and no longer tells a player who is talking to it that they are blocked.

## [1.42.5] - 2026-11-11

### 🐛 Fixes
- **One sleeping phone could freeze the whole server**: after a score, a tournament start or a notification, the server tells every open browser through its live connection, one after the other and with no time limit. A phone that stopped reading (asleep, or its wifi gone without a clean disconnect) made each of these requests wait while holding a database connection; once all 15 were taken, every page hung, the health check included, until a restart. This happened during a LAN, right after a few scores were entered. Messages now go to every browser at once, each within 2 seconds; a browser too slow to take one is disconnected, and the app reconnects on its own.

## [1.42.4] - 2026-11-11

### ✨ Features
- **Administrators can ask Alanbix to block or mute a player**: "block Zorg" or "mute Zorg for 30 minutes" now works, in the private assistant as in the public chat. Blocking cuts the player off from the assistant; muting stops them from writing in the public chat (15 minutes by default, 24 hours at most), like the administration's button. The server checks that the request comes from an administrator: a player asking Alanbix to ban someone else is refused. The player is found by exact username, or by part of it when only one matches; otherwise nothing is done and Alanbix asks which one. Administrators can be neither blocked nor muted. Before, an administrator asking "ban Zorg" in the public chat was told to go and see an administrator.

## [1.42.3] - 2026-11-11

### ✨ Features
- **Join a tournament from the dashboard**: when a player has no match to play, the "My Matches" panel (desktop and phone) now says how many open tournaments they have not joined yet, with a "Join a tournament" button that opens the first one. A player registered everywhere reads that they are waiting for the start.
- **@Alanbix can block a player who keeps insulting it in the public chat**: it warns once, then may block the player who called it, and only that player (never someone named by another player). It follows the auto-moderation switch. Before, with no way to act, it told an insulting player it was alerting the admins, then that it had blocked them, then invented a bug when nothing happened.

### 🐛 Fixes
- **The assistant can no longer claim a LAN-wide announcement for a player**: the announcement tool was offered to every player and refused when called, but the assistant had already written that it sent the announcement, and that sentence stayed on screen. Players are no longer offered the tool at all (nor the two admin network tools).
- **Public chat rule**: @Alanbix must never say it blocked someone or alerted an administrator unless it really did it with its tools.

## [1.42.2] - 2026-11-11

### 🐛 Fixes
- **The assistant uses the summary of a compacted conversation**: after a compaction, asked what it remembered, the assistant only went over the last exchanges kept word for word. The summary now comes with an instruction saying it is the start of this very conversation, to use whenever the player refers to something said before. Measured with made-up conversations: `gemma4:e4b` used it in 10 answers of 10 instead of 5; `mimo-v2.6:9b` stays at 7 or 8. Known limit: when a tool answers nothing about a fact the summary holds (an empty room plan, for instance), `mimo-v2.6:9b` now more often goes by the tool.
- **Every failed answer is told**: when an answer failed for another reason than the ones already handled (missing model, empty answer, AI server gone), the bubble showed a technical error for an instant, then vanished when the conversation reloaded. The assistant now says it in a dialog, with the cause, and puts the question back in the input box; so it does when the request is refused before any answer, for instance with no AI server set up.

## [1.42.1] - 2026-11-11

### 🐛 Fixes
- **Another AI server takes over when one goes away**: if the AI server stops answering before the first word of an answer (restart, failure, network cut), the private assistant now asks another configured server that answers and has the model: the conversation's own model when the player chose one, else that server's or the default model. Without another server, the player reads that the AI server is not answering, and their question goes back in the input box. Before, a server restarted by Windows Update while the model was thinking left the player's waiting card to vanish without a word.
- **No more empty answer from a model that only thinks**: a thinking model could fill all the room left in the conversation's context window thinking, and the player got an empty answer after a minute. The assistant now asks once more without thinking; if the answer is still empty, the player reads that the AI could not answer, and their question goes back in the input box.
- **An answer no longer lands in another conversation**: leaving a conversation while its answer was coming and opening another one wrote the answer into the one on screen (only on screen: the server stored it in the right place). The answer now stays with its own conversation.
- **The chat input box goes back to its height after sending**: it kept the height of the message just sent until the next key press.

## [1.42.0] - 2026-11-11

### 🛡️ Administration
- **How the recommended models were chosen**: under "Recommended models", a table now shows the measures behind the list: a score out of 10 with every task, its number of questions and its weight, how many answers each model made up, the median answer time, the video memory at 32K and why a model is not kept. The labels are computed by fixed rules shared with OmniBank and Sentinel, never written by hand. Measured in the common campaign of 9 to 11 November 2026 on an RTX 3090: 10 models, 3 passes, 57 questions (a question counts when right in most passes, none worth more than 0.2 point), and the 9 questions where a model can make something up asked 10 times each. `gemma4:e4b` (registry version of 10 November, 9.2 out of 10, 5.4 GB, 2.5 s) stays recommended from an 8 GB card: it is tied with the best score, `mimo-v2.6:9b` (9.8, 7.0 GB), and lighter. `mimo-v2.6:9b` replaces `bonsai-2:27b` as the alternative. Not kept: `qwen3.5:4b` (made up 18 answers out of 90), `qwen3.5:9b` and `gemma4:e2b` (the chats); an installation using any other model keeps working.

### 🐛 Fixes
- **An AI server without a model no longer looks like a broken connection** (a user's report): when Ollama answers but has no model yet, the guided setup says the connection works and asks to download one of the recommended models (the free model field is gone there). In the AI settings, a line under the server says it has no model, or lacks the chosen one, and opens the recommended models; the test button says it too instead of a plain "OK". In the private chat, Ollama's "model not found" (HTTP 404) now tells the player the model is not installed and to tell an administrator, and puts their question back in the input box.
- **@Alanbix no longer goes quiet when the AI fails**: in the public chat, Alanbix now answers everyone with a light-hearted line (five variants, such as "Alanbix is AFK for now") instead of a notice only the caller saw, and the administrators get a notification with the cause (no AI server, server unreachable, model missing, too slow, empty answer, error), at most once every 30 minutes with the number of unanswered calls since the previous one.
- **AI could lose a running tournament on a big LAN**: the tournament list given to the AI held only the 20 newest, so an older tournament still running disappeared once 20 newer ones existed. Running and open tournaments now come first, and the AI is told how to find one that is not listed.

## [1.41.0] - 2026-11-09

### ✨ Features
- **AI summary in the player's language, with stricter rules**: *Summarize* now writes in the player's interface language with section titles given by the app (asked to translate them, small models wrote the whole summary in English). It says what each number is, keeps ranges next to exact values and the fact behind each decision, and keeps a choice that still depends on something as an open question until it is answered. These rules come from OmniBank and Sentinel, where they raised gemma4:e4b from about 24 to 28-29 facts out of 30. On Alanbix's test conversation (9 November 2026, three runs): as good as 1.40.0 (gemma4:e4b 26 out of 30 both, qwen3.8:27b 29 against 30, within the noise), every summary now fully in the player's language, no instruction copied into the preferences, and one cut summary refused instead of being saved.

### 🐛 Fixes
- **Incomplete summaries are refused**: a summary cut by the length limit or looping on the same lines is no longer saved; the conversation stays as it was. Rules of the instructions copied by the model into the player's preferences are removed.

### 🛡️ Administration
- **Context size advice**: the AI assistant guide now says which context size to choose (16K on a small machine, 32K on a 24 GB server) and why every application sharing an Ollama server should ask for the same size (a different one reloads the model, 30 to 64 s for a 27B model).
- **Same context size everywhere**: the last fallbacks of 4,096 tokens and the 8,192 floor of the tool chat are replaced by the configured size (at least 16,384). Nothing changes for an installation whose configuration is set.

## [1.40.0] - 2026-11-09

### ✨ Features
- **Better memory of long AI conversations**: *Summarize* now merges the previous summary with the messages leaving the context, under four sections (facts, decisions and why, the player's preferences, open questions), keeps exact values and notes corrections. The last two exchanges stay word for word. Measured on 9 November 2026 on an invented conversation, after three compressions and over three runs: 30 facts out of 30 kept with qwen3.8:27b (as many as with the whole conversation) and 26 out of 30 with gemma4:e4b (25 with the whole conversation; first published as 23, a scoring error of the bench), while the prompt drops from about 15,000 tokens to 1,200-1,800. The former *Summarize* and *Compact* kept 3 to 8 out of 10. *Compact* is removed: a conversation that used it goes on with the summary.

### 🐛 Fixes
- **Compressing a long conversation cut its start**: a text too long for the AI's context lost its beginning before being summarized. It is now summarized in several steps.
- **Truncate**: it kept only the first line (120 characters) of each removed message, worked as if the context were 4,096 tokens whatever the setting, and replaced the previous index each time. It now follows the context size, keeps the start of each message (300 characters for the player, 200 for the assistant) and adds to the previous index.
- **Compression loop**: right after a compression, the waiting message is sent even if the freed room is short, instead of compressing again.

## [1.39.1] - 2026-11-08

### 🐛 Fixes
- **Notifications in each player's language**: seven notifications were always written in French, whatever the language of the LAN or of the reader: the test notification, an admin's reply in an AI conversation, the AI blocking a player (for the player and for the admins), the organiser's message and the announcement sent by the AI, the call for an admin, and the unanswered question passed on to the admins. They now follow the language of the LAN, and the app shows them in the reader's own language, like the match-ready notification. What someone wrote themselves (a reply, an announcement) is shown as written. Notifications received before the update stay as they were.

## [1.39.0] - 2026-11-08

### ✨ Features
- **Model thinking switches** (Ollama): in the AI settings, *Model settings*, one switch for the conversations (assistant and @Alanbix, which use tools) and one for the background tasks (conversation summaries, translations, end-of-tournament messages). Measured on 8 November 2026: without thinking, gemma4:e4b often announced a lookup without calling any tool (8 right answers out of 18, against 18), while the background tasks gave the same right answers 2 to 7 times faster. Thinking stays on for the conversations and is now **off for the background tasks**, also on existing installs. Changing them does not reload the model.

### 🐛 Fixes
- **AI model reloads**: translations, tournament closing messages and title suggestions asked the AI server for its default context size, unlike the assistant. Ollama then reloaded the model between them, which can take half a minute or more on a big model, and a translation on a cold model always failed after 45 s. Every call now asks for the context size set in the AI settings, and translations wait long enough for a model to load.
- **Assistant stuck for 5 minutes**: when the model still asked for a tool in its last round (the third), or wrote a tool call that could not be read, the answer never ended and the player waited 5 minutes for nothing. Seen with qwen3.8:27b and bonsai-2:27b, thinking on, once in two tries on a question about a tournament that does not exist. The last round now asks the model to answer with what it found; if it still only asks for a tool, it is asked once more without thinking, and an answer always ends. Checked again on both models: 8 right answers out of 8, none stuck.
- **@Alanbix in the public chat**: a small model sometimes wrote a tool call in its short form (`<tool_call name="get_leaderboard"/>`), which was not recognised and was posted as is in the chat. It is now run like any other tool call.

## [1.38.2] - 2026-11-06

### 🐛 Fixes
- **Team matches**: the quick score form on the home page and the score line of the tournament page showed the player's name, or "my score", while the score entered is the team's. They now show the team names. The tournament page's score line also never appeared for team members; it does now.
- **Pools in a championship**: a match in pool B was labelled "Losers · Round 1" on the home page; it now reads "Group B · Matchday 1". On a phone, the pools sat side by side, shrunk and cut off, under an empty band; they are now stacked from the top, the player's own pool first.

## [1.38.1] - 2026-11-05

### 🐛 Fixes
- **Network paths on the Info page**: a path between backticks showed raw HTML, and `\\server\share` lost a backslash on screen and when copied. A path alone between backticks is now clickable like any other.
- **Local paths on the Info page**: a path such as `C:\Games\CS2` took in the words after it, and showed raw HTML when another paragraph followed. It now stops at the end of the path, and accented folder names and `Program Files (x86)` work.
- **Phone home page**: tournament cards always showed "Game · 0 participants". They now show the real game and player count.
- **Texts stuck in French**: round labels on the home page and match-ready notifications now follow the player's language. The same goes for the AI failure alert sent to admins. Notifications received before this version stay as they were.
- **Translation editor**: 12 texts of the score form and of the close buttons were missing from the server's language files, so a language added by an admin could not translate them. `verify_i18n.py` now compares both copies.
- **Prizes & Awards**: the admin page showed French award texts in any language, and Spanish LANs got French award texts. Both now use the right language.

### 📖 Documentation
- **French and English guides checked against the app**: menu paths, button names, tournament statuses, award names, score correction rules, room editor, context compression and the list of assistant tools now match what the app does. The mobile guide now exists in English too.
- **All screenshots redone**: they dated from version 1.15. There is now one set per language (`screenshots/fr`, `screenshots/en`), including new views: guided setup, live control, diagnostics, knowledge base, projector and phone.
- **`scripts/docs_demo`**: starts a throwaway server with invented data and takes the screenshots again, in one command per language.

## [1.38.0] - 2026-11-03

### 🔐 Login and sessions
- **Sessions follow activity**: a session used to end 10 hours after logging in, even in the middle of the LAN. It now lasts 3 days and renews itself (at most once an hour) while the app is used, so only 3 days without opening it log a player out.
- **Back to the login screen when a session ends**: an expired session left the interface on screen with nothing working. The app now returns to the login screen by itself, even if nobody clicks, and says "Your session has expired. Sign in again to continue."
- **Show the password**: an eye button in the password field shows or hides what was typed; the cursor stays in the field, so Enter still signs in.

### 💬 Messages
- **Quieter contact list**: the active conversation now has a thin outline and unread contacts a tinted background, instead of a thick coloured bar on the side.
- **The Messages tab goes to the new message**: with an unread message, opening Messages shows the conversation (private or team) holding the newest one, also after a reload; until now it reopened the last conversation viewed.
- **Second tap on Messages (phone)**: it switches between the conversation and the contact list, and goes first to any other conversation with an unread message.
- **Notification sound**: the sound played for notifications pointed to a file that never existed, so it stayed silent. It is now a short chime made by the app.

### ⚡ Performance
- **Lighter app with Svelte 5**: the interface now runs on Svelte 5 (in its compatibility mode, the code is unchanged), and the downloaded app shrinks by 30% (3.0 MB to 2.1 MB), which helps phones on a busy LAN Wi-Fi.

### 📚 Knowledge base (RAG)
- **It works without an embedding model**: the knowledge base was only searched by meaning (embeddings). When the embedding model did not answer (missing, turned off, or not served by an OpenAI-compatible server), every entry silently became unreachable. A keyword search (BM25) now always runs, and is merged with the meaning search when it works (hybrid search, Reciprocal Rank Fusion), for the private assistant and `@Alanbix` alike. Keywords find names and exact terms, meaning finds rephrasings.
- **A dead embedding server no longer slows every message**: after a failure it is asked again only every 5 minutes, and the error says why (HTTP status and model) instead of `'data'`.
- **A built-in search model, installed in one click**: a button in the knowledge base section and in the guided setup downloads a small multilingual model once (`paraphrase-multilingual-MiniLM-L12-v2`, 135 MB, verified) into the data folder, where it survives updates. No AI server, graphics card or Internet needed afterwards: it runs on the processor (about 400 MB of memory, from the first search), finds rephrasings and questions asked in another language (a question in English finds an entry written in French), and re-indexes the entries by itself. The image grows by about 28 MB to download (115 MB on disk); the model stays optional.
- **The assistant uses the entries better**: they now come with instructions: give the answer precisely (number, name, instruction), in the player's language, ignore unrelated entries, and do not take an entry as proof that something was done.
- **Entries remember their embedding model**: vectors made by another model are no longer compared with the question's (the result was meaningless). A banner at the top of the knowledge base says which search works, why the meaning search does not, and how many entries need re-indexing, with a **Re-index** button. Entries saved while the model is down are kept and found by keywords.

### 🧭 Guided setup
- **A knowledge base step**: the guided setup explains what entries are for and how to write useful ones (one topic, a complete answer, no secrets, no need to copy the Infos page), offers to install the built-in search model, and turns the answers to a few questions (who to contact, gear to borrow, parking, sleeping) into the first entries.

### 🧩 AI models
- **Recommended models, downloaded from Alanbix**: for an Ollama server, the AI settings and the guided setup now list recommended models, each with a download button and its progress, then a button to use it. The list comes from a comparison on real Alanbix questions, with each model's recommended temperature and typical answer time: `gemma4:e2b` is the minimum, `gemma4:e4b` the best balance, `qwen3.8:27b` and `gemma4:31b` suit a big server. Other servers do not show the list: only Ollama can download models on request.

### 🛡️ Administration
- **A recommended temperature**: the AI settings now show the recommended temperature (0.2) with a button to apply it, and new installations start there. At 0.7, small models acted less reliably in our tests.
- **Settings in plain words**: every assistant option now says what it does, where it applies and what it needs. Technical settings moved under "Advanced settings", a warning shows when no AI server is active, and the same things now have the same name everywhere (the "AI & Settings" tab is now "Settings").
- **A Diagnostic tab**: admins can now see the server's processor, memory and disk, and run ping, traceroute and DNS tests by hand, with the result in plain words. They run from the Alanbix server, and they are the same tests the assistant uses.
- **Server state and network scan are for admins only**: any player could ask the assistant for the server's load and for the addresses seen on the network. Players keep the ping, traceroute and DNS tests.
- **Closing a tournament always hands out the points**: choosing "Closed" in the edit window changed the status without any points, and reopening then took away points never given. That status now only changes through the close and reopen buttons.
- **Blocked means blocked**: a player cut off from the assistant could still call @Alanbix in the public chat, and is now told why it does not answer.
- **"Mute" says what it does**: it only covers the public chat; private and team messages stay possible.
- **Emergencies get through**: the assistant can alert an admin about a fire, an injury or a leak despite the anti-spam limits, three times an hour at most.
- **Players know**: a line under the assistant tells them the organisers can read their conversations.
- **End-of-tournament messages drop the old tone**: the default instructions no longer ask for Gaulish metaphors and epic style.

### 🗺️ Room map
- **Wi-Fi access point element**: the map editor gets a "Wi-Fi access point" element, next to the door, kitchen, bar, toilets, rack and screen.
- **The assistant knows where things are**: asked "where is the Wi-Fi access point?", "where are the toilets?" or "where is the bar?", the private assistant and `@Alanbix` in the public chat now read the map elements. They answer with landmarks and a general direction, as on the map ("between Table 2 and Table 3, on the right side of the room"), add a rough distance only when it helps (a seat counts as about 0.8 m, the map is not to scale), and can list the free seats closest to a Wi-Fi access point. Until now they had no idea and could make up a place.
- **Element icons on every map**: the dashboard, projector and welcome maps printed the icon's name ("server", "door") for elements added with a recent editor; they now draw the same line icons as the editor.

### 🤖 Private AI assistant
- **A more natural tone**: the default personality made Alanbix a "mascot" asked to tease, crack jokes and drop Asterix references, which a small model did in every answer. It is now a player giving a hand: simple, direct, relaxed, usually one to three sentences, jokes only when the player jokes, no greeting or follow-up question by habit, serious when something is wrong (fr, en, es). LANs that kept the old default text get the new one; a personality written by the organizers is kept. `@Alanbix` in the public chat follows it too.
- **It checks before talking about the LAN**: a fixed rule now says matches, scores, rankings, seats and room map elements change all the time, so the assistant always looks them up before answering, even when it thinks it knows (it could otherwise make up a match or a place).
- **It acts before it explains**: asked for an administrator, the assistant could first write made-up steps ("open the menu, find the Contact button…") and only then alert the admin itself, leaving both on screen. A new fixed rule tells it to do what it can do itself first (alert an admin, notify a player, look up data), without writing anything before, then answer from the result, and never to explain how to do it by hand.

### 🐛 Fixed
- **AI conversations get their title again with reasoning models**: with a model that thinks before answering (Qwen 3.5 on vLLM, for example), the title request spent its 30 tokens thinking and got an empty answer, so the conversation stayed "New discussion" (the "suggest a title" button failed the same way). Thinking is now switched off for this short request (`enable_thinking: false` for OpenAI-compatible servers, `think: false` for Ollama), with a plain retry if a server refuses the option, and any `<think>` block left in the answer is removed.
- **Smooth switch between notifications and archives**: the tab lights up at once and the list is replaced in one go, instead of flashing a small loading box that grew while two requests ran one after the other.
- **More patience with slow models**: `@Alanbix` in the public chat, and the private assistant's tool rounds, gave up on the AI server after 90 to 120 seconds per request. With a slow model, or one loading cold, an answer could be dropped. They now wait up to 5 minutes, like the private assistant's streamed answers.

## [1.37.0] - 2026-11-02

### 🔒 Security
- **Password guessing is slowed down**: after 5 wrong passwords for one account, or 20 for any accounts, from the same address within 15 minutes, that address waits 5 minutes before trying again (even with the right password, so a guesser cannot tell when it found it). A successful login clears the account's count. The login page now says "Too many attempts. Try again in N min." and shows "Wrong password." in the LAN language, instead of an untranslated "Identifiants invalides".

### 🤖 @Alanbix in the public chat
- **Real answers instead of small talk**: asked "which match do I play?", `@Alanbix` used to answer with generic banter, as it only got the last 6 messages and no data. It now gets the same layers as the private assistant: the administrator's personality, rules written for a public room, the app guide, the asking player's team, seat and upcoming matches, the knowledge base excerpts close to the question, and the LAN language. It looks up live data with 20 read-only tools run for the asking player (tournaments, matches, brackets, rankings, teams, seats, games and rules, files, event info), following the tool calling mode of the AI settings; when no tool is needed, it answers in a single request. Notifications, announcements, admin calls, blocking and network probes stay with the private assistant and are refused if called from the public chat.
- **It follows the conversation between players**: the last 20 messages (30 minutes) as a thread with time, speaker and whom each message replies to, plus the older messages the question replies to; its own answers are marked so it does not repeat itself. Replying to one of its messages calls it without writing `@Alanbix`, and its answer is shown as a reply to the player's message.
- **Team members and their seats**: the team roster tool (public chat and private assistant) now gives each member's seat, for tournament teams too (until now only their usernames), written as on the room map ("Table 3, place 7", with the table's name) instead of `T3_S7`, so "who is in team X and where do they sit?" is answered in a single lookup.
- **No more silent mentions**: when `@Alanbix` will not answer, the player who called it is told why, in a line under the messages that only they see: it was called less than 15 seconds ago ("try again in N s"), its answers are turned off by the organizers, or the AI is unavailable (no instance, error, empty answer). Until now the mention was ignored without a word.
- **Other fixes**: the public chat now picks its AI instance like the private assistant (priority, round-robin, health check) instead of always the first one, and caps the answer at 4,096 tokens instead of asking for the whole context, which some online services reject. With OpenAI-compatible services, the assistant's tool results in legacy tool mode now carry the `tool_call_id` and accept arguments sent as a JSON string.

### 💬 Public chat
- **Bold and lists in the public chat**: `**bold**`, `*italic*`, `` `code` `` and lines starting with `*` or `-` (shown as bullets) are now formatted, for `@Alanbix`'s answers as for players, instead of showing their asterisks. The formatting applies to the escaped text only, so a message can never inject HTML.
- **Reply quotes restyled**: the quoted message above a reply, and the "Replying to @…" bar above the message field, are now a light rounded box with a line reply icon, instead of a thick blue bar on the left and a ↩️ emoji (shown as a blue square on Windows). The cancel cross is a larger icon button, easier to hit on a phone.
- **"New messages" button**: it now stays at the bottom of the message list, instead of covering the "is typing" line and the bars under the messages.

### 🧠 Private AI assistant
- **Private assistant tools with OpenAI-compatible services**: in the default streaming mode, these services send each tool call in pieces, which were never put back together, so every tool call failed. The pieces are now joined, the arguments read (JSON string or object) and the result sent back with the call's `tool_call_id`. Ollama was not affected.

### 🐳 Docker image
- **Half the size, with a health check**: the image no longer ships compilers (every Python package installs prebuilt on amd64 and arm64), so it takes 315 MB once installed instead of 641 MB. Docker, Unraid and Portainer now show it as "healthy" while the app answers on `/health`.
- **No longer runs as root**: the app runs as an ordinary account, `1000:1000` by default, chosen with `PUID` and `PGID` (on Unraid, `99:100`). On start, the container hands the data folder to that account, so existing installs, whose files were written as root, keep working without any manual step.
- **Ping and traceroute work again**: the private assistant's network diagnostic tools called `ping` and `traceroute`, which the image did not include, so they always failed. Both are now installed (2 MB) and work without root.
- **Unraid install steps**: the install guide pointed to an `unraid-template.xml` that now lives in the `Aschefr/unraid-templates` repository (`alanbix.xml`, read by the Community Applications store). The guide now points to the store and to that file. A blank Ollama address (Unraid passes empty fields) no longer replaces the default address.

### 🛠️ Maintenance
- **Tests run on GitHub**: the 253 backend tests now run on every push to `dev`, `master` and `main`. Their first run found that the shipped translations were looked up from the current folder, so outside Docker the awards had no texts and crashed; they are now found from the backend folder. A missing frontend build no longer crashes page navigation.
- **Ready for newer Python**: `datetime.utcnow()`, deprecated since Python 3.12, is replaced in all 47 places by the same naive UTC value (`app/clock.py`), and the test suite runs without any warning (3,675 before).

## [1.36.0] - 2026-11-01

### 🧭 Admin onboarding
- **Guided server setup**: the first account created on a new server (the admin) now lands on a step-by-step setup instead of the player welcome: event (LAN name, default language), network (LAN Wi-Fi names, address to give the players, with a warning when it is a `localhost` address), info page (a template pre-filled with the LAN name, Wi-Fi and address, edited in the Markdown editor, or the existing text kept), games and tournaments (SearXNG cover search checked automatically, with the address to fix and how to install it when it does not answer; the games list and "Add a game" with its cover; the four formats explained with an example of rules for each; the points scale written as sentences whose values (podium, points per match, score bonus) are edited in place and saved as the defaults of new tournaments, with a live simulation of a 6-player tournament showing each player's points and the score of their two teams, average per member or sum (the team mode is saved too); a tournament form already open, just below or in another tab, picks up the new defaults at once, except for the values already changed in it; a first tournament created on the spot, then its rules pre-filled from the example of its format), AI assistant (what it does, then keep the current servers, no assistant, a local model with how to install Ollama, or an online service with its API key: OpenAI, Mistral, OpenRouter, Groq or another address; connection test, model choice, privacy note for online services, and the context size explained with a recommendation), room map (optional: keep the current map or generate rows of tables from the number of tables, seats per table and tables per row, with a live preview; replacing a map frees the seats taken), inviting players (address with a copy button, a QR code and a printable poster with the LAN name, QR code, address and Wi-Fi name), then a summary with "Finish" or "I'm playing too" (which continues with the player welcome). Every step can be skipped, the whole setup too, and the progress is saved on the server. The administration shows a banner until the setup is finished or hidden, and Settings > General has a "Guided setup" link to run it again.
- **API keys for online AI services**: an AI instance can now have an API key, sent as `Authorization: Bearer` to OpenAI-compatible services (OpenAI, Mistral, OpenRouter, Groq…) for chat, tools, summaries, embeddings, translations and the model list. Until now no key was ever sent, so only keyless local servers worked. The key never goes back to the browser (`/ia/config`, readable by every player, only says whether a key is saved), and saving the settings without retyping it keeps the saved one. OpenAI's reasoning models (o1, o3, o4-mini, gpt-5…) now work too: on api.openai.com their requests send `max_completion_tokens` (at least 4096, as the hidden reasoning counts in it) instead of `max_tokens`, no custom temperature, and `reasoning_effort: low`; other models and other services are unchanged.
- **AI context size: 16K minimum**: the assistant's instructions and the description of its 31 tools alone take about 6,000 tokens, so 2K, 4K and 8K left almost no room for the info page, the conversation, tool results and the answer. The presets now go from 16K to 128K (settings and guided setup), the default is 16K, and a smaller saved value is raised to 16K for every AI use (chat, public chat, end-of-tournament messages, summaries).
- **Room map: seats around the tables**: in the map editor, the green `+` now adds a seat around the table, like a chair (top row, then bottom row, centred on the table's length) instead of on it, skipping places covered by another table or seat; a new table is thinner (80 deep) and is placed with room for its seats; the table rotation handle moves to the table's right end so it no longer covers the top row. The guided-setup generator uses exactly the same places, slightly closer rows, and up to 60 seats per table (tables put end to end form one long table). Maps with seats on the tables keep working. Once a table is full, the toolbar's "+ Seat" keeps adding seats on extra rows right above and below it instead of drifting diagonally across the map. A new **Auto seats** box (per table, saved with the map) gives a table as many seats as its length holds and adds or removes them while it is resized; single seat creation is locked on that table while it is ticked, and an occupied seat is never removed. It is on by default for new tables (they come with their seats) and for the guided-setup generator's tables with an even seat count. The delete confirmation of a table ("Sure?" ✓ ✕) moves to the middle of the table, where the seats around it no longer cover it. Clicking a table selects it in the toolbar.
- **Room map editor, calmer and clearer**: the selected table has an accent outline and is the only one showing its green `+`; seats show their number (`7`) instead of `T1_S7`, the table's name giving the context; elements (door, kitchen, bar, toilets, rack, screen, other) and the page's buttons, mobile bar and seat card use the app's line icons instead of emojis; the elements' rotate glyph only shows on hover; a seat can no longer be placed on an element. Clicking a table or an element selects it and opens an inspector in the corner of the map: name, seat count, Auto seats, add a seat, rotate 90° (seats included), duplicate (a table with its seats, placed on the first free spot below) and delete; clicking the empty map deselects. Keyboard: arrows move the selection (Shift: 5 cells), Del deletes (Enter confirms a table), Ctrl+D duplicates, Esc deselects. The toolbar keeps the general actions on one line. Undo and redo (toolbar buttons, Ctrl+Z / Ctrl+Y, 100 steps; a drag counts as one step), Ctrl+S saves, a "Not saved" mark shows next to Save, and closing the editor or leaving the page with unsaved changes asks: stay, discard the changes, or save. While dragging, alignment guides appear: the edges and centres of a table or element snap to those of the others (dashed line), and a stack of tables snaps to the same gap as the two tables before it (pink markers). A "Clear everything" button empties the map after a confirmation (Ctrl+Z brings it back until it is saved), and saving frees the players whose seat no longer exists. The danger zone gets a "Room map" purge (`DELETE /admin/nuke/room`): every table, seat and element, and every player's seat.

### 🐛 Fixes
- **Full reset in the danger zone**: a new "Full reset" empties the whole server like a new installation (every table, uploaded files, settings and customised translations), with the choice to keep the admin accounts. Typing RESET confirms it; other connected people are reloaded.
- **Danger zone purges fixed**: purging images left the private and public chat upload folders missing (sending an image failed until a restart) and kept image references in private, team and public messages; purging players left their chat images and avatar thumbnails on disk and their names in closed standings; purging games left the uploaded covers, thumbnails and game-specific knowledge entries; purging the public chat only hid the messages. All of them now delete what they announce.
- **Notification archive**: the notification page gets two tabs, Inbox and Archive. A notification (or all of them at once) can be archived to empty the page without deleting anything; archived notifications count as read, can be moved back, and are only deleted for good from the Archive tab (one by one, or "Empty the archive" after a confirmation).
- **Public chat like a messaging app**: your own messages are on the right in a blue bubble (no avatar or name repeated), like private messages.
- **Resizable home chat (desktop)**: a grip between the panels resizes the public chat column; the width is remembered per browser, double-click (or Enter on the focused grip) restores the default width, and the arrow keys resize it from the keyboard.
- **"Messages" on desktop too**: the desktop menu entry "Players" is renamed "Messages" with a chat icon, like the phone tab bar; the browser tab title follows.
- **Projector: long lists scroll by themselves**: the general leaderboard, the team leaderboard and the info text now scroll slowly when they are taller than the screen (3 s pause at the top, 35 px per second, 3 s at the bottom, then the next view), like the brackets already did, with soft fading edges. Short content stays centred. The scroll decision is also taken again when the list finishes loading after the first measure, and the frame and its content are measured directly when deciding, so a bracket that fits never scrolls and a long one stops exactly at its bottom.
- **New built-in Markdown editor**: the info page, the projector text, game rules and tournament rules now share one lightweight editor (plain text field that works well with phone keyboards, toolbar with the app's line icons, Ctrl+B / Ctrl+I, Write / Preview tabs showing exactly what players will see). It replaces EasyMDE: about 330 KB less JavaScript, and no more Font Awesome icons downloaded from a CDN when an organiser opens the editor.
- **Rules and projector text rendered as Markdown**: game rules, tournament rules and the projector info text were shown as raw text (players saw `**` and `#`); they are now formatted like the info page.
- **Privacy policy**: a public privacy policy in French and English (`docs/privacy/`, published to GitHub Pages by a workflow) explains that the app sends nothing to its publisher and that each LAN organiser holds their players' data. Settings > About links to it.
- **Deleted accounts leave no username in closed tournaments**: the final standings snapshot of a closed tournament now shows `#id` instead of the username of a player who deleted their account.
- **Deleting an account also deletes the player's images**: avatar thumbnails, images sent in private, team and public chats, and images sent to the AI assistant are now removed from the server with the account (the database rows were already removed). Only files inside the image folders can be deleted this way.
- **Info page without a third-party request**: no stylesheet is loaded from unpkg.com any more for every visitor.
- **"Configure the server" button on the offline screen**: when the server could not be reached, the button did nothing because its window only existed once the app had finished loading. It now opens, so the server address can be changed from that screen.

## [1.35.2] - 2026-11-01

### 🐛 Fixes
- **Memory slowly filling the swap (Raspberry Pi)**: every websocket connection kept a ~37 KB compression context, and connections cut abruptly (phones going to sleep, network drops) left it in memory. Per-message compression is now off (Alanbix messages are small JSON): in a test with 1,800 abruptly cut connections, memory stays flat instead of growing by about 75 MB.
- **Memory diagnostics for admins**: `GET /admin/diagnostics/memory` returns the process memory and the size of every long-lived registry (connections, online users, AI queue, caches); `?top=30` lists the most numerous object types and `?trace=start` then `?trace=diff` shows which code lines keep memory.
- **Quieter cards and notifications**: match cards and pop-up notifications lose their thick coloured side bar; a thin outline in the same colour keeps the meaning (ready match, info, private message).
- **Sidebar profile with a long team name**: the avatar keeps its round shape and the username and team name are cut with "…" instead of squeezing it.

## [1.35.1] - 2026-11-01

### 📱 Players
- **Messages, back to the last conversation**: after leaving a conversation with the back arrow, a "Resume conversation" button tops the contact list, and tapping the Messages tab again reopens it.
- **Messages badge clears right away**: opening or receiving a message in the conversation you are reading now updates the tab badge and the unread chips at once.
- **On-screen keyboard on a phone**: the tab bar steps aside and the conversation (or the AI assistant input) ends exactly on the keyboard, with no gap and no shift of the header; on a touch keyboard Enter adds a line and only the send button sends (private chat, team chat, public chat, AI assistant).
- **Keyboard gap and conversation opened from a scrolled list**: the conversation no longer loses its input-to-tab-bar layout when opened while the contact list was scrolled, and the remaining gap above the keyboard is closed.
- **Conversation without a frame on a phone**: the open conversation runs edge to edge between the top bar and the tab bar instead of sitting in a bordered card.
- **Keyboard keeps the conversation in place**: when the on-screen keyboard opens (or the text field grows), the messages scroll with it so the last ones stay visible just above the field, like a messaging app.
- **Messages list on a phone**: it keeps its scroll position when you come back from a conversation, and the "Resume conversation" button and the unread-messages chips float at the top while the list scrolls, with a thin accent outline so they stand out from the list.
- **Conversation opens at the bottom**: a leftover scroll offset of about 20 px when opening a conversation is gone.
- **Conversations reopen where you left them**: leaving a conversation and coming back restores its scroll position (the bottom if you had read to the end), for private and team chats.
- **Administration has its own accent colour**: every administration page uses the amber of the administration icon (a deeper amber in the light theme, for readable text), so the area is clearly told apart from the player pages; the logo and app name stay blue; selected tabs and primary buttons use the deeper amber so their white text stays readable.
- **AI conversation like a messaging app**: it runs edge to edge between the top bar and the tab bar (no frame), the messages follow the on-screen keyboard, each conversation reopens where it was left (the bottom if read to the end), and coming back to the page reopens the conversation that was open.
- **Game artwork in the Régie score list**: each match to score in the administration shows the game's thumbnail (the same one as "My matches"), so the rows are told apart at a glance.
- **Administration, General settings tab reorganised**: a sticky jump bar (Event, Tournaments, Chat, Services, Danger zone) highlights the section in view; each section has a header with its own icon and a one-line summary; team scoring, chat toggles, limits and filters are laid out on fewer, denser rows; every option has its own icon (no emoji); the danger zone is folded by default with its 7 actions as compact rows.
- **Bottom of the page reachable on a phone**: the last block of long pages (danger zone, AI knowledge base "Vectorise" button, awards) was hidden under the tab bar because the page did not grow with its content; it now does.
- **Default points fields aligned**: the five fields line up on one baseline whatever the label wraps to.
- **General settings jump bar follows the page**: the highlighted section is the last one that has passed under the bar (the danger zone at the very bottom), a clicked section stays highlighted while the page glides to it, and the page ends with a comfortable margin under the folded danger zone.
- **Administration, AI settings tab reorganised**: same jump bar and section headers as the General tab (Servers & queue, Model, Behaviour & safety, Prompts, Knowledge base), model fields on two columns, the behaviour options as compact rows with their own icons, the anti-spam limits on one row.
- **AI context quick options up to 128K**: the context window presets now include 64K and 128K, and the stopwatch emoji on duration badges is a line icon.
- **Jump bars on a phone**: the highlighted chip is always fully visible (the bar slides to it), and a section header jumped to is no longer hidden under the bars.
- **Awards tab redesigned**: the two action buttons sit at the top, the explanation is folded, and each award is one compact row (emoji, title, criteria, winner and stats) in two columns on a computer; the text form opens with the pencil button, and a dot marks a customised text. The page is less than half as long on a phone.
- **Tournaments tab on a phone**: the creation card is folded to a single header line above the tournament list (tap to open); on a computer it stays open as before.
- **Players tab**: click a column header (Pseudo, Team, Points) to sort, click again to reverse, a third time to go back to the original order; on a phone the team and points show under each pseudo; the points header and the search placeholder are no longer cut off.
- **Tournament rows no longer overlap on a phone**: the name and badges ("Hidden from players", status) wrap onto several lines instead of running under the action buttons, checked from 320 to 430 px wide.
- **Small phones (320 px) in the administration**: the "Test validity" button of the image search service and the latency badges of the AI instances wrap instead of overflowing; the monospace text of the AI prompt viewers uses the generic monospace font.
- **Top bar on very small phones**: the brand shrinks and the buttons tighten below 380 px so the settings button is no longer cut off and the page no longer scrolls sideways at 320 px.
- **Administration, AI conversations on a phone like a messaging app**: tapping a conversation opens it full screen (title, player and "Take over" on top, back arrow to the list, input above the tab bar, messages follow the on-screen keyboard); the title and tabs of the page and the call/suggestion cards step aside while it is open.
- **Home chat on a phone fills the screen**: the General Chat card now runs down to the tab bar (no blank band under the input) and follows the on-screen keyboard.
- **Knowledge base editing on a phone**: the "Cancel" and "Save & re-vectorise" buttons stay inside their card and the document list no longer scrolls inside itself.
- **AI assistant, light theme**: the "an administrator is handling this conversation" banner (and the blocked banner) use dark, readable colours, and the time under an admin message is no longer white on a pale bubble.
- **AI assistant on a phone, short conversations**: the chat now always fills the screen down to the tab bar (a large empty band appeared under the input when the conversation was short).
- **AI conversation list**: the unread badge says "New" instead of "Update" and no longer squeezes the title to one letter.
- **AI no longer names its internal tools to players**: a fixed technical rule is added to the AI's instructions (whatever the admin prompt says) so it describes what it can do in plain language instead of quoting names like get_my_matches or /me.
- **Pop-ups above the on-screen keyboard (phones)**: when the keyboard opens, pop-ups such as "Contact an administrator", player editing or the crop window are laid out in the visible area only, so the field and the buttons stay above the keyboard.
- **AI assistant prompt in layers**: the editable admin prompt now only holds the personality. The operating rules (never invent data, never name internal tools, diagnose before alerting an admin, answer in the player's language, moderation) are fixed and can no longer be erased by accident. A live context (date and time, event, player's team and seat, admin role) is added to every request.
- **AI assistant answers no longer show internal tool names**: the "checking data: get_..." line inserted into replies is gone (the status badge already shows the work in progress). New rules: never announce a check without running it, never ask again for the username, team or seat it already knows, never ask a player to touch the LAN network equipment.
- **AI assistant knows the app**: a built-in app guide (every page, where to change the avatar, join a tournament, enter a score, take a seat...) is now part of the assistant's instructions, so it can guide players instead of guessing. Admins can adapt it in IA & Paramètres > Intelligence Artificielle > Consignes, with a button to restore the default text.
- **AI assistant speaks the player's language**: the app sends the player's interface language, and the rules, the app guide and the live context follow it, so button names match what the player sees. An English-speaking player on a French LAN now gets English answers. The unused prompt-translation endpoint was removed.
- **Final AI prompt preview**: IA & Paramètres > Intelligence Artificielle > Consignes now shows, on demand, the full instructions the model receives (personality, rules, app guide, live context, language) with an estimated size in tokens.
- **More reliable AI knowledge base**: entries are only passed to the AI above a relevance threshold (adjustable in the model settings, 0.65 by default), so off-topic entries no longer distract it. The search also uses the previous player message, so a follow-up such as "and how do I do that?" still finds its topic. General entries stay available when a game is selected, and the "knowledge base" switch is now honoured.
- **Starter questions in the AI assistant**: an empty conversation now offers four one-tap questions (a tour of the app, my next match, a connection problem, a LAN joke), placed just above the input like in a messaging app.
- **AI assistant "next match" no longer fails**: the match lookup crashed as soon as a match had no score yet, and the assistant then talked about a display bug.
- **No more doubled AI answers after an action**: when the assistant wrote a sentence, used a tool (notification, admin alert, data lookup) and answered again, the player saw the answer twice. The text already shown is now handed back to the model, a restarted answer is trimmed before display, and the saved message matches what the player saw.
- **AI assistant alerts admins itself**: it sends the alert as soon as the player agrees, immediately in an emergency (danger, leak, fire), never promises to act later, and during the anti-spam wait it suggests seeing an organiser in person if urgent.
- **"My matches" shows team tournaments**: a team tournament is matched on the player's real membership in the tournament's team, not on their global team name. Tournament teams often mix players from several global teams, so these matches were missing for everyone.
- **Régie lists every running tournament**: free-for-all matches (3+ players) now appear in "Matches to score", with a button that opens the tournament to enter the scores, and the progress counts them correctly.
- **Players can correct a wrong score**: a pencil button on a finished match (home "My matches" results and the tournament page) unlocks the score entry for both opponents, as long as the bracket has not moved on from that match: in every match its players were sent to, the next opponent is still unknown and nothing is scored. Past that point, the player is told to alert an admin. Round robin and group matches stay correctable while the tournament runs; free-for-all rounds lock once the next round exists.
- **Tournament page recognises team members**: the "next match" and "last result" lines use the player's real team in the tournament, not their global team name.
- **Admin AI conversations on a phone, shorter list**: player groups start folded, the list scrolls inside its own frame (at most about half the screen) even when groups are opened, and the empty "select a conversation" panel is hidden, so "AI admin calls" stays right below.
- **AI assistant on a phone**: the input field is no longer hidden under the bottom tab bar.
- **Profile on a phone**: the "insult filter" switch is drawn from its own track so the thumb stays inside it on every browser (Firefox included); the points history cards have a visible border and background.
- **System theme by default**: the app follows the device's light or dark setting (and changes with it); Settings now offer System / Dark / Light, and an explicit choice is kept. The browser and phone status bar take the theme colour.
- **Theme button in the phone header**, next to the settings (line sun / moon icons instead of emojis).
- **Administration on a phone**: all the tabs are reachable (edges fade, the active tab is centred), a slimmer notification banner, sections use the full width instead of a card inside a card, and lists no longer scroll inside the page.
- **Tournament list on a phone**: shorter rows with one visible action (edit) and a "more" menu (AI prompt, regenerate, hide, delete); delete is set apart in red and still asks for confirmation. The desktop list is unchanged.
- **Awards, players and settings tabs on a phone**: the awards buttons come first and the explanation folds into "How it works"; the player search has its own full-width line; the settings sub-tabs fit on one line.
- **Background tint**: a blue wash with a hard edge appeared only once the page was scrolled (the page background was hiding the mesh gradient over the first screen). The gradient is now the same everywhere and softer in the light theme.
- **Pop-ups on a phone** (full review): the AI instructions editor no longer lets the guide overlap the text area and scrolls as one sheet; the auto-translate choices wrap instead of running out of their box (full-width buttons may now wrap their label on phones); the server picker is readable in the light theme; the tournament players and live standings pop-ups no longer use text under 11 px; the avatar crop window fits short screens.
- **Languages page is desktop-only**: the tab is hidden in the phone administration and the page sends a phone back to the administration.
- **New typography**: Onest for text and Bricolage Grotesque for titles replace Inter and Outfit (bundled locally, so it still works offline).
- **Home page on a wide screen**: the public chat column grows with the screen (about 28 %, from 380 to 520 px) so it is better proportioned; nothing else on the page wraps.
- **Messages on a phone work like a messaging app**: the Messages tab reopens the last active conversation, and the contact list is one step back (arrow at the top left, like Messenger or WhatsApp). The conversation fills the space above the tab bar, so the message box is no longer hidden behind it, with or without the notification banner.
- **Settings, account card**: the avatar keeps the shape chosen on the profile and no longer shows a solid blue background behind the picture.
- **Unreachable server on the login screen**: when the saved server address no longer answers (it changed, the server is off), a clear banner replaces "Failed to fetch" and a "Find a server" button opens the server search directly.

## [1.35.0] - 2026-10-31

### 🏆 Tournament engine
- **Groups, then knockout**: single and double elimination can start with a group stage (group size and qualifiers per group). Group tables show the qualifiers; the organiser starts the knockout once every group match is played (winners seeded first, no repeated group match-up in round 1) and can go back to the groups until a knockout match is played. Players out after the groups rank behind the knockout.
- **Free-for-all as a tree**: rounds run left to right, every lobby is linked to the lobbies its players came from, with the same zoom / pan as the brackets. Qualifiers are taken per lobby.
- **Group cards** (one per group: table + matches, your group first) in the zoomable canvas; clear win/loss buttons.
- **Hide a tournament from the players** (setting up teams, fixing a score, cancellation): admins only see it, with a badge. Players and the projector no longer get it in lists, details, rankings, statistics, AI answers or notifications.
- **Format and play mode are locked once a tournament has started** (reset it to change them).
- The tournament edit dialog no longer drops the settings the server keeps for groups tournaments; existing ones are repaired at startup.

### 🐛 Tournament fixes
- **Single elimination**: the final was won by default (and the tournament flagged DONE) as soon as the first semi-final ended.
- **Free-for-all**: final ranking was inverted when the highest score wins (the default); scoring crashed when a round ended with a single-player lobby; the "Mes matchs" quick entry only sends the player's own score.
- **Finished groups tournaments**: the phase tabs no longer squeeze the bracket and the final ranking into narrow columns; "Back to the groups" is hidden once the tournament is over.
- Tournament engine sweep tests cover 2 to 17 players in every format, groups and lobbies; the backend suite now runs in about 30 seconds instead of 14 minutes.

### 📱 Players
- **Your last score stays visible** on the tournament page and in "My matches", with a hide button.
- **Score bar on the tournament page** also for free-for-all, with win / loss / draw buttons for those tournaments, and about half as tall on phones.
- **Logout button** on the Profile page; the system notification permission refreshes when you come back to the app; the theme switch keeps the page background in sync.
- **Faster, steadier game covers**: small cached WebP thumbnails instead of 1 MB originals, and images are cached by the browser.

### 🛡️ Administration
- One dialog pattern (icon header, sections, segmented choices, footer) for game, tournament and player dialogs; line icons and readable sizes across the admin tabs.
- Deleting a tournament opens a confirmation explaining what is lost.
- Game add and edit share the same dialog.

## [1.34.0] - 2026-10-30

### 🎨 Interface overhaul ("Le Labo de l'Alambic")
- **Dashboard**: "My matches" list with inline score entry, tabs (running tournaments, leaderboard, room map) and public chat on the right; compact mobile match cards.
- **Consistent type scale**: one size for page titles, section titles and tabs across every page, desktop and mobile; the sidebar shows the current page.
- **Settings** moved to the profile action bar (gear icon), next to theme and logout.
- **Pages reviewed**: Info (wider, neutral titles), Room map (empty-map guidance, confirmation before freeing all seats), Players (larger conversation pane), AI assistant (page title, history column hidden until the first conversation).
- **Line icons** instead of emojis in page titles.

### 🏆 Tournaments & brackets
- **Round robin** reworked: collapsible matchdays, current matchday highlighted, tap a row to enter a score (admin); the dashboard preview now scrolls.
- **Bracket dragging** keeps following the mouse outside the frame and allows a much wider panning range.
- "Your next match" compact card on the Tournaments page; game images on tournament buttons.

### 📺 Projector
- **Projector-grade contrast**: opaque bracket cards in both themes, lighter text blue, eliminated players readable (2.2:1 → 5.2:1), scores 7.2:1.
- **Full light theme support** (background veil, titles, gold/silver/bronze colours).
- **Progress bar** showing the time before the next screen.

### 🛡️ Administration — new "Control Room" tab
- Help calls with "View" (original conversation) or "Message player", scores to enter with "View", quick moderation with every player action (mute 15 min to 24 h, block AI, message, full profile), tournament progress.
- Player search and action drawer in Player Management; settings grouped in sections.

### 🐛 Fixes
- Reloading the Info page showed raw JSON instead of the page.
- Page changes sometimes required a manual refresh (F5).
- Hover-lifted buttons no longer bounce when the pointer rests on their bottom edge.
- Double scrollbar on the dashboard.
- Translations edited by an administrator no longer freeze updates of the default texts.

### 📱 Mobile app & Settings
- **Settings page rebuilt**: sections with icon rows, two columns on wide screens, segmented theme and language controls, consistent badges and buttons.
- System notification permission is refreshed when you return to the app; the page background follows the theme switch.
- New app icon, server picker that lists the other addresses of a server, game images and profile data load reliably, faster login screen.
- Mobile: leaderboard top 3 with unfold, team ranking, Tournaments page fits the screen without scrolling.

### 🌍 Internationalisation
- Every user-facing text now goes through translation keys; a check in `verify_i18n.py` rejects hard-coded text.

## [1.33.1] - 2026-10-22

### 🐛 Correctif Critique — Fuite Mémoire & Saturation SWAP (WebSockets)
- **Purge immédiate des connexions mortes (`broadcast`)** : Résolution d'une fuite mémoire critique où les connexions WebSocket fermées de manière inattendue (coupure réseau, veille mobile, fermeture brutale) restaient enregistrées indéfiniment dans les tables de présence du serveur, entraînant l'accumulation de milliers d'objets zombies et saturant la SWAP/RAM jusqu'au crash OOM après plusieurs jours.
- **Nettoyage garanti via bloc `finally`** : L'endpoint `/ws` de FastAPI garantit désormais l'appel systématique de `disconnect()` sur toute interruption ou exception inattendue.
- **Déploiement Production Clé-en-main** : Ajout d'un fichier `docker-compose.prod.yml` officiel utilisant l'image unifiée standalone (`aschefr/alanbix:latest`), éliminant l'exécution non désirée de Vite en mode dev (`npm run dev`) et de `--reload` en production.

## [1.33.0] - 2026-10-22


### 💬 Chat Joueurs & Équipes Enrichi (MP & Salons d'équipes)
- **Alignement complet avec le Chat Public** :
  - **Réactions Émojis en direct** : Barre rapide au survol (`👍`, `🔥`, `🏆`, `➕` avec sélecteur complet catégorisé et recherche rapide) et badges de réactions interactifs avec compteur.
  - **Réponses & Citations contextuelles** : Bouton Répondre (`↩`) avec prévisualisation au-dessus de la saisie, mise en évidence lumineuse et défilement immédiat au clic vers le message cité.
  - **Pièces jointes & Images** : Envoi de captures et mèmes (PNG, JPG, WebP, GIF jusqu'à 8 Mo) par glisser-déposer, collage depuis le presse-papiers ou bouton trombone, avec aperçu miniature avant envoi et agrandissement plein écran (lightbox).
  - **Aperçus de liens (OpenGraph)** : Génération automatique des cartes de prévisualisation des URLs partagées dans la discussion.
  - **Indicateurs de frappe en direct** : Signalement instantané des correspondants en train d'écrire ("*X est en train d'écrire...*") avec animation de points en temps réel via WebSockets.
  - **Alertes sonores & Protection** : Notification sonore discrète lors des mentions `@pseudo`, interrupteur de sourdine (`🔊`/`🔇`) et filtre de courtoisie (`🛡️`/`👁️`) intégrés à l'en-tête du chat.
  - **Exclusion stricte de l'IA** : L'assistant `@Alanbix` reste exclusivement dédié au salon public et n'intervient jamais dans les conversations privées ou les canaux d'équipes.

### 🛡️ Filtre anti-propos insultants (côté client, opt-in)
- **Filtrage personnalisé multilingue** : Les utilisateurs peuvent activer/désactiver le filtre anti-grossièretés directement dans l'en-tête du Chat (`🛡️`/`👁️`) ou dans leurs préférences de profil.
- **Masquage intelligent avec conservation début/fin** : Les mots grossiers sont masqués en préservant la première et dernière lettre (ex. `putain` -> `p****n`), gérés simplement par listes de mots séparés par des points-virgules dans les fichiers de traduction (`fr.json`, `en.json`, `es.json`) sans surcharger les clés de localisation.

### 🎮 Tournois & Gestion des Jeux
- **Changement de jeu en cours de tournoi (Game Swap)** : Possibilité de modifier le jeu associé à un tournoi déjà créé ou en cours sans perdre les scores, l'historique ou la progression de l'arbre.
- **Édition complète des tournois** : Résolution du problème d'édition (nom, règles personnalisées `custom_rules`, jeu lié et mode de verrouillage d'équipe).
- **Suppression sécurisée de jeux** : Résolution du conflit de clés étrangères SQLite lors de la suppression d'un jeu lié à des tournois. Choix entre dissociation propre (`tournament.game_id = None`) pour conserver le tournoi ou suppression intégrale en cascade.

### 👥 Équipes & Tournois
- **Accordéons / Repliage des équipes** : Boutons "Tout replier" et "Tout déplier" dans la vue "Joueurs & Équipes" pour naviguer aisément dans les tournois réunissant de nombreuses équipes.
- **Verrouillage d'équipe & Rôle de Référent/Capitaine** :
  - Support de 3 modes configurables par tournoi : Ouvert à tous, Contrôle par Capitaine/Référent, ou Contrôle strict Admin.
  - Verrouillage/déverrouillage d'équipe par le capitaine (`👑`) ou par l'administrateur.
  - Possibilité de quitter une équipe même si elle est verrouillée (empêche d'entrer sans bloquer les sorties), avec bypass administrateur complet.
- **Visibilité permanente de l'équipe** : Affichage clair du nom de l'équipe du joueur connecté dans la barre latérale permanente sous le pseudo, dans la barre de cockpit du Dashboard et dans l'en-tête du tournoi avec lien direct vers la section équipes.

### 🧭 Onboarding & Tutoriel
- **Mise à jour du parcours de bienvenue** : Intégration des explications relatives au rôle de capitaine, au verrouillage d'équipe et au filtre de chat dans l'assistant de démarrage et le guide interactif.

## [1.32.2] - 2026-10-05

### 🐛 Correction — Synchronisation Temps Réel (WebSockets & Chat)
- **Routage WebSocket multi-domaines (`VITE_API_URL`)** : Résolution du problème où le WebSocket tentait de contacter le port de développement `8000` ou l'hôte frontend au lieu de dériver l'URL depuis l'API backend (`VITE_API_URL` / `VITE_WS_URL`). Permet le fonctionnement instantané du chat et des événements sans aucun rafraîchissement (F5) sur les déploiements séparés (ex: `https://alanbix.amify-studio.fr` et `https://api-alanbix.amify-studio.fr`).
- **Heartbeat & Keepalive WebSocket (25s)** : Ajout d'un ping régulier pour empêcher la fermeture de la connexion WebSocket par les reverse proxies (Cloudflare, Nginx) lors des périodes d'inactivité.
- **Affichage optimiste des messages envoyés** : Le message posté apparaît instantanément pour l'expéditeur dès confirmation de l'API sans attendre l'écho WebSocket.


## [1.32.1] - 2026-09-27

### 🐛 Correction — Connexion Docker Standalone & Unraid

- **Rétablissement de la connexion conteneur (Port 41481)** : Correction du routage des requêtes API et WebSockets en production. Le conteneur unifié utilise désormais correctement le port unique d'Alanbix (41481) ou votre reverse proxy sans tenter de contacter le port de développement 8000.

## [1.32.0] - 2026-09-27

### 💬 Chat Public Moderne & Interactif

- **Réactions Émojis en direct** : Réagissez aux messages avec un sélecteur d'émojis complet (catégories LAN/Gaming, recherche instantanée) et un accès direct aux 4 émojis récents.
- **Réponses & Citations contextuelles** : Répondez précisément à un message avec aperçu au-dessus de la saisie et clic sur la citation pour retrouver le message d'origine dans le fil.
- **Annonces Épinglées** : Les organisateurs peuvent épingler des messages importants, visibles sous forme de bannière en haut du chat avec accès direct au message.
- **Indicateurs de saisie en temps réel** : Visibilité immédiate des personnes en train d'écrire, avec des punchlines humoristiques et le statut de réflexion du bot `@Alanbix`.
- **Alertes sonores douces** : Signal audio léger lors d'une mention directe `@votre_nom` (désactivable d'un clic avec le bouton silencieux).

### ⚡ Fluidité & Performances en LAN (Anti-Lag)

- **Protection anti-saturation (Thundering Herd)** : Fin des ralentissements réseau lors des saisies simultanées de scores ou des lancements de tournois grâce au lissage intelligent des actualisations.
- **Défilement ultra-fluide du Chat** : Chargement progressif des anciens messages à la demande (défilement continu sans saut d'écran) et affichage instantané même en cas de spam d'émojis ou de GIFs.
- **Base de données accélérée** : Indexation complète pour des temps de réponse instantanés sur l'ensemble du tableau de bord.

### 🎨 Design, Lisibilité & Cohérence Visuelle

- **Harmonisation complète des thèmes (Sombre & Clair)** : Contrastes, typographies et couleurs de fond ajustés sur toutes les pages (Règlement/Info, Profil, Arène Spectateur, Paramètres Admin).
- **Modales & Fenêtres unifiées** : Nouveau design standardisé pour toutes les boîtes de dialogue et popups avec typographie moderne (Outfit) et fermeture rapide par la touche `Échap`.
- **Studio Avatar amélioré** : Grille de transparence visible pour faciliter le détourage et l'ajustement des photos de profil.

### 🏆 Calculs & Administration

- **Affichage propre des points** : Élimination définitive des artefacts de calcul décimal (ex. `24.7 pts` net au lieu de `24.700000000000003 pts`).
- **Nouveau panneau d'administration du Chat** : Contrôles réorganisés en cartes claires, avec sauvegarde instantanée des réglages anti-spam et du slowmode.
- **Traductions complètes (i18n)** : 100 % de l'interface traduite en français, anglais et espagnol sans texte tronqué ni bouton brut.

## [1.31.0] - 2026-07-12

### Features & Bug Fixes — Performance Optimizations, Unread Messages Separator, and Theme-Aware Scroll to Bottom Button

- **Performance Optimizations**: Resolved severe waterfall load patterns in the dashboard and tournament detail pages by wrapping concurrent API requests in Svelte components with `Promise.all()`. Implemented in-memory caching for i18n database endpoints and eliminated N+1 database queries on tournament standings calculations and dashboard statistics, significantly boosting page loading speed and database concurrency.
- **Unread Message Indicators**: Integrated visual unread separator lines ("New messages") across the entire messaging ecosystem, including player-to-player direct messages, team/inter-team group channels, player AI chat, and admin AI conversations. The separator accurately highlights where a conversation continued since the last time it was viewed.
- **Theme-Aware Scroll to Bottom Button**: Added a floating quick scroll button inside chat windows, dynamically adjusting to light/dark themes using the application's CSS design tokens (`--glass-bg`, `--glass-border`, `--text-main`, `--glass-shadow` and `--hover-tint`) to ensure optimal contrast and premium appearance.
- **Backend Read-State Integration**: Updated `GET /api/ia/conversations/{conv_id}/messages`, `GET /api/ia/admin/conversations/{conv_id}/messages`, `GET /api/players/messages/{peer_id}`, and `GET /api/players/group/channel/{channel_key}` endpoints to capture and return the `last_read_message_id` before committing updates to the database.

## [1.30.2] - 2026-07-12

### Features & Bug Fixes — RAG Vectorization, LLM Rate Limit Context, and Notifications Sync

- **RAG Auto-Vectorization**: Modified `approve_rag_suggestion` to lookup the correct active Ollama instance dynamically instead of using localhost default. Added real-time refresh sync on Svelte UI using `knowledge_updated` WS events.
- **LLM Rate Limit Context Injection**: Added system prompt restrictions in `stream_query` detailing active `call_admin` cooldown/limits, allowing local and remote LLM models to know rate limits beforehand instead of generating false promises or contradicting themselves.
- **WebSocket Broadcast Simplification**: Simplified `_tool_call_admin` and `_tool_suggest_rag_entry` WebSocket broadcast tasks to use a single global `"notification_new"` event, avoiding database session context expiration (`DetachedInstanceError`).
- **Notification Details Navigation**: Added Action detail redirect buttons on RAG notifications, routing administrators directly to the `Conversations IA` tab (`tab=conversations`) and automatically scrolling to target elements.

## [1.30.1] - 2026-07-12

### Bug Fixes & Improvements — Tournament Scoring System

- **Scoring Configuration Fallbacks**: Aligned all frontend wizard, edit modals, and list displays to use consistent fallback defaults (`1.5/1.3/1.0/1.0/0.5`) matching backend settings instead of conflicting defaults (`10/6/4`).
- **Precision Floating Point Storage**: Upgraded `User.points` column from `Integer` to `Float` in the SQLite database and updated close/reopen paths to store scores rounded to 1 decimal place (`round(total, 1)`) instead of casting to `int()`.
- **Complete Elimination Rankings**: Rewrote `_compute_standings` to assign precise ranks to all players in Single and Double Elimination formats based on their round of elimination (rather than only ranking the top 3).
- **Legacy Property Removal**: Cleaned up deprecated `pts_per_goal` config property references in the frontend and replaced them with standard `pts_per_match`.

## [1.30.0] - 2026-07-11

### Features & Security — AI Admin Calls, RAG suggestions, and Real-Time Chat Sync

- **AI Admin Calls Tool & Manual Button**: Implemented the `call_admin` tool for the AI assistant and a manual "Call Admin" button for players. Added configurable anti-spam limits (cooldown period, daily user limit, global hourly limit) to prevent spam.
- **Separated Call Admin Configuration**: Split the configuration toggles so that the manual button and the AI tool calling capability can be enabled or disabled independently from the admin panel.
- **RAG Knowledge Suggestion panel**: Created a new workflow where the AI assistant can suggest additions to the RAG knowledge base. Admins can review, edit, approve, or reject suggestions directly from a newly designed "Conversations IA" section in the admin panel.
- **Multi-language Error Handling**: Modified backend cooldown verification endpoints to return structured data (`error_code` and `params`) instead of hardcoded French text. Enhanced the client API class to pass structured errors, enabling dynamic translation of cooldown limits using `$t` Svelte helper on the player's view (supporting French, English, and Spanish).
- **Notification Filtering via Active Chat Tracking**: Introduced an `/active-chat/{conv_id}` endpoint and a frontend ping interval (every 4 seconds) to track which conversation a player is actively viewing. If the player is looking at the chat window, database notifications are skipped on admin message interventions to prevent unread notification badges from flashing.
- **Real-Time WebSocket Message Deletion Sync**: Integrated WebSocket broadcasts (`ia_message_deleted`) when messages are deleted. Implemented local action locks (`isProcessingLocalAction`) on the frontend to avoid race conditions and infinite reload loops during batch message deletions.
- **AI Response Regeneration Fix**: Resolved a frontend bug where the "Retry" button on bot messages blocked the request by setting `loading = true` too early. Added support for `skip_save_user` payload flag to prevent prompt duplication in both the database and the Svelte UI during regeneration.
- **Unified Button Styling**: Replaced the default unstyled `btn-ghost` with the project-wide semi-transparent `btn-secondary` class for Dismiss (Admin calls) and Reject (RAG suggestions) actions.

## [1.29.2] - 2026-07-11

### Bug Fixes — Tournament Bracket Layout & AI Chat Context

- **Tournament Detail Sizing**: Fixed a layout bug where completed (status `DONE` or `CLOSED`) tournament bracket views and live standings collapsed in height when details were folded. Extended height-filling CSS classes (`collapsed-layout`, `split-fill`) to all non-`OPEN` tournament states.
- **AI Conversation Context Continuity**: Fixed a bug where the first kept message in the active history was systematically omitted after context truncation or compression. Changed the strict inequality (`>`) comparison operator to non-strict (`>=`) for `compressed_at` timestamp filtering in both the backend database queries and frontend Svelte state calculations.
- **AI Multi-Step Tool Calling**: Fixed an issue where the model lost context or returned generic clarification questions when follow-up queries required secondary tool calls. Corrected the tool-popping condition in `ia_queue.py` to allow multi-step tool calls up to `max_tool_rounds` (3 rounds) instead of disabling tool calls immediately after the first step.
- **AI Stream Chunk Buffering**: Fixed an issue where the streamed AI responses were frequently cut off, truncated, or incomplete. Resolved a classic stream-splitting bug in `+page.svelte` by implementing proper line-buffering to process incomplete JSON chunks at TCP package boundaries instead of discarding them.
- **SQLite WAL Mode on Windows Docker Mounts**: Fixed `OperationalError: unable to open database file` errors occurring during tool executions. Switched the SQLite journal mode from `WAL` (which uses shared memory `mmap` that is unsupported by Docker/VirtioFS mounts on Windows hosts) to `DELETE` mode.

## [1.29.1] - 2026-07-11

### Features & Refactoring — Modal Dialog Styling and Accessibility (a11y)

- **Modal Styles Unification**: Centralized CSS properties for modals, overlay dialogs, and cards into the global stylesheet (`app.css`) using `.modal-overlay-global` and `.modal-card-global` to reduce redundancy.
- **Keyboard Accessibility (a11y)**: Added global keyboard event listeners for the `Escape` key to instantly dismiss all active modal dialogs, alongside ARIA accessibility attributes (`role="dialog"`, `aria-modal="true"`, `aria-label="Close"`).
- **Accidental Close Protection**: Upgraded all modal overlays to track `mousedown` and `mouseup` events separately. This prevents overlays from closing automatically when text selections drag out of the modal card area.

---

## [1.29.0] - 2026-07-11

### Features & Bug Fixes — Tournament Registration, UI Layout, and Team Selection

- **Tournament Unregistration**: Added the ability for registered players to unregister themselves from `OPEN` tournaments. This action includes an inline confirmation dialog ("Se désinscrire ? ✓ / ✕") to avoid accidental leaves, and automatically removes the player from any registered team for that tournament.
- **Rules Card Overlay Fix**: Moved the tournament rules panel (`.hero-rules`) from the bottom-right corner to the top-right corner to resolve a visual overlap with the "S'inscrire" / "Se désinscrire" button. Also removed `backdrop-filter: blur()` from rules panels to optimize GPU rendering.
- **Welcome Wizard Team Buttons**: Introduced clickable button selectors for existing teams under the team name input field in the welcome wizard and profile page, making team selection more explicit and intuitive.
- **Dynamic LAN Event Name**: Replaced the hardcoded wizard welcome title with a dynamic greeting displaying the custom LAN event name configured by administrators (`Bienvenue à l'évènement {eventName} !`).
- **Autocompletion Cleanup**: Removed native browser input autocompletion datalists for team names to prevent visual overlap with the newly added team buttons.

---

## [1.28.0] - 2026-07-10

### Features — OpenAI API Compatibility & Auto-detection

- **OpenAI API Integration**: Migrated the AI backend communication model to support standard OpenAI-compatible API endpoints (`/v1/chat/completions` and `/v1/embeddings`), enabling seamless integration with LM Studio, llama-server, KoboldCPP, vLLM, and other standard LLM runners in addition to native Ollama.
- **Protocol Auto-detection**: Implemented automated API protocol detection during instance health checks and model listings. The system dynamically adjusts JSON payload structures, parameter keys, and chunk parsing mechanisms between native Ollama and OpenAI SSE streaming.
- **Startup Translation Cleanup Migration**: Added a startup migration to clean up outdated default translation overrides (`admin_settings_ai_instances` / `admin_settings_ai_instances_sub`) in user-modified data files. This automatically updates labels for instances to reflect the new OpenAI compatibility without affecting other customizations.
- **Synchronized i18n Labels**: Updated and synchronized instance configuration headings and descriptions across French, English, and Spanish translation dictionaries (`fr.json`, `en.json`, `es.json`) preserving UTF-8-sig encoding.

---

## [1.27.1] - 2026-07-10

### Features & UI — Room Plan and Dashboard UI Improvements

- **Tournament Tabs Stability**: Fixed a visual regression where active tournament tabs (`.running-tabs`) in the dashboard could disappear vertically upon click. Added `flex-shrink: 0` and a minimum height to stabilize the layout.
- **Leaderboard Avatar Protection**: Prevented visual compression of avatars (`.lb-avatar`) and rank badges (`.lb-rank`) by very long usernames in the dashboard leaderboard by forcing `flex-shrink: 0`. Long usernames are properly truncated with an ellipsis.
- **Team Names in Welcome Wizard**: Added dynamic and scaled (`textLength` / `lengthAdjust`) team name rendering on occupied seats in the simplified room plan shown during the welcome wizard.
- **Teammate Seat Coloring**: Implemented a distinctive orange/amber color scheme (`--map-seat-teammate-fill` / `--map-seat-teammate-stroke`) for seats occupied by teammates across all room plan views (full map, dashboard mini-map, and welcome wizard). The map legend dynamically updates to include teammates if the user has a team.
- **Teammates i18n Keys**: Added and synchronized the `map_legend_teammates` translation key in `fr.json`, `en.json`, and `es.json` (preserving UTF-8-sig encoding) for correct teammate seat rendering labels.

---

## [1.26.7] - 2026-07-10

### Features — Tournament Detail Hiding for All Players & Expandable Standings Team Members

- **Unified Hiding Behavior**: Broadened tournament details collapsing state persistence (via local storage) so that it is processed and respected for all connected player roles, not just administrators.
- **Expandable Team Standings**: Added the ability to expand team rows in both live and final standings views. When clicked, team rows reveal their member lists alongside their exact points details, inheriting placement, score bonus, and participation stats from their parent team instead of returning empty points.

---

## [1.26.6] - 2026-07-10

### Features — UX Création Tournoi & Rafraîchissement Réactif des Jeux

- **Mise à jour réactive de la liste des jeux** : La création d'un nouveau jeu depuis l'assistant de création de tournoi (vue *Tournois*) recharge désormais instantanément la liste des jeux disponibles sans forcer l'utilisateur à recharger la page.
- **Auto-sélection intelligente** : Le nouveau jeu créé est dorénavant automatiquement pré-sélectionné dans la liste déroulante du formulaire après validation, améliorant l'expérience utilisateur et éliminant une étape manuelle superflue.

---

## [1.26.5] - 2026-07-10

### Bug Fixes — Clé de traduction manquante dans l'administration

- **Correction i18n dash_stat_new** : Ajout de la clé de traduction manquante `dash_stat_new` dans les dictionnaires `fr.json`, `en.json` et `es.json` (encodage UTF-8-sig préservé) pour afficher correctement le statut "NOUVEAU" dans l'administration des conversations.

---

## [1.26.4] - 2026-07-09

### Features — Améliorations UX (Attente IA & Expansion des Notifications)

- **Restauration de l'indicateur d'attente IA** : L'état d'avancement de la réflexion du bot et le chronomètre de calcul sont maintenant correctement restaurés et continuent de tourner en direct si l'utilisateur quitte la page de discussion et y revient pendant le calcul.
- **Expansion Sélective des Notifications** : Les cartes de notification ne sont cliquables pour se déplier/replier que si leur longueur de texte dépasse 140 caractères. Les notifications courtes ne déclenchent plus l'effet visuel de pointeur et restent statiques.
- **Ajustement Visuel des Notifications Lues** : Opacité des notifications lues adoucie à `0.85` (au lieu de `0.7`) pour garantir un excellent confort de lecture tout en gardant une légère distinction.
- **Régulation Multilingue de la longueur des Annonces IA** : Ajustement des descriptions de schémas de tools en anglais pour ordonner au LLM de formuler des messages d'alertes directs, brefs et limités à 250 caractères maximum, dans la langue d'origine utilisée par l'utilisateur.

---

## [1.26.3] - 2026-07-09

### Bug Fixes — Robustesse du Store Page SvelteKit

- **Résilience du Store Page SvelteKit** : Ajout de guards de sécurité (`$page?.url?.pathname`) dans le layout racine pour éviter un crash Javascript (page blanche) lors de l'initialisation asynchrone des composants après déploiement.

---

## [1.26.2] - 2026-07-09

### Bug Fixes — Cache-Control & Correctifs Déploiement

- **Gestion Optimale du Cache (Zéro CTRL+F5)** : Ajout d'en-têtes de cache fins sur la route de distribution SPA. Le fichier `index.html` est servi avec `no-cache, must-revalidate` (toujours rafraîchi pour charger les nouveaux assets après mise à jour), tandis que les fichiers JavaScript/CSS hashés de SvelteKit bénéficient d'un cache longue durée (`immutable`).

---

## [1.26.1] - 2026-07-09

### Bug Fixes — File d'attente d'Auto-Titrage IA & Corrections Stabilité

- **Intégration Queue d'Auto-Titrage** : Enregistrement correct des tâches d'auto-titrage en tâche système de priorité arrière-plan (`priority=20`) dans le gestionnaire de file d'attente IA global.
- **Résolution du blocage (Regression)** : Correction d'une collision de portée de variable Python (`UnboundLocalError` sur `queue_manager`) dans la route `/ia/stream` qui bloquait le streaming des réponses de l'assistant.
- **Suppression du Code Mort** : Retrait de l'ancien endpoint direct `POST /ia/auto-title/{conv_id}` qui contournait la file d'attente d'Ollama et générait des contentions de GPU.
- **Protection Race-Condition** : Ajout d'une vérification à l'écriture pour s'assurer que l'auto-titrage n'écrase pas un titre personnalisé saisi manuellement par l'utilisateur pendant l'attente en queue.
- **Couverture de Tests Unitaire accrue** : Ajout de 4 nouveaux tests unitaires validant la limite de concurrence par GPU, le routage interne de la queue, la protection contre les réinscriptions et la gestion des titres manuels (51/51 tests au vert).

---

## [1.26.0] - 2026-07-09

### Features — Performance Mode IA & Suivi Présence Joueurs

- **Option A (Optimisé - Intercept)** : Résolution de la latence de l'assistant IA avec streaming immédiat et interception à la volée des tool calls Ollama (latence réduite de 30s à moins de 2s).
- **Titrage Gemma Robuste** : Passage à l'API `/api/generate` (Ollama) pour corriger les réponses tronquées et intégration de la détection multilingue dynamique des titres par défaut.
- **Suivi Présence 100% Mémoire** : Tracker en mémoire vive (`ACTIVE_USERS`) évitant les verrous de base de données SQLite et assurant un site fluide.
- **Point Vert de Présence** : Visualisation en temps réel de l'état de connexion ("En ligne") sur les avatars (dans l'annuaire des joueurs et l'en-tête de chat) ainsi que dans l'administration (avec wrapper Svelte pour éviter toute coupure ou troncature visuelle).
- **Support i18n Complet** : Traduction dynamique de l'état "En ligne" en français, anglais, et espagnol.

---

## [1.25.4] - 2026-07-09

### Bug Fixes — AI Chat Takeover & i18n Translation Tasks

- **Dynamic Admin Override Updates**: Configured the player AI chat interface to immediately toggle the "Admin Override / Takeover" banner when the admin takes or hands back control, without requiring a page refresh (F5). Broadcasts a WebSocket message (`admin_override_updated`) from the backend when overridden, which Svelte listens to live.
- **Translation Queue Visibility**: Registered bulk translation tasks in the global `ia_queue` manager. Bulk translation runs now correctly appear in the active tasks section of the Admin Settings & AI Queue page in real-time, notifying the dashboard of status changes.

---

## [1.25.2] - 2026-07-09

### Bug Fix — Tournament Team Building

- **Fixed Hidden Team Composition for New Tournaments**: Restored visibility of detail sections (info cards, participant pool, team builder) for tournaments in `OPEN` status. A previous change (v1.23.1) made all detail sections conditional on the `showDetails` toggle, but the toggle button was only rendered for `RUNNING`/`DONE`/`CLOSED` statuses — causing `OPEN` tournaments to have everything hidden with no way to toggle it back when localStorage had `showDetails=false`.

---

## [1.25.0] - 2026-07-08

### Features & UI — Room Layout Editor

- **Toolbar Styling Harmonization**: Standardized height, font size, padding, and borders across all buttons and selects in the room editor toolbar. Replaced default browser select elements with modern custom SVG arrow indicators.
- **Creation-Only Collision Avoidance**: Integrated an axis-aligned bounding box (AABB) collision detection system that automatically shifts newly added tables, seats, and furniture on creation if they would overlap with existing items.
- **Seat-Specific Collision Filtering**: Refactored seat collision checks so that seats are only evaluated against other seats. This allows seats to be successfully added on top of tables without being shifted away by table collision footprints.
- **Unrestricted Dragging & Resizing**: Dragging and resizing actions remain completely free and non-blocking, ensuring full usability of the layout and restoring functionality to resizing handles.
- **Inline SVG Delete Confirmation**: Added an inline warning overlay inside the table SVG box with confirmation ✓ and cancel ✕ controls positioned clearly above the table at the top-right (preventing overlaps and click blockage behind seats).
- **Cascade Seat Deletion**: Deleting a table now automatically removes all associated seats and unassigns seated users via backend API callbacks.
- **Direct Seat Addition & Reflowing**: Rendered a green circular "+" button as a ghost seat preview at the next vacant grid space on the table. Configured the layout grid scanner (`findFirstFreeSlot`) to skip already occupied absolute positions, ensuring correct seat reflowing and preventing seat overlapping when tables are resized.
- **Intelligent Sequential ID Re-use**: Configured tables, seats, and furniture to automatically scan and occupy the lowest available numerical gap in names (e.g. recreating Table 3 or Seat 2 if they were deleted) rather than always incrementing past the maximum index.
- **Coordinated Seat Rotation**: Configured associated seats to automatically track the table's orientation and center point during user rotation, rotating along a perfect 2D arc.
- **Dynamic Viewport Centering & Auto-Focus**: Replaced hardcoded boundaries in the "Recentrer" button (`resetView`) with a bounding box calculation of all active layout components. Focused elements are centered on initial load with a tight, optimal padding of `15px`.
- **Spectator Map Reactivity & Padding**: Fixed Svelte compiler dependency tracing on the spectator layout map by explicitly passing `allUsers` to `getOccupant`, ensuring occupied/free seat counts and avatars update live via WebSockets. Reduced margins to `15px` to match the editor.
- **Key Tracking for Instant Removals**: Appended unique keys `(id)` to the Svelte `{#each}` loops for tables, seats, and furniture. This resolves Svelte's index-based DOM recycling, causing deleted seats to vanish instantly instead of making remaining seats slide weirdly across the map coordinates.

## [1.23.1] - 2026-07-08

### Bug Fixes — Tournament Standings & UI

- **Fixed Points Distribution & Final Standings**: Aligned the final standings calculation on tournament close with the live standings projection (`_compute_projected_standings`). This resolves the issue where only the top 3 players on the podium were shown, and all other participants/teams were incorrectly listed individually with `0 pts` (due to an ID mismatch between user IDs and team IDs).
- **Fixed Premature Tournament DONE State**: Corrected the tournament completion detection in the backend to ensure that both scores of the final match are entered and different before marking a tournament as `DONE`, preventing premature UI updates and admin panel disruption when entering only the first score of the finals.
- **Frontend Detail Section Collapsing**: Modified the tournament details, registered player pool, and team composition sections to strictly respect the `showDetails` toggle state across all tournament statuses (`RUNNING`, `DONE`, `CLOSED`). The "Show Details" button now remains active and functional in all states.

---

## [1.23.0] - 2026-07-06

### Features — AI Assistant & Network Diagnostics

- **Client-side Network Diagnostics (Option 5)**: Enabled the AI assistant to perform network diagnostics (`ping_host`, `traceroute_host`, `dns_lookup`, `scan_local_network`) directly from the user's browser, overcoming the network isolation limitations of Docker containers.
  - **Asynchronous Tool Execution**: Converted the backend `execute_tool` logic to an async pipeline to support waiting for browser client responses.
  - **Client Tool Callback Integration**: Pushes a new SSE signal (`client_tool_call`) with parameters and a unique `call_id` to trigger SvelteKit actions.
  - **New API Endpoint**: Added `POST /ia/client-tool-response/{call_id}` to resolve pending diagnostics securely.
  - **SvelteKit Integration**: Implemented `runClientTool()` in Svelte which performs parallel HTTP and HTTPS probes (to bypass router filters/drops), Cloudflare DNS-over-HTTPS queries, and returns raw latency and status data.
  - **Automated Tests**: Created `backend/tests/test_network_diagnostics.py` verifying full async flow, correct responses for existing hosts (e.g. `192.168.22.1`), and timeouts/failures for offline ones (e.g. `192.168.30.100`).

---

## [1.22.0] - 2026-07-06

### Features — Administration & Games

- **Unified Admin View**: Merged the separate "Games Library" tab into the main "Tournaments & Games" tab. The tournaments list and the games gallery are now vertically stacked, providing a single cohesive page.
- **Inline Game Addition**: Organizers can now add new games directly from Step 1 of the tournament creation wizard via a `➕` button. The newly created game is automatically selected without clearing other form fields.
- **Integrated WYSIWYG Editor for Rules**: Replaced plain text areas for rules with the `EasyMDE` rich Markdown editor in both the **Add Game** modal and the **Edit Game** modal. Added responsive layout wrapping and visual theme overrides for dark mode.
- **Aesthetic Improvements**:
  - Point distribution labels (Gold, Silver, Bronze, Participation, and Bonus/Score) are now aligned horizontally on a single row using a flexbox layout, with `white-space: nowrap` to prevent text wrapping.
  - Section titles within the edit modal are now flex-aligned with their emojis.
- **New Point Allocation Defaults**: Updated default points values for new tournaments to match the new custom defaults: Winner (1.5), Second (1.3), Third (1.0), Participation (1.0), and Match/Goal Bonus (0.5).
- **Customizable SearXNG Search Engine**: Organizers can now configure their own self-hosted SearXNG instance URL for game cover searches directly in the Administration settings.
  - Added a **Test Validity** button to ensure the configured instance is reachable and supports JSON output format.
  - By default, the search engine URL is set to an empty string (`""`) for private and secure-by-default operation.
- **Dynamic Browser Tab Titles**: The browser tab title now displays the name of the LAN (configured by the admin as `event_name`) followed by the currently open page name (e.g., `Alanbix LAN - Tournois` or `Alanbix LAN - Mon Profil`).
  - Tab titles are automatically translated in real-time according to the selected user language.
  - Dynamic subpages (such as individual tournament pages) update the title automatically with their specific names (e.g., `[LAN Name] - [Tournament Name]`).
  - The administration panel dynamically appends the currently active tab (e.g., `[LAN Name] - Administration - Gestion Joueurs`).
  - Updates to the LAN name propagate instantly across all active tabs in real-time when changed by an admin.

### Maintenance & Bug Fixes

- **Unit Test Stability**: Added a `pick_instance` mock in translation unit tests to bypass the 503 error caused by empty test databases, ensuring `pytest` suites execute successfully in clean environments.
- **Backend VERSION Alignment**: Aligned the backend `VERSION` file with the root version (`1.21.0`) and cleared parity BOM markers that were causing tests to fail.

---

## [1.21.0] - 2026-07-05

### Features — AI Chat

- **Message timestamps**: Each AI assistant and user message now displays the time it was sent. Timestamps on user bubbles are rendered in a lighter color for readability.
- **Conversation auto-naming v2**: The automatic naming now uses up to 6 messages (3 user + assistant exchanges) instead of only the first user message, producing significantly more meaningful titles. The trigger still fires after the first response, using whatever context is available.
- **Manual conversation rename**: A ✏️ rename button now appears on hover over each conversation in the sidebar. Clicking it opens a rename modal with a text field (Enter to confirm) and an **AI Suggestion** button.
- **AI title suggestion — fire-and-forget via queue**: Clicking "AI Suggestion" returns immediately (`{status: "pending"}`) and routes the generation through the `IAQueueManager` as a `title_suggestion` task (priority 5, between admin and player). The result is pushed back to the frontend via WebSocket (`title_suggestion_ready`), making the task visible in the queue panel and properly coordinated with chat requests. No more HTTP blocking on Ollama.
- **New API endpoints**:
  - `PATCH /ia/conversations/{id}/title` — manual rename with broadcast
  - `POST /ia/conversations/{id}/suggest-title` — async suggestion enqueued via IAQueueManager
- **New queue task type**: `title_suggestion` added to `ia_queue.py` with dedicated `_process_title_suggestion()` method and WebSocket result broadcast.
- **i18n**: 7 new translation keys (`ai_tooltip_rename`, `ai_rename_modal_title`, `ai_rename_placeholder`, `ai_rename_suggest`, `ai_rename_suggesting`, `ai_rename_save`, `ai_rename_cancel`) added to all 6 locale files (fr/en/es × static/data).

### Bug Fixes

- **Retry pipeline**: Fixed a broken response pipeline after the "Retry" button was clicked — the response was silently lost due to a missing `full_response` propagation in the SSE event generator.
- **Ghost message on restart**: Fixed a bug where the `firefox` user account received a duplicate AI message containing the current time on every backend restart, caused by an orphaned system prompt entry in the database.
- **`api.patch()` missing**: The `api.ts` helper was missing the `patch` method, causing the manual rename save button ("Renommer") to silently fail. Added `patch` alongside the existing `put`, `post`, `delete` methods.

### Architecture

- **Queue integration for background AI tasks**: Title suggestion is now a first-class `IAQueueManager` entry, using `user_id=0` (system task) and `priority=5` to avoid the per-user queue limit while still being processed in order behind active chat requests.

---

## [1.20.0] - 2026-07-05

### Features — AI Assistant

- **High-Priority AI Tools**: Implemented 4 new high-priority tools for the AI assistant (`get_live_matches`, `get_team_roster`, `get_player_match_history`, and `get_awards`).
- **Medium-Priority AI Tools**: Implemented 4 new medium-priority tools for the AI assistant (`get_upcoming_matches`, `get_files`, `get_player_rank_progression`, and `get_bracket_detail`).
- **Fuzzy Name Matching**: Added orthographic error tolerance using `difflib` so that user queries about players, teams, tournaments, and games are accurately resolved even with spelling mistakes.
- **Robust Automated Tests**: Created `backend/tests/test_ia_tools.py` containing comprehensive unit tests verifying the correctness of all AI tools and fuzzy matching logic.

## [1.19.0] - 2026-07-05

### Améliorations — Assistant IA

- **Refonte de la personnalité d'Alanbix** : Le prompt système a été entièrement restructuré en 4 sections claires (`=== IDENTITÉ ===`, `=== CONTEXTE ===`, `=== STYLE ===`, `=== RÈGLES ===`). L'IA adopte désormais une personnalité gauloise assumée (clin d'œil à Astérix), un ton de copain passionné plutôt que d'assistant corporate, et est moins focalisée sur le coaching stratégique.
- **Refonte du prompt de clôture de tournoi** : Le `tournament_closing_prompt` est réécrit dans un style de commentateur gaulois enthousiaste — métaphores de sangliers, potions magiques, menhirs — avec humour et sarcasme.
- **Éditeur de prompt système** : Ajout d'une modale d'édition plein écran accessible depuis le panneau Administration > IA. La modale offre une grande zone de texte monospace pour éditer le prompt, un panneau de guide avec 4 blocs cliquables (Identité / Contexte / Style / Règles) et boutons « Insérer le bloc », ainsi qu'un panneau de conseils pour les nouveaux administrateurs.
- **25 nouvelles clés i18n** (`admin_prompt_modal_*`) ajoutées dans les fichiers `fr.json`, `en.json` et `es.json` (couches `static/i18n/` et `data/i18n/`).
- **Documentation IA** : Création de `docs/ia_improvements.md` listant 14 suggestions d'améliorations futures pour l'assistant (nouveaux outils de lecture et d'écriture).

### Améliorations — Internationalisation (i18n)

- **Indicateur de traduction modifiée** : Dans la page d'administration des langues, un badge visuel ("Modifié") indique désormais à l'administrateur quelles clés de traduction ont été personnalisées et s'écartent des valeurs par défaut fournies par l'application.
- **Restauration des valeurs par défaut** : Ajout d'un bouton de restauration (↺) permettant de rétablir instantanément la valeur d'usine d'une clé de traduction spécifique sans affecter le reste de la personnalisation.
- **Nouvelles clés i18n** (`admin_languages_custom_indicator`, `admin_languages_custom_tooltip`, `admin_languages_restore_tooltip`) intégrées de base dans les 3 langues.

## [1.17.10] - 2026-06-20

### Maintenance & CI/CD

- **Changelog Updates**: Corrected the application changelog formatting and visibility.
- **Strict Translation Verification (i18n)**: Enhanced the verification script to perform exhaustive checks across all translation JSON files, ensuring perfect key synchronization, absence of empty translations, and whitelist/blacklist controls for emojis.
- **Docker Release Safeguard**: Integrated the verification check into the build script to prevent publishing incomplete translation files to Docker Hub.
- **GitHub Actions Workflow**: Added CI checks on pushes and pull requests to enforce translation consistency and synchronization automatically.

## [1.17.9] - 2026-06-20

### Maintenance

- **Release fixes**: Re-released verification tooling fixes.

## [1.17.8] - 2026-06-19

### Améliorations & Corrections de bugs

- **Optimisation de la vue Spectateur & Dashboard** : Harmonisation des vues de brackets. Pour le Double Élimination, le Winner Bracket et le Loser Bracket sont maintenant affichés en couches distinctes (empilés verticalement sur la vue Spectateur) afin de prévenir la compression horizontale sur les résolutions standards.
- **Lisibilité en mode Spectateur** : Le format Round Robin dispose d'un fond de carte contrasté semi-transparent et de textes blancs à fort contraste pour rester parfaitement lisible au-dessus des arrière-plans cinématiques de jeux. Le format FFA a été revu avec une disposition fluide (`flex-wrap`) et dynamique (hauteur `fit-content`) qui élimine tout grand espace vide superflu entre les manches.
- **Sécurité et Robustesse de saisie de scores** : Le backend rejette désormais toute soumission de score de match contenant un joueur TBD (ID 0) afin d'éviter la corruption des brackets. Les scores saisis sont fusionnés intelligemment avec les scores existants pour prévenir les conditions de concurrence et les écrasements accidentels.

## [1.17.7] - 2026-06-19

### Améliorations

- **Identification visuelle du joueur dans le bracket** : Le pseudo du joueur connecté (ou le nom de son équipe en mode équipes) est désormais mis en surbrillance dans l'arbre de tournoi avec un fond bleu accent et une bordure latérale distinctive. Le highlight est adapté aux deux modes clair/sombre et fonctionne dans tous les formats de bracket (Single/Double Élim, Round Robin, FFA).

## [1.17.6] - 2026-06-19

### Corrections de bugs

- **Saisie de score sur match TBD** : Correction d'un bug permettant à un joueur en attente d'adversaire (TBD) de saisir et valider un score. Les champs de saisie sont désormais masqués et le backend rejette toute tentative de soumission de score sur un match dont l'adversaire n'est pas encore déterminé.

## [1.17.5] - 2026-06-19

### Corrections de bugs

- **Modales Non-Intrusives (G-08)** : Remplacement de l'utilisation de `window.confirm` par une modale de confirmation inline lors de l'annulation d'une manche FFA.
- **Robustesse des tests unitaires** : Correction des tests unitaires i18n suite à l'introduction de la séparation des répertoires de traduction en environnement de production et de données utilisateur.

## [1.17.4] - 2026-06-19

### Corrections de bugs

- **Persistance des illustrations de jeux (Docker)** : Les images de couverture des jeux étaient stockées dans un dossier éphémère du conteneur (`/app/static/uploads/games/`) et disparaissaient à chaque redémarrage ou mise à jour Docker. Elles sont désormais stockées dans le volume persistant `/app/data/game_images/`. Une migration automatique au démarrage déplace les fichiers existants et met à jour les chemins en base de données.

### Maintenance

- **Nettoyage de sécurité pour la release** : Retrait des fichiers `.bak` du dépôt Git, ajout de `test_api.py` et `*.bak` au `.gitignore` pour éviter l'inclusion de fichiers de développement ou de sauvegarde dans les releases publiques.

## [1.17.3] - 2026-06-19

### Améliorations & Corrections de bugs

- **Mutualisation de la modale d'édition des tournois** : Création d'un composant unique réutilisable `EditTournamentModal.svelte` et suppression de la duplication de code entre les pages tournois joueurs et administration.
- **Correction sur le Plan de Salle** : Résolution d'un bug d'affichage qui affichait l'expression ternaire JavaScript brute au lieu de la traduction dynamique correcte lorsque le joueur n'avait pas de siège. Simplification et uniformisation des instructions de navigation en "Clic pour naviguer." dans les langues supportées.
- **Traduction de la page Assistant IA** : Extraction et localisation des 14 phrases de chargement gauloises et du titre par défaut des conversations dans les fichiers i18n (`fr.json`, `en.json`, `es.json`) ; mise à jour du backend pour supporter les détections d'auto-titre sur les titres par défaut traduits.
- **Redimensionnement dynamique et cohérent de la Sidebar** : Détection automatique en JavaScript du retour à la ligne des libellés de navigation de la barre latérale, avec réduction uniforme de la taille de police (jusqu'à `0.75rem`) pour éviter les retours à la ligne inesthétiques tout en conservant une cohérence visuelle parfaite.

## [1.17.2] - 2026-06-19

### Corrections de bugs & Internationalisation (i18n)

- **Résolution du mix de langues (français/espagnol)** : Remplacement de tous les textes codés en dur en français par des appels réactifs `$t(...)` dans le composant de gestion des tournois.
- **Support complet de la pluralisation espagnole** : Correction dynamique du suffixe de pluriel pour "Jugador" (qui passait de "Jugador" à "Jugadors") pour afficher correctement "Jugadores" en espagnol en fonction du store de langue active (`currentLang`).
- **Synchronisation globale des fichiers de langues** : Mise à jour et alignement des clés manquantes dans `fr.json`, `en.json` et `es.json` tant dans la configuration d'usine (`static/i18n`) que dans les surcharges utilisateur (`data/i18n`).

## [1.17.1] - 2026-06-18

### Nouvelles fonctionnalités

- **Seeding automatique des fichiers de langue au démarrage** : Copie automatique des fichiers d'usine (`fr.json`, `en.json`, `es.json` complet) dans le dossier de données de l'utilisateur (`data/i18n/`) s'ils n'existent pas encore, pour faciliter la prise en main et la personnalisation par l'utilisateur.

### Corrections de bugs

- **Chargement dynamique des langues modifiées** : Correction de l'application Svelte pour charger dynamiquement les fichiers i18n depuis l'API de fusion `/api/i18n/{lang}` au lieu de `/static/i18n/`, permettant de prendre en compte immédiatement les modifications locales ou de nouvelles langues (comme l'espagnol).
- **Ajustement de la hauteur d'affichage (Viewport Scroll)** : Correction de la hauteur des conteneurs pour éliminer les barres de défilement externes indésirables sur la page d'administration des langues en forçant `.container` et `.lang-page` à 100% de la hauteur disponible.
- **Sécurité et filtrage des langues** : Interdiction d'utiliser ou de l'ister les routes réservées de l'API (comme `bulk-translate` ou `auto-translate`) comme codes de langue valides et suppression des fichiers correspondants.

## [1.17.0] - 2026-06-18

### Nouvelles fonctionnalités

- **Système d'internationalisation complet (i18n)** — Mise en place d'une architecture multilingue intégrale pour l'application :
  - **Store réactif Svelte** (`i18nStore.ts`) : Chargement asynchrone des traductions depuis l'API, sélection de la langue avec persistance `localStorage`, helper `$t()` avec interpolation de variables (`{name}`, `{count}`), et mapping des drapeaux par code langue.
  - **Backend i18n** (`/api/i18n`) : Endpoints CRUD complets pour la gestion des langues (GET, POST, PUT, DELETE), avec système de merge bicouche (`static/i18n/` ← fichiers livrés, `data/i18n/` ← éditions utilisateur).
  - **Traduction automatique par IA** : Endpoint dédié utilisant la file Ollama pour traduire les clés i18n d'une langue source vers une langue cible, avec nettoyage automatique du markdown et des guillemets parasites.
  - **Fichiers de langue** : `fr.json` (850+ clés), `en.json` (traduction complète), support de nouvelles langues (ex: `es.json`).
- **Page d'administration des langues** (`/dashboard/admin/languages`) — Interface complète de gestion des traductions :
  - **Éditeur bicolonne** : Vue côté-à-côté de la langue de référence et de la langue cible, avec catégorisation automatique par préfixe de clé (Sidebar, Dashboard, Tournois, IA, etc.).
  - **Navigation par catégories** : Barre latérale avec compteurs de clés manquantes par catégorie et badge de progression.
  - **Traduction individuelle & en masse** : Bouton de traduction IA par clé, traduction en lot (toutes les clés ou seulement les vides), avec barre de progression et bouton d'annulation.
  - **Recherche et filtrage** : Recherche instantanée dans les clés, valeurs source et cible.
  - **Persistance des catégories repliées** : L'état de collapse des catégories est sauvegardé en `localStorage`.
  - **Toasts de confirmation** : Feedback visuel pour toutes les actions (sauvegarde, suppression, synchronisation, traduction).
  - **Modales de confirmation inline** : Confirmations de suppression de langue via popover sous le bouton (sans titre, Valider/Annuler) avec fond opaque, conformément aux règles du projet.
- **Synchronisation des clés manquantes** — Détection et ajout automatique des clés absentes d'un fichier de langue par rapport à la référence (`fr.json`) :
  - **Distinction clés absentes vs non-traduites** : Nouveau compteur `structuralMissingCount` différenciant les clés manquantes du fichier (🔑 rouge) des clés présentes mais vides (⚠️ orange).
  - **Bandeau d'alerte** : Notification visuelle rouge lorsque des clés structurelles sont manquantes (typiquement après une mise à jour de l'app), avec explication et bouton de synchronisation intégré.
  - **Endpoint `/api/i18n/{lang}/sync`** : Ajout des clés manquantes avec valeurs vides, retour du nombre de clés ajoutées.
- **Optimisation i18n — Regroupement des doublons** : Factorisation des clés de traduction dupliquées pour réduire la taille des fichiers de langue.
- **Sélecteur de langue dans le menu** : Nouveau dropdown de sélection de la langue dans la barre latérale du dashboard, avec drapeaux emoji et persistance du choix.

### Corrections de bugs

- **Accès aux boutons inline après blocage IA** : Correction d'un bug permettant aux joueurs bloqués par l'IA de continuer à accéder aux boutons d'action dans les conversations.
- **Synchronisation des clés ES** : Correction du backend qui retournait une erreur 404 pour les langues avec un fichier vide (`{}` est falsy en Python). La condition a été corrigée de `not target_data` à `target_data is None`.
- **Prompt de tournois localisé** : Déplacement du prompt système IA des tournois dans les fichiers i18n pour permettre sa traduction.
- **Éditeur d'image de profil** : Correction de la sauvegarde du crop/zoom/couleur de fond et réouverture du modal à l'édition au lieu d'un prompt de fichier.

## [1.16.2] - 2026-06-14

### Corrections de bugs

- **Historique des versions (Docker Hub / Unraid)** : Correction de la séquence de copie dans le `Dockerfile.standalone` qui provoquait l'écrasement du `CHANGELOG.md` par un fichier vide temporaire lors de la génération de l'image de production.

## [1.16.1] - 2026-06-14

### Corrections de bugs & Résilience

- **Résilience de démarrage (Redirect Loop)** : Résolution d'une boucle infinie de redirection clignotante entre la page de connexion et le tableau de bord en cas de serveur injoignable, hors ligne ou en cours de redémarrage.
- **Écran de chargement unifié** : La page de connexion reste sur l'écran de chargement avec le logo animé tant que la vérification de session n'est pas finalisée, évitant tout clignotement ou affichage prématuré du formulaire.
- **Retry automatique & Manuel** : Ajout d'une relance automatique de connexion toutes les 3 secondes en cas de défaillance réseau, accompagnée d'un bouton de tentative manuelle "🔄 RÉESSAYER".

## [1.16.0] - 2026-06-14

### Nouvelles fonctionnalités & Améliorations

- **Éditeur d'Avatar Visuel (Canvas)** : Ajout d'une interface modale interactive à l'importation de l'image de l'avatar (zoom 0.5x à 4x, et recadrage/déplacement par glisser-déposer sur PC et mobile).
- **Couleur de fond personnalisée** : Option de choix d'une couleur de fond (Transparent, Blanc, Noir, Bleu Alanbix, Sombre ou Couleur personnalisée via un color picker) pour remplir les parties transparentes des images PNG à l'importation.
- **Sélecteur de format d'affichage** : Option permettant de choisir le format de rendu de l'avatar (Cercle, Carré arrondi, Carré pur) enregistré en base de données.
- **Propagation globale du masque d'avatar** : La forme de l'avatar choisie par chaque joueur est répercutée partout où son icône est affichée (Sidebar, Dashboard Leaderboard, Trophées de profil, Messagerie instantanée, Chat IA, Brackets de Tournois, Plan de salle 2D et Mode Projecteur public).
- **Optimisations de performances** : Remplacement des filtres de flou lourds (`backdrop-filter`) par un assombrissement opaque (`rgba(0, 0, 0, 0.9)`) pour économiser les ressources processeur des utilisateurs.
- **Ergonomie** : Blocage automatique de la sélection de texte durant le déplacement de l'image de l'avatar pour éviter les comportements confus.
- **Plan de salle optimisé** : Réduction légère de la taille des icônes d'avatars de la carte 2D (de 22px à 18px) pour conserver l'affichage du nom de l'équipe même lorsqu'un avatar est présent.

## [1.15.5] - 2026-06-06

### Corrections de bugs

- **Synchronisation des versions** : Alignement complet des numéros de version (v1.15.5) entre le code (package.json), le fichier système et l'affichage de l'interface.
- **Affichage des notes de mise à jour (Unraid)** : Correction du `Dockerfile` qui ne copiait pas les fichiers métadonnées, empêchant la lecture du CHANGELOG dans l'image de production unifiée.


## [1.15.4] - 2026-06-06

### Nouvelles fonctionnalités & Améliorations

- **Redimensionnement du chat (Joueurs)** : Ajout d'une barre de redimensionnement permettant d'élargir le panneau de conversation jusqu'à 70% de la largeur de l'écran. L'ajustement est sauvegardé de manière persistante.
- **Animation de l'écran de chargement** : Ajout d'une animation dynamique de "distillation" (logo incliné, bulles, effet de pulsation) sur l'écran de chargement principal.
- **Interface Admin (IA)** : Augmentation de la taille des champs de saisie pour les prompts de l'IA. La hauteur des encarts s'ajuste désormais parfaitement entre les différentes colonnes.

### Corrections de bugs

- **Arbres de tournois** : Désactivation de la sélection de texte lors du glisser-déposer à la souris pour éviter les comportements inattendus lors du déplacement sur la page.
- **Affichage des dates (TimeAgo)** : Correction du calcul du décalage horaire pour les notifications et les messages de discussion. Les dates retournées par le serveur sont maintenant correctement interprétées en UTC afin de refléter l'heure locale exacte de l'utilisateur.


## [1.15.3] - 2026-06-06

### Nouvelles fonctionnalités

- **Suivi et notifications des réponses IA / Admin pour le joueur** :
  - **Badge sur le lien de navigation** : Un compteur rouge s'affiche à côté de l'onglet « Assistant IA » dans la barre latérale pour notifier le joueur lorsqu'une réponse de l'IA (ou une intervention d'un administrateur) est reçue s'il se trouve sur une autre page.
  - **Highlight et badge Nouveau en temps réel** : Dans l'interface de l'IA, les conversations contenant des réponses non lues sont mises en évidence par une bordure verte et un badge « Nouveau ».
  - **Gestion en temps réel** : La mise à jour s'effectue instantanément via WebSocket (aucun F5 requis), et l'état lu est réinitialisé dès que le joueur sélectionne ou charge la conversation concernée.
  - **Pas de doublons** : L'envoi d'un message par l'admin n'affiche plus de double toast (la notification système se chargeant du message classique).

## [1.15.2] - 2026-06-06

### Corrections de bugs

- **Badges non lus en temps réel (Admin - Conversations IA)** :
  - **Aucun F5 nécessaire** : Les badges « Nouveau » et le compteur de l'onglet « Conversations IA » se mettent à jour en temps réel via WebSocket, sans rechargement de page.
  - **Disparition immédiate au clic** : Le badge vert et le highlight d'une conversation disparaissent instantanément quand l'administrateur clique dessus (mise à jour optimiste locale avant l'appel API).
  - **Anti-réintroduction** : `loadAdminConversations()` préserve maintenant l'état lu de la conversation active, empêchant le serveur de réintroduire le badge après un rafraîchissement de liste.
  - **Distinction user vs bot** : Le backend envoie maintenant un champ `role` dans les événements WebSocket `chat_updated` ; seuls les messages de rôle `user` incrémentent le compteur non lu pour l'administrateur (pas les réponses de l'IA).
  - **Badge dès le chargement** : Le badge de l'onglet « Conversations IA » est calculé dès le chargement de la page d'administration, sans avoir à cliquer sur l'onglet.

## [1.15.1] - 2026-06-06

### Nouvelles fonctionnalités

- **Compteur et suivi des messages non lus (Administration - Conversations IA)** :
  - **Badge sur l'onglet** : Affichage dynamique du nombre total de messages non lus par l'administrateur à côté de l'intitulé d'onglet "Conversations IA".
  - **Détails par discussion** : Indication du nombre exact de nouveaux messages non lus (ex: `2 nouveaux`) sur chaque carte de conversation de la liste latérale.
  - **Highlight dynamique** : Conservation de la bordure verte d'accentuation sur les conversations tant que l'administrateur ne les a pas lue.
  - **Marquage comme lu automatique** : Une conversation est automatiquement marquée comme lue au moment où l'administrateur clique pour l'ouvrir.

## [1.15.0] - 2026-06-06

### Nouvelles fonctionnalités

- **Modale de statistiques des joueurs (Leaderboard)** -- Clic sur un joueur dans le leaderboard (ou dans la liste des membres d'une équipe) ouvre une modale opaque affichant ses statistiques détaillées :
  - **Résumé des stats** : Points totaux accumulés, nombre de participations à des tournois et nombre de trophées remportés.
  - **Tournois & Inscriptions** : Liste des tournois auxquels le joueur participe ou est inscrit, avec badge d'état (`INSCRIT`, `EN COURS`, `TERMINE`), rang final, et répartition détaillée des points (participation, placement, score/bonus).
  - **Trophées & Distinctions** : Liste des récompenses spéciales (awards) décernées au joueur.
- **Amélioration du monitoring de l'onglet "Conversations IA" (Administration)** -- Ajout d'indicateurs d'état et d'activité des conversations pour les administrateurs :
  - **Dernière activité & Tri** : Affichage de la date et de l'heure du dernier message avec tri automatique par ordre de récurrence (récentes en premier).
  - **Aperçu du dernier message** : Affichage d'un court extrait du dernier message précédé de l'icône de l'auteur dans la liste latérale.
  - **Badge de nouveau message** : Un badge `Nouveau` et une bordure verte distincte s'affichent sur les conversations en attente de réponse (dernier message envoyé par le joueur).
  - **Détails d'exécution de l'IA (Métadonnées)** : Affichage du modèle/instance utilisé, du temps de réponse en secondes (`⏱️`) et des outils exécutés (`🛠️`) sous chaque réponse du bot.
  - **Horodatage complet** : Horodatage précis au format `JJ/MM/AAAA HH:MM:SS` pour chaque message dans la vue détaillée.

### Corrections de bugs

- **Suppression du flash du Dashboard pour les sessions expirées** -- Implémentation d'un écran de chargement translucide pendant la vérification d'authentification (`api.get('/me')`) au chargement du layout principal du dashboard. Cela empêche l'affichage transitoire du menu d'administration et du dashboard avant la redirection vers la page de connexion lorsque la session a expiré.
- **Modale de gestion du contexte opaque** -- Ajout d'un fond opaque (`var(--bg-secondary) !important`) sur la modale `.modal-content` de l'assistant IA, empêchant la discussion en arrière-plan d'apparaître par transparence et garantissant une lisibilité parfaite des options de compression.

---

## [1.13.0] - 2026-05-22

### Nouvelles fonctionnalites

- **Notifications de Prix Différées & Bouton de Diffusion** -- Les notifications ne sont plus envoyées immédiatement aux joueurs lors du calcul automatique ou de la mise à jour des prix. Un bouton dédié **📢 Diffuser les Prix aux Joueurs** a été ajouté sur la page d'administration centrale pour permettre aux organisateurs de contrôler précisément le moment de l'annonce officielle (par exemple, lors de la cérémonie de clôture de la LAN).
- **Endpoint de Notification Groupée** -- Implémentation de `POST /admin/awards/notify` pour créer toutes les notifications et diffuser les événements WebSocket en une seule fois, incluant une vérification de doublons pour éviter les renvois multiples involontaires.

---

## [1.12.0] - 2026-05-22

### Nouvelles fonctionnalites

- **Systeme de Prix Statistiques Automatiques** -- Transition complete vers un pipeline 100% stats-driven et automatise pour les prix de fin de LAN. Les 12 categories de distinctions (Premier de la LAN, Loup Solitaire, Marathonien, Bourreau, etc.) sont dorenavant calculees en temps reel d'apres les brackets de jeu.
- **Personnalisation & Templates de Prix** -- Interface d'administration entierement revue permettant de modifier en direct les titres et descriptions de chaque categorie, avec support des variables dynamiques d'interpolation (ex: `{points}`, `{wins}`). Option de restauration simple des textes par defaut.
- **Integration et Declenchement Automatique** -- Synchronisation automatique complete lors de la cloture (close) ou de la reouverture (reopen) de tournois, assurant que les notifications en temps reel (trophees remportes) sont instantanement transmises aux joueurs concernes en cas de changement de recipiendaire.

---

## [1.11.0] - 2026-05-22

### Nouvelles fonctionnalites

- **Systeme de Prix & Distinctions (Prix de fin de LAN) (AXE-43)** -- Ajout d'un systeme complet permettant aux administrateurs de decerner des prix classiques ou humoristiques a la fin de l'evenement.
- **Moteur de Suggestions Statistiques** -- Algorithme automatique analysant les brackets pour suggerer 12 distinctions differentes basees sur les performances reelles des joueurs (Meilleur joueur, Meilleure equipe, Loup solitaire, Marathonien, Passoire, Survivant du LB, L'Important c'est de participer, etc.).
- **Notifications & Profils** -- Creation de notifications temps reel de type "award" (icone 🎁) et affichage anime des trophees remportes sur la page de profil et dans l'historique des points des joueurs.
- **Purge de la base de donnees** -- Option de purge globale des prix et distinctions ajoutee dans la Zone de Danger de la page d'administration.

---

## [1.10.0] - 2026-05-22

### Nouvelles fonctionnalites

- **Barre de progression discrete & Chronometre (AXE-41)** -- Integration visuelle de la progression dans la couleur de fond des bulles du chat, avec affichage en haut a gauche du temps de reponse calcule a partir du Time to First Token (TTFT) pour une meilleure precision.
- **Persistance des statistiques par instance** -- Sauvegarde permanente des deques de durees moyennes par instance Ollama en base de donnees via la configuration systeme, avec affichage des badges de performance dans l'onglet des instances d'administration.
- **Outil d'auto-moderation IA (Anti-abus) (AXE-42)** -- Ajout de l'outil `block_user_from_ia` permettant a l'IA de bloquer de sa propre initiative les utilisateurs abusifs ou grossiers (tout en exemptant automatiquement les comptes administrateurs de cette sanction).
- **XML Fallback pour l'appel d'outils** -- Developpement d'un parser robuste d'extraction et d'execution d'outils base sur des balises XML de secours `<tool_call>`, rendant le support des outils tiers pleinement fonctionnel sur les modeles comme DeepSeek-R1 ou les petits modeles ne supportant pas Ollama tool-calling nativement.
- **Autofocus automatique** -- Focus automatique du champ de texte du chat des la fin de la generation ou lors du changement de salon de discussion.

### Ameliorations

- **Option auto-moderation** -- Toggle d'activation granularise ("Auto-moderation (Anti-abus)") integre dans les parametres IA de l'Administration pour rendre l'outil optionnel.
- **Robustesse du temps de reponse** -- Pause du chronometre de progression et soustraction automatique de la duree d'execution des outils pour ne pas fausser les statistiques de latence de l'IA.

---

## [1.9.2] - 2026-05-22

### Nouvelles fonctionnalites

- **Persistance des metadonnees IA (modele, instance, outils)** -- Les badges d'information (modele utilise, instance GPU, outils executes) restent desormais affiches de maniere permanente sur chaque message bot, meme apres rechargement de la page. Colonne `meta` JSON ajoutee en base de donnees et rendue via les endpoints API.
- **Saisie multiligne du prompt IA** -- Support de `Shift+Entree` dans le champ de saisie de l'assistant pour composer des messages sur plusieurs lignes sans envoyer.

### Ameliorations

- **Administration : refactoring de l'interface** -- Amelioration generale de la page d'administration (structure, lisibilite, organisation des sections).

---

## [1.9.1] - 2026-05-19

### Nouvelles fonctionnalites

- **Mises a jour en temps reel du dashboard Admin** -- Le tableau de bord administrateur se rafraichit automatiquement via WebSockets lors d'evenements systeme (tournois, joueurs, etc.).

### Corrections de bugs

- **Calcul du leaderboard en temps reel** -- Utilisation de `_compute_projected_standings` partage pour calculer les points en direct y compris pour les tournois FFA en cours.
- **Correction route async `update_ia_config`** -- Correction de l'import relatif de `ia_queue` et passage du handler en `async` pour supporter `asyncio.create_task`.

---

## [1.9.0] - 2026-05-19

### Nouvelles fonctionnalites

- **Decoupage RAG intelligent** -- Amelioration du chunking de la base de connaissances IA pour un meilleur contexte de reponse.
- **Chat admin en direct** -- Les administrateurs peuvent intervenir en temps reel dans les conversations IA des utilisateurs.
- **Editeur de base de connaissances** -- Interface d'edition/suppression des entrees de la Knowledge Base directement depuis l'administration.
- **Auto-titre asynchrone** -- Generation du titre de conversation IA de maniere non bloquante.

### Corrections de bugs

- **Correction BYE en brackets** -- Gestion correcte des BYE dans les tournois a elimination directe lorsque le nombre de participants n'est pas une puissance de 2.

---

## [1.8.1] - 2026-05-19

### Corrections de bugs

- **Classement championnat ex-aequo** -- Correction du tri des joueurs a egalite de points au demarrage d'un tournoi.
- **UI booleenne checkbox** -- Amelioration des checkboxes de mode booleen (V/D) dans l'interface de scoring.

---

## [1.8.0] - 2026-05-19

### Nouvelles fonctionnalites

- **Defilement automatique intelligent (Smart Scroll) (AXE-37)** : Defilement automatique du Chat IA pendant la generation, avec desactivation automatique si l'utilisateur scrolle vers le haut manuellement et reactivation lorsqu'il revient au bas du chat.
- **Indicateur d'Etat & Pensee du LLM (AXE-38)** : Rendu reactif en temps reel de la progression du modele (file d'attente, reflexion, appel d'outil, generation) avec affichage du cheminement de pensee (`<think>`) collapsible.
- **Outils de Diagnostic LAN/Reseau & Regles de Jeux (AXE-39)** : Nouveaux outils IA (`ping_host`, `traceroute_host`, `dns_lookup`, `check_server_health`, `scan_local_network`, `get_game_rules`) permettant a l'IA d'analyser le serveur et le reseau local, activables ou desactivables depuis les options IA de l'Administration.

### Corrections de bugs

- **Integrite du scoring de tournoi** : Correction d'erreurs `TypeError: '>' not supported between instances of 'NoneType' and 'int'` lors de la fermeture des tournois ou de l'avancement des manches de tournois FFA ayant des scores non saisis ou effaces (`None`).
- **Fiabilite des suites de tests unitaires** : Correction du script de test pour gerer les scores `None` au lieu de `0` lors de la simulation de scoring, rendant la suite de tests backend 100% passante.

---

## [1.7.0] - 2026-05-18

### Nouvelles fonctionnalites

- **Systeme de Versioning Automatise (AXE-30)** : Centralisation du suivi des versions sur un seul fichier `VERSION` racine et suppression des fichiers redondants pour eviter les desynchronisations.
- **Hook Git Pre-Push** : Automatisation d'un rappel push pour forcer la publication des releases et des tags correspondants sur GitHub.
- **Badge de Version en Direct** : Integration du badge dans la barre laterale du dashboard se mettant a jour via l'endpoint `/health`.

---

## [1.6.0] - 2026-05-16

### Nouvelles fonctionnalites

- **Configuration des Points de Tournoi (AXE-14)** -- Nouvelle interface d'administration pour definir les points par defaut :
  - Parametrage persistant (via `SystemConfig`) des gains pour Placement (1er, 2e, 3e), Participation (par match joue) et Bonus (par score).
  - Les formulaires de creation de tournois utilisent automatiquement ces valeurs par defaut.
- **Narrations IA Enrichies (G-25)** -- Le moteur de generation de messages de cloture est plus intelligent :
  - Remplacement des abbreviations techniques (R1, WB, LB) par des termes naturels comprehensibles.
  - Injection detaillee du detail des points (Placement, Bonus, Participation) dans le prompt pour des messages felicitant la regularite ou la performance.
  - Fix de la limite de contexte IA : le parametre `context_window` de l'administration s'applique dorenavant dynamiquement a la generation (num_predict) pour eviter que les longs messages ne soient tronques en JSON invalide.

### Corrections de bugs

- **Badge de Notifications Global** -- Fix du bug ou le compteur "1" de notification restait bloque dans le menu lateral apres avoir clique sur "Reessayer" ou supprime un message. Le statut se synchronise desormais instantanement sans necessiter un rechargement de page.
- **Securite JSON Ollama** -- Application du mode strict `format: "json"` sur les appels API de notifications pour empecher toute tentative de generation en Markdown par le modele.

---

## [1.5.0] - 2026-05-15

### Nouvelles fonctionnalites

- **Messagerie de Groupe & Inter-Equipes (AXE-12)** -- Deux nouveaux types de canaux de chat :
  - Chat d'equipe prive : clic sur le nom de sa propre equipe, salon reserve aux membres.
  - Chat inter-equipes : clic sur une equipe adverse, salon commun entre les deux equipes (trash-talk, coordination).
  - Channel keys deterministes (`team:NomEquipe`, `inter:EquipeA|EquipeB`) pour unicite garantie.
  - Sender names affiches dans les bulles de groupe.
  - Badge non-lu violet pulsant directement sur le nom de chaque equipe dans l'annuaire.
- **Gestionnaire de fichiers (AXE-13)** -- Section Fichiers utiles sur la page Informations :
  - Upload de fichiers par les admins (max 100 MB, noms sanitises, deduplication automatique).
  - Telechargement direct par les joueurs avec icones par type de fichier (.torrent, .zip, .pdf, .exe).
  - Suppression individuelle avec confirmation inline + bouton Nuke pour tout supprimer d'un coup.

### Ameliorations

- **Badge sidebar combine** -- Le compteur de messages non lus dans la sidebar cumule desormais les messages P2P + les messages de groupe via un store derive (`totalMsgUnread`).
- **WebSocket `group_message_new`** -- Nouveau type d'evenement temps reel pour les canaux de groupe, avec refresh automatique du chat ouvert et des badges.
- **Elements logistiques Plan de Salle (AXE-09)** -- Ajout d'elements de mobilier (Porte, Cuisine, Bar, WC, Rack technique, Ecran) dans l'editeur du plan de salle avec drag & drop et rotation.
- **Verrouillage de scores (AXE-15)** -- Delai de saisie 5s pour joueurs, verrouillage des matchs termines, indicateur visuel.
- **Proxy `/data`** -- Le frontend proxifie desormais `/data` vers le backend pour le telechargement de fichiers depuis le volume persistant.

---

## [1.4.0] - 2026-05-15

### Nouvelles fonctionnalites

- **Delai de saisie des scores (5s)** -- Les joueurs disposent d'un compte a rebours de 5 secondes avant la soumission effective du score.

### Securite & Integrite (AXE-15)

- **Verrouillage des scores finalises** -- Un joueur ne peut plus modifier un score de match termine. Seul un admin peut corriger un score valide.
- **Garde backend HTTP 403** -- L'endpoint `PUT /tournaments/{id}/score` rejette toute tentative de modification d'un match finalise par un non-admin.
- **Indicateur visuel** -- Les matchs verrouilles affichent un cadenas a la place du champ de saisie pour les joueurs concernes.

### IA & Outils

- **Tool `get_player_seat`** -- Nouveau tool IA pour localiser un joueur dans la salle (format T{table}_S{siege}) avec affichage des voisins de table.
- **Fuseau horaire corrige** -- Le tool `get_current_datetime` utilise desormais `Europe/Paris` pour l'heure locale LAN.
- **Fiabilite tool-calling** -- Refactoring du moteur `ia_queue.py` : detection d'outils sur un contexte minimal pour eviter les hallucinations du modele.

---

## [1.3.0] - 2026-05-15

- Page Joueurs avec badges messages non lus en temps reel
- Navigation chat directe depuis la liste joueurs
- Notifications synchronisees via store reactif partage
- Documentation README enrichie

## [1.2.0] - 2026-05-14

- Page d'informations generale (AXE-02) avec editeur Markdown admin
- Optimisation GPU (G-49) : animations CSS compositables
- Theme dynamique light/dark unifie
- Resolution noms d'equipes bracket triple couche (G-51)
- Auto-titre conversation IA inline SSE (G-50)

## [1.1.0] - 2026-05-13

- Systeme de notifications IA post-tournoi
- Widget statut IA temps reel
- Boutons Nuke admin pour purge bulk
- Blocage IA par joueur (ia_blocked)
- Spectateur bracket synchronise avec auto-cycling

## [1.0.0] - 2026-05-12

- Release initiale Alanbix
- Gestion tournois (Single/Double Elim, Round Robin, FFA)
- Plan de salle interactif
- Chat IA avec Ollama (multi-instance)
- Leaderboard global avec points distribues
- Vue spectateur projecteur
