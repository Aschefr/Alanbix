# 🛡️ System Administration & Controls

The administration panel of Alanbix (accessible only to users with `is_admin = true` in the database) groups moderation tools, game management, and application maintenance commands.

---

## 🧭 Guided server setup

The first account created on a new server (the admin) lands on **Server setup** (`/dashboard/setup`) instead of the player welcome. Ten steps, each of which can be skipped:

1. **The event**: LAN name and default language.
2. **The network**: LAN Wi-Fi names (recognised by the mobile app) and the address to give the players (warning when it is a `localhost` address).
3. **The info page**: a pre-filled template (schedule, Wi-Fi, food, general rules) to complete in the Markdown editor.
4. **Games and tournaments**: SearXNG check, which is optional (with help to install it; without it, covers are added by image address or by file, and the add window opens on the address), adding games with their cover, the four formats explained with an example of rules, the points scale explained, and a first tournament created on the spot. Clicking **Continue** with a tournament started but not created yet first says so; a second click goes on without it.
5. **LANCommander game server** (optional): the same block as in **Settings › Services** (address, switch, link check, webhook, linked games, match servers). Without a LANCommander server, skip the step. See [LANCommander](lancommander.md).
6. **The Alanbix assistant** (optional): no assistant, a local model (Ollama) or an online service with an API key; connection test, model choice and context size. Choosing “No assistant” also skips the next step (the knowledge base): both show as skipped.
7. **The knowledge base** (optional): what entries are for and how to write good ones, installing the built-in search model (135 MB), and a few questions the info page does not cover (contact, gear to borrow, parking, sleeping): each answer becomes an entry.
8. **The room map** (optional): table generator (number of tables, seats per table, tables per row) with a preview.
9. **Invite the players**: address, QR code and a printable poster.
10. **Summary**: "Finish" or "I'm playing too" (continues with the player welcome).

Progress is saved on the server (`admin_setup`). The administration shows a banner until the setup is finished or hidden, and **Settings › General › Guided setup** runs it again. After a full reset, it comes back.

![Guided setup](../../../screenshots/en/setup.png)

---

## 🎚️ Live control (default tab)

