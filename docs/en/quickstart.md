# 🚀 Quick Start Guide

This guide helps you install and configure Alanbix for the first time for your event.

---

## 💾 Prerequisites
* **Docker & Docker Compose** installed on your LAN server.
* **Ollama or OpenAI-compatible endpoint (LocalAI, etc.)** (optional but recommended for AI) running locally or on the network.

---

## 🛠️ Step 1: Deployment

Alanbix can be installed in three different ways depending on your production and development needs.

### Option A: From Docker Hub (Recommended for Production)
For a quick and stable production deployment without cloning or building the repository, the official `docker-compose.prod.yml` is **self-contained** (no extra files to download: SearXNG and Caddy configs are generated automatically on startup; compatible with Docker Compose v2+ including **Dockge**, multi-arch images for `amd64` and `arm64` / Raspberry Pi 5):

```bash
curl -LO https://raw.githubusercontent.com/Aschefr/Alanbix/master/docker-compose.prod.yml
curl -L https://raw.githubusercontent.com/Aschefr/Alanbix/master/.env.example -o .env
# (Recommended) Set ALANBIX_LAN_IP=192.168.1.50 in .env
docker compose -f docker-compose.prod.yml up -d
```

By default, this starts **Alanbix alone**. Composable Docker Compose profiles add optional services (via `--profile` on the CLI, or via `COMPOSE_PROFILES` in `.env` for **Dockge / Portainer**):

* **Game cover search (`--profile searxng`)** — *Behaviour change: SearXNG no longer starts by default with `docker-compose.prod.yml`; if you already used it, add `--profile searxng` (or `COMPOSE_PROFILES=searxng` in `.env`).*
  ```bash
  docker compose -f docker-compose.prod.yml --profile searxng up -d
  ```
  A random `secret_key` is generated automatically on startup (or set `SEARXNG_SECRET` in `.env`), JSON output is already enabled and Alanbix's default SearXNG URL is already `http://searxng:8080`: nothing to change in Alanbix settings.
* **LANCommander game server (`--profile lancommander`)**: adds LANCommander on port `1337` with both required volumes mounted (`/app/Data` **and** `/root/.aspnet/DataProtection-Keys`). In Alanbix, always enter the **host's LAN IP** (e.g. `http://192.168.1.50:1337`, never `http://lancommander:1337`, as Alanbix sends that address verbatim to players' PCs). If LANCommander runs dedicated match servers inside its container, also publish their ports under `lancommander`'s `ports:` list (e.g. `26000:26000/udp` for Xonotic; on ARM64 Raspberry Pi, only game servers with Linux ARM64 binaries can run inside the container). Over a Docker bridge network, UDP Beacon discovery does not reach the LAN; this does not block Alanbix Pilote, which configures the launcher directly. See [LANCommander game server](features/lancommander.md).
* **LANCommander + Caddy frontal (`--profile frontal`, Full sharing level)**: uncomment `LANCOMMANDER_PORT=1339` in `.env` (Caddy takes port `1337` for players and LANCommander moves to `1339`), then start:
  ```bash
  docker compose -f docker-compose.prod.yml --profile frontal up -d
  ```
  If `docker compose up` reports that port `1337` is already allocated, check that `LANCOMMANDER_PORT=1339` is uncommented in `.env`. Profiles can be combined, e.g. `--profile searxng --profile frontal`. Details in [LANCommander game server](features/lancommander.md).

#### 🖥️ With Dockge, Portainer or Unraid Compose Manager (no SSH needed)
Because `docker-compose.prod.yml` needs no external files, deploying in **Dockge** (PC, mini-PC, Raspberry Pi 5…) is done entirely in the web UI:
1. Create a stack and paste `docker-compose.prod.yml` into the YAML editor.
2. In the `.env` pane, set your LAN IP and desired profiles with `COMPOSE_PROFILES`, for example:
   ```dotenv
   ALANBIX_LAN_IP=192.168.1.50
   COMPOSE_PROFILES=searxng,lancommander
   # To also enable the Caddy frontal (Full level):
   # COMPOSE_PROFILES=searxng,frontal
   # LANCOMMANDER_PORT=1339
   ```
3. Click **Deploy**: Docker creates the data folders automatically, generates a random SearXNG key and injects the `Caddyfile` with no external files.

Or directly with `docker run` (Alanbix standalone):
```bash
docker run -d \
  -p 41481:41481 \
  -p 42424:42424/udp \
  -e ALANBIX_LAN_IP=192.168.1.50 \
  -v alanbix_data:/app/data \
  --name alanbix \
  aschefr/alanbix:latest
```

