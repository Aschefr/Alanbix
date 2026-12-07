# 📱 Mobile Companion App & Settings (Android & iOS)

<p>
  <img src="../../../screenshots/en/mobile_dashboard.png" alt="Home on a phone" width="260"/>
  <img src="../../../screenshots/en/mobile_tournament.png" alt="Tournament on a phone" width="260"/>
  <img src="../../../screenshots/en/mobile_messages.png" alt="Messages on a phone" width="260"/>
</p>

The **Alanbix Companion** mobile app lets participants and organisers of a LAN party follow their tournaments, talk to the community and receive their alerts on their phone, without relying only on their gaming PC.

---

## 1. "Player-First" Mobile Layout

On phones and tablets (`<= 900px`), the interface adapts automatically:
- **The PC sidebar and the Projector are hidden** to keep the useful space. Administrators still reach the administration through its button in the top bar.
- **Compact top bar**:
  - Logo and LAN event name.
  - Three 44 px buttons: the room map, the notification center and **More**, a menu that gathers the LAN info, PC preparation (when the LAN is linked to LANCommander), the light or dark theme and the settings screen. Organisers also get the administration button.
- **Fixed bottom navigation** with 5 touch tabs:
  1. `🏠 Home`: Quick tabs **"⚔️ My Matches"** (ready-to-play action cards, assigned opponent, link to the seat and score entry) and **"🌐 General Chat"**.
  2. `🏆 Tournaments`: Running or open tournaments with touch navigation in the brackets.
  3. `💬 Messages`: Player-to-player messages and team channel in a *Master / Detail* view (list of players, then full-screen chat with a back button).
  4. `🤖 Assistant`: AI technical support with a side history drawer and a call to the administrators.
  5. `👤 Profile`: Game statistics, awards and trophies won, and points history.

---

## 2. Three Connection Modes & Network Discovery

The app is set up through the server connection dialog (from Settings or at first launch):
1. **Automatic Wi-Fi search (Auto-Discovery)**:
   - Detects Alanbix servers on the local subnet (mDNS broadcast and IP/port 41481 probe).
   - One-tap connection to the detected server.
2. **Manual IP address or domain name**:
   - For connections through a specific router, VPN or reverse proxy (`http://192.168.1.50:41481` or `https://lan.domain.org`).
3. **Offline Demo Mode (for stores & tests)**:
   - Explore the whole dashboard with simulated data (matches, messages, trophies) without a running server.
   - You play as PixelHunter, a player of an invented LAN: seven tournaments in every format, general, team and inter-team chats, private messages. Messages you send stay until the page is reloaded; administration is not part of the demo.

**When Alanbix runs in Docker.** Inside a container Alanbix only sees its own internal address (172.x), which nobody in the room can reach. Three things to know:

- the probe of port `41481` works as it is: the answer names the address the application reached the server at;
- for the UDP answer (port `42424`), publish that port (`-p 42424:42424/udp`, already in `docker-compose.prod.yml`) and give the machine's address in the `ALANBIX_LAN_IP` variable (for example `ALANBIX_LAN_IP=192.168.1.50`). Without it, the UDP answer names the container's internal address;
- the mDNS announcement does not leave a container on a "bridge" network: it needs the host's network (`network_mode: host`).

---

## 3. Notifications with the App Closed

Three ways to receive notifications, depending on the device. The player's settings (alert types, *Do not disturb*) apply everywhere.

- **Android app**:
  - A foreground service (`AlanbixPushService`) keeps a permanent WebSocket connection to the server. It works on a LAN without Internet, with the screen locked and after the device restarts (`RECEIVE_BOOT_COMPLETED`).
  - On each reconnection, it fetches what was missed (`/notifications/missed`).
  - Notification channels by type (Matches, Private messages, Team, Announcements, General chat, Tournaments), in the phone's language.
  - Deep links (`alanbix://`): a tap opens the right conversation or score entry.
  - It also works behind a tunnel or a domain name (`wss://` connection).
- **iPhone app**:
  - iOS does not let an app keep a connection open in the background. With the app closed, a background check (`static/runners/notifications-runner.js`) asks the server what was missed, then shows local notifications.
  - This is **best effort**: iOS decides when it runs, often every fifteen minutes or more. With the app open, everything arrives live.
- **Browser (Web Push)**:
  - When the server uses **HTTPS** (Cloudflare tunnel, domain name), the player turns on **Receive with Alanbix closed** in the settings. Notifications arrive even with the tab closed.
  - The server makes its own key (VAPID, file `vapid_keys.json` next to the database). No outside account or relay is needed.
  - Messages travel through the browser's notification service (Google, Mozilla, Apple or Microsoft), encrypted for that browser: the service cannot read them. The server applies the player's settings before sending.
  - Works on computers, on Android (Chrome, Firefox) and on iPhone from iOS 16.4, **once Alanbix is added to the Home Screen** (Share, then “Add to Home Screen”) and opened from its icon.
  - Not over plain HTTP on the LAN: browsers require HTTPS. The settings row says so.
  - On sign-out, the browser's subscription is removed: the next person on the same computer does not get the previous player's notifications.
  - Optional variable: `ALANBIX_VAPID_SUBJECT` (a `mailto:` or `https://` address given to the notification services, the project page by default).

---

## 4. Settings Screen (`/dashboard/settings`)

The settings screen gathers the app's local settings:
- **Notification status**: system permission check, test alert button, then receiving with the app closed: background service (Android), background check (iPhone) or **Receive with Alanbix closed** (browser, server on HTTPS).
- **Filter by alert type**: selective activation (matches to play, private messages, team chat, general chat mentions, AI answers, admin announcements, tournaments).
- **Behaviour & Discretion**: vibration, sounds, and *Do not disturb* hours (with exceptions for ready matches and admin emergencies).
- **LAN Server**: connected URL, latency (ping ms), declared Wi-Fi SSIDs and a shortcut to change server.
- **Appearance & Language**: light/dark theme and immediate language choice (`fr`, `en`, `es`).
- **Account**: session status and secure sign-out (revoking the device token registered on the server).

![Settings screen](../../../screenshots/en/settings.png)