Live control has two columns. On the left, **To do**: what waits for the organiser, most urgent first. When there is nothing, a single line says so.
* **Help calls**: escalations raised by the AI assistant. "View" opens the original conversation (or the player's latest one); otherwise "Message player" opens their private messages. "Resolved" and "Ignore" close the request.
* **Reminders**: players stuck installing and ready matches waiting for a server, one line each; "View" scrolls down to the matching block on the right.
* **Scores to enter**, grouped by running tournament: the round, the number of matches played and a progress bar, then the round's scores, entered in place; "View" opens the tournament. As soon as two or more scores are typed, "Validate the N entered scores" sends them at once, handy at the end of a round.

On the right, what is followed:
* **Players getting ready** (only when Alanbix is linked to a LANCommander server): who has installed the games of their tournaments, and who is stuck. See [LANCommander game server and Alanbix Pilote](lancommander.md).
* **Match servers** (only when LANCommander has servers for a linked game): which game server runs which match, and the ready matches waiting for one. See the same page, "Game servers for the matches".
* **Players**: the players muted in public chat, and a search; clicking a player opens their card (see below).

![Live control](../../../screenshots/en/admin_regie.png)

The tabs are ordered by use. After the Control room come those used during the LAN: **Tournaments & Games**, **Players**, **AI Chats** and **Prizes & Awards**. On the right, behind a thin line, those used to prepare or repair: **Settings** and **Diagnostics**. The tab strip stays at the top of the screen while the page scrolls. Amber is the administration's colour: the open tab and page, buttons, links and toggles are amber there, windows included (the rest of the app stays blue). Warnings there are orange.

---

## 👥 Player Account Management

Accessible via the **Administration › Players** tab.

### Individual Actions
* **Manual Creation**: **Add a player** opens a window: username, initial password and team.
* **Player card**: clicking a player's row (or **Manage**) opens their card, the same one as from Live control. It has three parts:
  * **Profile**, saved with the **Save** button: username, team, seat, points, administrator rights, access to the AI assistant (cutting it hides the AI chat from their interface), and removing the avatar;
  * **Immediate actions**, applied without saving: mute public chat (15 min, 30 min, 1 h, 24 h); while it runs, the chosen length stays lit, the card shows its end and the time left ("Muted until 19:20, 15 min left"), another length restarts it from now and **Restore public chat** lifts it; in the players list, a badge shows the time left next to the username. Then: reset the password (in case it was forgotten; the player's open sessions and linked devices are signed out), message the player;
  * **Delete the player**, with a confirmation. An administrator account cannot be deleted: remove its rights first.

  Your own account is not changed here, but from your profile.

![Player Management](../../../screenshots/en/admin_players.png)

### Generating a Test Pool (G-46)
To validate the correct behavior of tournament brackets or messaging without having to create 20 accounts manually:
* **The Button**: Click the **"Generate 20 test players"** button (`POST /admin/users/generate-test-pool`).
* **Result**: Instantly creates 20 dummy player accounts (password `test`, zero points) with gamer-style usernames (e.g. `FragMaster2000`, `CyberWolf`), evenly spread across 4 predefined teams (*Alpha Wolves*, *Neon Vipers*, *Shadow Foxes*, *Iron Bears*). This operation is idempotent: it does not overwrite existing usernames. Keep it for testing, since everyone knows this password.

---

## 🎮 Game Library (SearXNG Proxy)

To associate an image and rules with tournaments, administrators manage a local game catalog.
* **Creating a Game**: Go to **Administration › Tournaments & Games**, **Library** section, then **Add a Game**. (In the same tab, the tournament list takes the full width; **Create a tournament** opens the creation wizard in a window. Closing it keeps what was filled in.)
* **Automatic Cover Search**: To avoid having to download and host the game cover image yourself, enter the game's name and click the search magnifying glass button. The server queries a SearXNG engine (local proxy) in the background to retrieve the official cover and saves it locally in `/app/data/game_images/` (persistent volume) to ensure offline-first capability for the LAN.
* **Manual Upload**: The administration panel also allows uploading a cover image directly from the administrator's computer.

![Game Library Management](../../../screenshots/en/admin_games.png)

---

## 🎛️ Settings

The **Settings** tab is made of pages: one per entry of the list, on the left on a computer. They come in four blocks set apart by a thin line: what is adjusted during the LAN (**Event**, with the LAN's name and language, **Tournaments**, **Chat & moderation**), the **AI assistant** and its pages (Servers and model, Behaviour, Prompts, Knowledge: the model is chosen on each server and its settings follow on the same page), what is set once before (**Services**, **Translations**, on a computer) and the **Danger zone**. Under each page, "Next page" leads to the next one; the page's address (`?section=…`) can be shared. On a phone the list comes first, with each page's current value, then the page opens with "‹ Settings" to go back. Changes are saved automatically, and each option is explained in place.

* **LAN Renaming**: The change is saved via `PUT /admin/config/event_name` and updates in real time on every participant's dashboard through the WebSocket.

* **LANCommander game server** (Services section, optional): links Alanbix to a LANCommander server so that each player sees the games to install and sets their PC up with Alanbix Pilote. See [LANCommander game server and Alanbix Pilote](lancommander.md).

![Administration Settings](../../../screenshots/en/admin_settings.png)

---

## ☢️ Self-Destruction Controls (NUKE Buttons) (G-08)

To facilitate database cleaning between two events or after intensive testing, the **Danger Zone** (**Settings › General**) offers mass purge buttons (known as **NUKE Buttons**):

* **Purge the public chat**: permanently deletes every public chat message and its images, and removes the pinned message.
* **Tournaments**: deletes all tournaments, brackets, scores and tournament teams, and resets every player's points to zero.
* **Players**: deletes every non-admin account with its messages, AI conversations, notifications, devices and uploaded images; their username is removed from the standings of closed tournaments.
* **Games**: deletes every game (and therefore every tournament), their uploaded covers and thumbnails, and the knowledge base entries written for a game.
* **Images**: deletes every uploaded image (AI assistant, private and team messages, public chat) and removes their references from the messages.
* **Notifications**: deletes every player's notifications.
* **Awards**: deletes awarded prizes and customised texts, then recomputes the default awards.
* **Room map**: deletes every table, seat and element of the map, and frees every player's seat.
* **Full reset**: empties the whole server like a new installation (all data, all uploaded files, settings and customised translations). Admin accounts can be kept (username, password, avatar). Typing `RESET` confirms it; other connected people are reloaded automatically.

![Danger Zone](../../../screenshots/en/admin_danger_zone.png)

### Security Ergonomics (No window.confirm)
No purge uses the browser's dialog box (`window.confirm`): the confirmation appears in the interface and a second click is required. The full reset also asks you to type `RESET`.

---

## 📚 AI Knowledge Base (RAG)

To feed the memory of the local AI assistant (RAG):
* **Where**: **Administration › Settings › AI assistant › Knowledge**. Each entry is stored in the `knowledge_base` table.
* **Adding an entry**: the text is indexed at once for keyword search, and for meaning search if an embedding model responds. See [the AI assistant](ai-assistant.md).
* **Managing entries**: edit and delete entry by entry, search status banner and **Re-index the entries** button.
* **Suggestions**: when the assistant cannot find an answer, it can suggest an entry, which an administrator approves or rejects in the **AI Chats** tab. Help calls are answered in the **Control room**; the AI Chats tab points there.

![Knowledge base](../../../screenshots/en/admin_knowledge.png)

---

## 📡 Diagnostics tab

Server state (processor, memory, disk) and network tests run by hand: ping, traceroute and DNS, with the result in plain words. The tests start from the Alanbix server, not from the admin's or a player's computer.

![Diagnostics](../../../screenshots/en/admin_diagnostics.png)

## 🩺 Server Memory Diagnostics
To watch a long-running server (a Raspberry Pi for example), the API exposes `GET /admin/diagnostics/memory`, restricted to administrators (same session as the app, same port).

- **Default response**: process memory (`rss_mb`), WebSocket connections, online players, AI queue, caches and async tasks. A counter that keeps climbing and never comes back down points to a leak.
- **`?top=30`**: lists the most numerous Python object types; compare two calls a while apart to see what accumulates.
- **`?trace=start`** then **`?trace=diff`**: records allocations, then shows the code lines that hold the most memory. **`?trace=stop`** stops recording (it slows the server down: use it for an analysis only).

> WebSocket connections no longer use per-message compression: each connection kept a ~37 KB context that was never freed when the network dropped abruptly (phone going to sleep). See changelog 1.35.2.