* The application runs on the single port `41481` (which serves both the frontend and the backend).
* **Mobile app**: UDP port `42424` and `ALANBIX_LAN_IP` (this machine's address on the LAN, put yours) let it find the server by itself. In a container, Alanbix only sees its internal address: without this variable it announces an address nobody can reach. With `docker-compose.prod.yml`, put `ALANBIX_LAN_IP` in the `.env` file next to it (see `.env.example`).
* SQLite database files and uploads are stored in `./data` (or the persistent volume `alanbix_data` with `docker run`).
* **Login secret key**: on first start, Alanbix generates a unique random key and stores it in the volume (`/app/data/.secret_key`). Keep this volume: if it is lost, everyone simply has to log in again. To provide your own key, set the `SECRET_KEY` environment variable.
* **Access from other sites (CORS)**: by default, only the machine itself, the mobile app, the local network and Tailscale are allowed. For another address (domain name, reverse proxy…), set `CORS_ORIGINS` (comma-separated list, or `*` to allow everything).
* **Behind a reverse proxy or a tunnel** (Nginx Proxy Manager, Caddy, Cloudflare Tunnel…): set `FORWARDED_ALLOW_IPS` to the proxy's address as Alanbix sees it, or its network (`192.168.1.10`, `172.16.0.0/12` for a proxy in another Docker container; several values separated by commas). Without it, every visitor looks like the proxy's address, and the lock after several wrong passwords (20 failed tries in 15 minutes) hits all of them at once. The **Administration → Diagnostic** tab flags an untrusted proxy and gives the line to add. Do not use `*` if Alanbix can also be reached without the proxy: anyone could then pass for another address.
* **Account used in the container**: since version 1.37, the app no longer runs as root but as an ordinary account, `1000:1000` by default. On start, the data folder is handed to it automatically, including the one of an older install. For another account, set `PUID` and `PGID` (on Unraid: `PUID=99` and `PGID=100`).

#### 🔍 (Optional) Deploying SearXNG separately with `docker run`
If you do not use `docker-compose.prod.yml --profile searxng` (for instance with `docker run`) and want automated game cover search:
1. Create a `settings.yml` file with JSON format enabled (required by the backend) and a random `secret_key`:
   ```yaml
   use_default_settings: true
   server:
     secret_key: "change_this_to_a_secure_random_string"
   search:
     formats:
       - html
       - json
   ```
2. Start the SearXNG container:
   ```bash
   docker run -d \
     -p 8888:8080 \
     -v /path/to/settings.yml:/etc/searxng/settings.yml \
     --name alanbix_searxng \
     searxng/searxng:latest
   ```
3. In **Administration › Settings › General › Services**, enter your SearXNG URL (e.g. `http://<YOUR_SERVER_IP>:8888`), then click **Test the connection**.

---

### Option B: Clone the Repository (For Development and Code Changes)
If you wish to modify the code or run the project locally with Hot Module Replacement (HMR):

1. Clone the git repository:
   ```bash
   git clone https://github.com/Aschefr/Alanbix.git
   cd Alanbix
   ```
2. **(Optional - For LAN network access)**: to reach it from other devices on your local network, tell browsers where to find the API:
   * Copy the sample configuration file:
     ```bash
     cp .env.example .env
     ```
   * Add your host machine's address to `.env`: `VITE_API_URL=http://192.168.1.50:8000`.
3. Launch the development containers:
   ```bash
   docker compose up -d --build
   ```
4. The application is then accessible at:
   * **Web Interface (Frontend)**: `http://localhost:41481` (or `http://<YOUR_LAN_IP>:41481` from the LAN)
   * **API Documentation (Backend)**: `http://localhost:8000/docs`

---

### Option C: On Unraid (Community Applications / XML Template)
Alanbix is available in Unraid's **Community Applications** store:

1. Open the **Apps** tab in your Unraid interface and search for **Alanbix**.
2. Click **Install**, check port `41481` and the `appdata` folder. Switch to **Advanced View** to fill in `ALANBIX_LAN_IP` (UDP port `42424`, `PUID=99` and `PGID=100` are already in the template); if Alanbix sits behind a reverse proxy, add a `FORWARDED_ALLOW_IPS` variable. Click **Apply**.

*(Without the store)*: copy the [`alanbix.xml`](https://github.com/Aschefr/unraid-templates/blob/master/alanbix.xml) template from the `Aschefr/unraid-templates` repository to `/boot/config/plugins/dockerMan/templates-user/` on your Unraid USB flash drive, then choose **Add Container > User Templates > Alanbix**.

#### 🔍 (Optional) Setting up SearXNG on Unraid
If you run Alanbix on Unraid and want game cover search:
1. Go to the **Apps** tab (Community Applications) on Unraid, search for **SearXNG** and install it.
2. Edit `/mnt/user/appdata/searxng/settings.yml` using Unraid's built-in **File Manager** (or terminal) *(SearXNG creates this file owned by UID `977`, so editing it over SMB usually fails with permission denied)*.
3. Add the `search.formats` block with `json` enabled:
   ```yaml
   search:
     formats:
       - html
       - json
   ```
4. Restart the SearXNG container in Unraid.
5. In **Administration › Settings › General › Services**, set the SearXNG URL to `http://<YOUR_UNRAID_IP>:<SEARXNG_PORT>`.

#### 🎮 (Optional) Adding LANCommander (and the Caddy frontal) on Unraid
With Unraid's **Apps** store, each service runs in its own container on the default `bridge` network (if you prefer a single turnkey stack, you can also use Unraid's **Docker Compose Manager** plugin with `docker-compose.prod.yml` and `COMPOSE_PROFILES` — see Option A):

1. **LANCommander container** (**Docker › Add Container** or **Apps**, image `lancommander/lancommander:v2.2.1`):
   * Map **both paths**:
     * `/app/Data` → `/mnt/user/appdata/lancommander/data` *(or a share with enough room for your games; subfolders such as `Launcher` are created as `root`, so use Unraid's File Manager to drop launcher archives in)*
     * `/root/.aspnet/DataProtection-Keys` → `/mnt/user/appdata/lancommander/keys` *(without this path, every **Apply** in Unraid recreates the container and breaks install-tracking webhooks)*
   * Publish TCP port `1337:1337` (or `1339:1337` when placing Caddy in front) plus any dedicated match server ports (`26000:26000/udp`, etc.).
2. **Linking in Alanbix**: enter `http://<YOUR_UNRAID_IP>:1337` (or `:1339` with the frontal). For the webhook in LANCommander, use `http://<YOUR_UNRAID_IP>:41481/lancommander/webhook` (on Unraid's default `bridge` network container names do not resolve, while the Unraid LAN IP works between containers).
3. **Caddy frontal (Full sharing level only)**: create the folder `/mnt/user/appdata/alanbix-frontal/` and place a `Caddyfile` inside containing the lines **generated by Alanbix** (**Administration → Settings → Services → Setting up the frontal**, which use your Unraid LAN IP). Then add a `caddy:2-alpine` container (TCP port `1337:1337`, mapping the **folder** `/etc/caddy` → `/mnt/user/appdata/alanbix-frontal` read-only — mounting the folder instead of the file avoids Docker creating an empty `Caddyfile/` directory). Then click **Check the link** in Alanbix.

---

---

## 👑 Step 2: Create the Administrator Account

Alanbix automatically assigns global administration rights to the **first user created** in the application.

1. Go to `http://localhost:41481`.
2. Click on **Register** (S'inscrire).
3. Fill out the form (username and password).
4. You land on the **guided server setup**: LAN name and language, Wi-Fi and the players' address (with a warning if Alanbix sits behind a reverse proxy it does not trust yet), info page (pre-filled template), games and a first tournament (with the points scale and its simulation), LANCommander game server (optional, with the level of game sharing between PCs), AI assistant (local or an online service with an API key), knowledge base (built-in search model to install, first entries), room map, then inviting players (address, QR code and printable poster). Every step can be skipped; the setup can be resumed from the administration (**Settings › General › Guided setup**).
5. The **Administration** tab then appears in your left sidebar.

**Signing in later**: enter your username, **Next**, then your password (the eye icon shows it). A session lasts 3 days and renews with use; when it ends, the app returns to the sign-in screen.

![Alanbix Dashboard](../../screenshots/en/dashboard.png)

---

## ⚙️ Step 3: Global Configuration

Go to **Administration › Settings**. Changes are saved automatically:

* **LAN Name**: Personalize the application header (e.g., *Retro LAN 2026*).
* **Team Scoring Mode**:
  * *Raw*: Sum of all members' points.
  * *Weighted*: Sum divided by team size (prevents penalizing smaller teams).
* **Assistant prompts** (**Settings › AI assistant › Prompts**): Customize the AI personality (e.g. *"You are the official commentator of a fun LAN party"*).

---

## 🎮 Step 4: Games, Room Plan & AI

For features to be usable, the administrator must prepare the environment:

1. **Adding Games**: In **Administration › Tournaments & Games**, **Library** section, click **Add a Game**. Use the built-in SearXNG search to download game covers directly to your server, for offline-first use.
2. **Room Plan**: Open the **Room Map** page, then **Edit**: add tables (with their seats) and elements (door, bar, toilets, Wi-Fi access point…), move them, then **Save**. Players can then click these seats to reserve their physical spot in the room.
3. **AI Activation**: In **Administration › Settings › AI assistant › Servers**, add the URL of your Ollama or OpenAI-compatible instance (e.g. `http://192.168.1.100:11434` for Ollama, or `http://192.168.1.100:8080/v1` for OpenAI/LocalAI), assign a model and check its status.

---

## 🏆 Step 5: Launching the First Tournament

1. Go to **Administration › Tournaments & Games**, **Create a tournament** button.
2. Follow the 3-step wizard:
   * **General**: Name the tournament, link the pre-configured game.
   * **Format**: Choose individual or team play (and set the team size).
   * **Format and points**: Choose the format (e.g. *Double Elimination*) and set the points awarded.
3. The created tournament then appears with status **OPEN**. Your players can sign up from the **Tournaments** page!

---

Next step: Consult the **[Tournament Engine](features/tournaments.md)** guide to learn how to manage and close brackets.
