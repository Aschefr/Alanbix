import asyncio
from typing import Optional
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from .database import engine, init_db
from . import models
from .routers import users, tournaments, room, ia, dashboard, notifications, players, devices

from .websockets import manager
from . import proxy_watch

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    await startup()
    yield
    await shutdown()

app = FastAPI(title="Alanbix API", lifespan=lifespan)


# CORS & Redirects Fix
import os
# Default: localhost, Capacitor mobile app, private LAN and Tailscale origins.
# Set CORS_ORIGINS (comma-separated, or "*") to override.
_cors_raw = os.getenv("CORS_ORIGINS", "").strip()
_DEFAULT_CORS_ORIGINS = ["capacitor://localhost", "http://localhost", "https://localhost"]
_DEFAULT_CORS_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|100\.\d{1,3}\.\d{1,3}\.\d{1,3}|.*\.ts\.net|.*\.local|.*\.lan)(:\d+)?$"
if not _cors_raw:
    _cors_origins = _DEFAULT_CORS_ORIGINS
    _cors_origin_regex = _DEFAULT_CORS_ORIGIN_REGEX
else:
    _cors_origins = ["*"] if _cors_raw == "*" else [o.strip() for o in _cors_raw.split(",") if o.strip()]
    _cors_origin_regex = None

app.router.redirect_slashes = False
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)





async def startup():
    init_db()

    # data/i18n/ holds admin customisations only (merged over static/i18n/ at read time).
    # Older versions seeded a full copy there, which froze every text: strip those copies.
    data_dir = os.path.dirname(os.getenv("DATABASE_PATH", "/app/data/alanbix.db"))
    import shutil
    data_i18n_dir = os.path.join(data_dir, "i18n")
    from .routers.i18n import cleanup_user_overrides, STATIC_I18N_DIR as static_i18n_dir
    os.makedirs(data_i18n_dir, exist_ok=True)
    cleanup_user_overrides()

    # ── Update i18n keys for Ollama/OpenAI instances ─────────────────────
    import json
    for lang in ["fr", "en", "es"]:
        dest_file = os.path.join(data_i18n_dir, f"{lang}.json")
        if os.path.exists(dest_file):
            try:
                with open(dest_file, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
                
                modified = False
                old_instances_defaults = {
                    "fr": "Instances Ollama",
                    "en": "Ollama Instances",
                    "es": "Instancias Ollama"
                }
                old_sub_defaults = {
                    "fr": "Serveurs distribués pour les requêtes IA — triés par priorité",
                    "en": "Distributed servers for AI requests — sorted by priority",
                    "es": "Servidores distribuidos para consultas de IA — ordenados por prioridad"
                }
                
                if data.get("admin_settings_ai_instances") == old_instances_defaults.get(lang):
                    data.pop("admin_settings_ai_instances")
                    modified = True
                if data.get("admin_settings_ai_instances_sub") == old_sub_defaults.get(lang):
                    data.pop("admin_settings_ai_instances_sub")
                    modified = True
                
                if modified:
                    with open(dest_file, "w", encoding="utf-8-sig") as f:
                        json.dump(data, f, indent=4, ensure_ascii=False)
                    print(f"[Startup] Cleaned up default i18n keys in user data: {lang}.json")
            except Exception as e:
                print(f"[Startup] Failed to clean up user i18n file {lang}.json: {e}")

    # ── Prompt migration v1.18.0 ──────────────────────────────────────────
    # If data/i18n/ has the exact old default prompts (never customised by
    # the admin), replace them with the new structured Asterix-style prompts.
    # Customised values are left untouched.
    _OLD_SYSTEM_PROMPTS = {
        "fr": (
            "Tu es Alanbix, l'IA qui assiste les joueurs lors du tournois de jeux"
            " vidéo (communément appelé 'LAN') en cours. Tu peux parler de tout et"
            " de rien avec les joueurs, les aider à monter des stratégies, de faire"
            " preuve d'humour et de participer à la bonne ambiance. Tu peux taquiner"
            " les joueurs.\nRéponds directement, sans fioritures ni de mise en"
            " contexte. Si tu ne sais pas, dis que tu ne sais pas, n'invente pas."
            " Réponds à tout type de question même hors du scope initiale. En cas"
            " d'abus envers toi, tu peut bloquer un joueur pour l'empêcher de"
            " continuer à être abusif et te protéger."
        ),
        "en": (
            "You are Alanbix, the AI assisting players during the ongoing video game"
            " tournament (commonly called 'LAN'). You can chat about anything with"
            " players, help them build strategies, use humor, and contribute to the"
            " good atmosphere. You can tease players.\nAnswer directly, without fluff"
            " or context-setting. If you don't know, say you don't know, don't"
            " invent. Answer all types of questions even outside the initial scope."
            " In case of abuse towards you, you can block a player to prevent them"
            " from continuing to be abusive and to protect yourself."
        ),
        "es": (
            "Eres Alanbix, la IA que asiste a los jugadores durante el torneo de"
            " videojuegos (comúnmente llamado 'LAN') en curso. Puedes hablar de todo"
            " y de nada con los jugadores, ayudarles a montar estrategias, mostrar"
            " humor y participar en el buen ambiente. Puedes gastar bromas a los"
            " jugadores.\nResponde directamente, sin adornos ni contextualización. Si"
            " no sabes algo, di que no lo sabes, no inventes. Responde a cualquier"
            " tipo de pregunta incluso fuera del alcance inicial. En caso de abuso"
            " hacia ti, puedes bloquear a un jugador para evitar que siga siendo"
            " abusivo y protegerte."
        ),
    }
    _OLD_CLOSING_PROMPTS = {
        "fr": (
            "Tu est un commentateur enthousiaste de tournois de jeux vidéo (LAN)."
            " Tu peut faire du sarcasme et gentiment taquiner les joueurs."
            " Fait de l'humour autant que possible."
        ),
        "en": (
            "You are an enthusiastic video game tournament (LAN) commentator."
            " You can use sarcasm and gently tease players."
            " Use humor as much as possible."
        ),
        "es": (
            "Eres un comentarista entusiasta de torneos de videojuegos (LAN)."
            " Puedes hacer sarcasmo y molestar a los jugadores amablemente."
            " Haz humor tanto como sea posible."
        ),
    }

    import json as _json
    for _lang in ["fr", "en", "es"]:
        _data_path = os.path.join(data_i18n_dir, f"{_lang}.json")
        _static_path = os.path.join(static_i18n_dir, f"{_lang}.json")
        if not os.path.exists(_data_path) or not os.path.exists(_static_path):
            continue
        try:
            with open(_data_path, "r", encoding="utf-8-sig") as _f:
                _data = _json.load(_f)
            with open(_static_path, "r", encoding="utf-8-sig") as _sf:
                _static = _json.load(_sf)

            _changed = False
            _sp = _data.get("system_prompt", "")
            _cp = _data.get("tournament_closing_prompt", "")

            if _sp.strip() == _OLD_SYSTEM_PROMPTS.get(_lang, "").strip():
                _data["system_prompt"] = _static.get("system_prompt", _sp)
                _changed = True
                print(f"[Startup] Migrated system_prompt to v1.18.0 default for lang={_lang}")

            if _cp.strip() == _OLD_CLOSING_PROMPTS.get(_lang, "").strip():
                _data["tournament_closing_prompt"] = _static.get("tournament_closing_prompt", _cp)
                _changed = True
                print(f"[Startup] Migrated tournament_closing_prompt to v1.18.0 default for lang={_lang}")

            if _changed:
                _out_enc = "utf-8-sig" if _lang == "fr" else "utf-8"
                with open(_data_path, "w", encoding=_out_enc) as _f:
                    _json.dump(_data, _f, ensure_ascii=False, indent=2)
                    _f.write("\n")
        except Exception as _e:
            print(f"[Startup] Prompt migration failed for lang={_lang}: {_e}")
    # ── End prompt migration ───────────────────────────────────────────────

    from .database import SessionLocal
    from . import models
    db = SessionLocal()

    # Seed test data only if explicitly requested (dev/testing)
    if os.getenv("SEED_TEST_DATA", "").lower() in ("1", "true", "yes"):
        if db.query(models.Game).count() == 0:
            games = [
                models.Game(
                    name="Counter-Strike 2", 
                    rules="5v5 Competitive",
                    image_url="/games/cs2.png"
                ),
                models.Game(
                    name="Trackmania", 
                    rules="Time Attack",
                    image_url="/games/tm.png"
                ),
                models.Game(
                    name="League of Legends", 
                    rules="5v5 Summoner's Rift",
                    image_url="/games/lol.png"
                )
            ]
            db.add_all(games)
            db.commit()

        if db.query(models.User).count() <= 1:
            from .auth import get_password_hash
            sample_users = [
                models.User(username="xX_DarkSlayer_Xx", hashed_password=get_password_hash("test")),
                models.User(username="FragMaster2000", hashed_password=get_password_hash("test")),
                models.User(username="NoobKiller", hashed_password=get_password_hash("test")),
                models.User(username="ShadowNinja", hashed_password=get_password_hash("test")),
                models.User(username="PixelHunter", hashed_password=get_password_hash("test")),
                models.User(username="RocketQueen", hashed_password=get_password_hash("test")),
                models.User(username="CyberWolf", hashed_password=get_password_hash("test")),
                models.User(username="GlitchMaster", hashed_password=get_password_hash("test")),
            ]
            db.add_all(sample_users)
            db.commit()

    # Start IA Queue workers (1 per enabled Ollama instance, min 1)
    from .ia_queue import queue_manager
    try:
        from .routers.ia import get_instances
        instances = [i for i in get_instances(db) if i.get("enabled", True)]
        num_workers = max(1, len(instances))
    except Exception:
        num_workers = 1
    await queue_manager.start(num_workers=num_workers)

    # Periodic review of the general chat by the AI (does nothing while the admin setting is off)
    global _chat_review_task
    from .ia_chat_review import review_loop
    _chat_review_task = asyncio.create_task(review_loop())

    # LANCommander game servers for the matches (does nothing while the link is off)
    global _match_servers_task
    from .routers.lancommander_servers import watch_loop
    _match_servers_task = asyncio.create_task(watch_loop())

    # Migrate game images from old ephemeral static/uploads/games/ to persistent data/game_images/
    game_images_dir = os.path.join(data_dir, "game_images")
    os.makedirs(game_images_dir, exist_ok=True)
    old_uploads_dir = os.path.join("static", "uploads", "games")
    migrated_files = 0

    # 1) Move physical files if old dir exists
    if os.path.isdir(old_uploads_dir):
        for fname in os.listdir(old_uploads_dir):
            src = os.path.join(old_uploads_dir, fname)
            dst = os.path.join(game_images_dir, fname)
            if os.path.isfile(src) and not os.path.exists(dst):
                try:
                    shutil.move(src, dst)
                    migrated_files += 1
                except Exception as e:
                    print(f"[Startup] Failed to migrate game image {fname}: {e}")

    # 2) Update DB records pointing to old path
    migrated_records = 0
    for game in db.query(models.Game).all():
        if game.image_url and game.image_url.startswith("/static/uploads/games/"):
            old_filename = game.image_url.replace("/static/uploads/games/", "")
            game.image_url = f"/data/game_images/{old_filename}"
            migrated_records += 1
    if migrated_records > 0:
        db.commit()

    if migrated_files > 0 or migrated_records > 0:
        print(f"[Startup] Game images migration: {migrated_files} files moved, {migrated_records} DB records updated.")

    # Groups + knockout tournaments whose server-side keys were lost by an older edit dialog
    try:
        from .routers.tournaments import _heal_two_phase_config
        from sqlalchemy.orm.attributes import flag_modified
        for tournament in db.query(models.Tournament).all():
            fixed = dict(tournament.config or {})
            if _heal_two_phase_config(fixed, tournament.bracket):
                tournament.config = fixed
                flag_modified(tournament, "config")
                print(f"[Startup] Repaired the groups + knockout settings of tournament #{tournament.id}")
        db.commit()
    except Exception as e:
        print(f"[Startup] Tournament settings check failed: {e}")

    # Running eliminations damaged by an older version: wins given against nobody after a result was cleared,
    # players with a bye who never moved on when the lower score wins
    try:
        import copy
        from .routers.tournaments import _heal_false_byes, _heal_lost_byes
        for tournament in db.query(models.Tournament).filter(models.Tournament.status == "RUNNING").all():
            bracket = copy.deepcopy(tournament.bracket)
            config = tournament.config or {}
            if any([_heal_false_byes(bracket, config), _heal_lost_byes(bracket, config)]):
                tournament.bracket = bracket
                print(f"[Startup] Repaired the bracket of tournament #{tournament.id}")
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[Startup] Tournament bracket check failed: {e}")

    db.close()

    from .discovery import discovery_manager
    await discovery_manager.start()

_chat_review_task = None
_match_servers_task = None


async def shutdown():
    if _chat_review_task:
        _chat_review_task.cancel()
    if _match_servers_task:
        _match_servers_task.cancel()
    from .ia_queue import queue_manager
    await queue_manager.stop()
    from .discovery import discovery_manager
    await discovery_manager.stop()

@app.get("/health")
def health_check():
    import os
    version = "1.11.0"
    for path in ["VERSION", "../VERSION", "/app/VERSION", "/VERSION"]:
        if os.path.exists(path) and os.path.getsize(path) > 0:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    version = f.read().strip()
                    break
            except Exception:
                pass
    return {"status": "ok", "version": version}

@app.get("/api/system/discovery")
@app.get("/system/discovery")
def system_discovery(request: Request):
    from .discovery import get_discovery_payload
    from .database import SessionLocal
    from . import models
    event_name = "Alanbix LAN"
    lan_wifi_ssids = []
    try:
        db = SessionLocal()
        cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "event_name").first()
        if cfg and cfg.value:
            event_name = cfg.value
        ssids_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_wifi_ssids").first()
        if ssids_cfg and ssids_cfg.value:
            val = ssids_cfg.value
            lan_wifi_ssids = val if isinstance(val, list) else [s.strip() for s in str(val).split(",") if s.strip()]
        db.close()
    except Exception:
        pass
    return get_discovery_payload(event_name=event_name, lan_wifi_ssids=lan_wifi_ssids, reached_host=request.url.hostname)

@app.get("/changelog")
def get_changelog():
    import os
    import re
    
    changelog_path = None
    for path in ["CHANGELOG.md", "../CHANGELOG.md", "/app/CHANGELOG.md", "/CHANGELOG.md"]:
        if os.path.exists(path) and os.path.getsize(path) > 0:
            changelog_path = path
            break
            
    if not changelog_path:
        return []
        
    try:
        with open(changelog_path, "r", encoding="utf-8") as f:
            content = f.read()
            
        pattern = r"##\s*\[([^\]]+)\]\s*-\s*([^\n]+)"
        matches = list(re.finditer(pattern, content))
        releases = []
        
        for i, match in enumerate(matches):
            tag_name = f"v{match.group(1)}"
            published_at = match.group(2).strip()
            
            start_idx = match.end()
            end_idx = matches[i+1].start() if i + 1 < len(matches) else len(content)
            
            body = content[start_idx:end_idx].strip()
            body = re.sub(r"\n+---+\s*$", "", body).strip()
            
            releases.append({
                "tag_name": tag_name,
                "published_at": published_at,
                "name": f"Version {match.group(1)}",
                "body": body
            })
        return releases
    except Exception:
        return []

@app.get("/i18n/languages")
def list_languages():
    from app.routers.i18n import list_all_languages
    try:
        langs = list_all_languages()
        if langs:
            return {"languages": langs}
    except Exception:
        pass
    return {"languages": ["fr", "en"]}

from app.routers import web_push as web_push_router
from app.routers import users, awards, tournaments, tournament_closing, room, ia, ia_models, diagnostics, dashboard, i18n, public_chat, lancommander, lancommander_servers, lancommander_share, lancommander_frontal

app.include_router(users.router)
app.include_router(awards.router)
app.include_router(tournaments.router)
app.include_router(tournament_closing.router)
app.include_router(room.router)
app.include_router(ia.router)
app.include_router(ia_models.router)
app.include_router(diagnostics.router)
app.include_router(dashboard.router)
app.include_router(i18n.router)
app.include_router(notifications.router)
app.include_router(notifications.router, prefix="/api")
app.include_router(devices.router)
app.include_router(devices.router, prefix="/api")
app.include_router(web_push_router.router)
app.include_router(players.router)
app.include_router(public_chat.router)
app.include_router(lancommander.router)
app.include_router(lancommander_servers.router)
app.include_router(lancommander_share.router)
app.include_router(lancommander_frontal.router)
app.include_router(lancommander_frontal.share_router)

# Serve uploaded images (legacy static mount)
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
os.makedirs("static/uploads/games", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Serve chat images from data volume
DATA_DIR = os.path.dirname(os.getenv("DATABASE_PATH", "/app/data/alanbix.db"))
os.makedirs(os.path.join(DATA_DIR, "chat_images", "public"), exist_ok=True)
os.makedirs(os.path.join(DATA_DIR, "chat_images", "players"), exist_ok=True)
os.makedirs(os.path.join(DATA_DIR, "info_files"), exist_ok=True)
os.makedirs(os.path.join(DATA_DIR, "avatars"), exist_ok=True)
os.makedirs(os.path.join(DATA_DIR, "i18n"), exist_ok=True)
os.makedirs(os.path.join(DATA_DIR, "game_images"), exist_ok=True)

# Thumbnails: the original game covers weigh up to 1.2 MB and are shown as 48 px
# tiles. /data/thumbs/<width>/<kind>/<file> serves a small WebP copy, generated
# once, cached on disk and by the browser. Registered before the /data mount.
THUMB_WIDTHS = (96, 160, 320, 640)
THUMB_KINDS = ("game_images", "avatars", "games")


def _frontend_dir() -> str:
    candidates = [
        os.environ.get("FRONTEND_DIST_DIR"),
        "/app/frontend_dist",
        "/app/frontend/build",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "build")),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static")),
        os.path.abspath("frontend/build"),
        os.path.abspath("build"),
    ]
    return next((d for d in candidates if d and os.path.isdir(d)), "/app/frontend_dist")


@app.get("/data/thumbs/{width}/{kind}/{filename}")
def get_thumbnail(width: int, kind: str, filename: str):
    from fastapi import HTTPException
    if width not in THUMB_WIDTHS or kind not in THUMB_KINDS or "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=404)
    source_dir = os.path.join(_frontend_dir(), "games") if kind == "games" else os.path.join(DATA_DIR, kind)
    source = os.path.join(source_dir, filename)
    if not os.path.isfile(source):
        raise HTTPException(status_code=404)
    thumb_dir = os.path.join(DATA_DIR, "thumbs", str(width), kind)
    os.makedirs(thumb_dir, exist_ok=True)
    thumb = os.path.join(thumb_dir, os.path.splitext(filename)[0] + ".webp")
    headers = {"Cache-Control": "public, max-age=604800"}
    if not os.path.isfile(thumb) or os.path.getmtime(thumb) < os.path.getmtime(source):
        try:
            from PIL import Image
            with Image.open(source) as img:
                img.thumbnail((width, width * 2))
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA" if "transparency" in img.info else "RGB")
                tmp = thumb + ".tmp"
                img.save(tmp, "WEBP", quality=80, method=4)
            os.replace(tmp, thumb)
        except Exception:
            # Unreadable or unsupported image: fall back to the original file
            return FileResponse(source, headers=headers)
    return FileResponse(thumb, media_type="image/webp", headers=headers)


# Only the folders the interface shows are served. The data folder also holds the
# database, the token signing key (.secret_key), the push keys and backups: mounting
# all of it let anyone download them without an account.
PUBLIC_DATA_FOLDERS = ("avatars", "chat_images", "game_images", "info_files")
for _folder in PUBLIC_DATA_FOLDERS:
    app.mount(f"/data/{_folder}", StaticFiles(directory=os.path.join(DATA_DIR, _folder)), name=f"data_{_folder}")


@app.api_route("/data/{rest:path}", methods=["GET", "HEAD"], include_in_schema=False)
def data_not_public(rest: str):
    """Anything else under /data is a 404, not the app page."""
    from fastapi import HTTPException
    raise HTTPException(status_code=404)





@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: Optional[str] = None, client: Optional[str] = "web"):
    await manager.connect(websocket)
    from .auth import get_user_id_from_token
    import json

    client_type = (client or "web").lower()

    # If token was provided in connection query param
    if token:
        user_id = get_user_id_from_token(token)
        if user_id:
            await manager.register_user(websocket, user_id, client_type=client_type)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                if isinstance(data, dict):
                    msg_type = data.get("type")
                    if msg_type == "auth" and data.get("token"):
                        user_id = get_user_id_from_token(data["token"])
                        if user_id:
                            msg_client = str(data.get("client", client_type)).lower()
                            await manager.register_user(websocket, user_id, client_type=msg_client)
                    elif msg_type == "ping":
                        await websocket.send_json({"type": "pong", "timestamp": data.get("timestamp")})
            except Exception:
                pass
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        await manager.disconnect(websocket)

# SPA Fallback for Frontend
from fastapi.responses import FileResponse
from starlette.responses import Response

def _cache_headers(file_path: str) -> dict:
    """Return appropriate Cache-Control headers based on file path.
    
    Vite/SvelteKit generates hashed filenames for JS/CSS in _app/immutable/,
    making them safe to cache forever.  index.html must always be revalidated
    so browsers pick up new asset hashes after deployments.
    """
    # Immutable hashed assets (e.g. _app/immutable/chunks/app.DxF3k2.js)
    if "/_app/immutable/" in file_path.replace("\\", "/"):
        return {"Cache-Control": "public, max-age=31536000, immutable"}
    # Images and fonts (game covers, logos): cache for a day instead of re-downloading
    # several hundred KB on every page load
    if file_path.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico", ".woff", ".woff2")):
        return {"Cache-Control": "public, max-age=86400"}
    # Everything else (index.html, manifest…) — always revalidate
    return {"Cache-Control": "no-cache, no-store, must-revalidate"}

# Some page addresses are also API addresses (/dashboard/info). When the
# browser opens one directly (reload, bookmark), serve the app, not the JSON.
SPA_PAGES_SHARING_API_PATH = {"/dashboard/info"}

@app.middleware("http")
async def watch_proxies(request, call_next):
    # A reverse proxy or a tunnel Alanbix does not trust makes every visitor look alike: say so (proxy_watch.py)
    proxy_watch.note(request.client.host if request.client else "", request.headers.get("x-forwarded-for", ""),
                     request.url.path)
    return await call_next(request)

@app.middleware("http")
async def uploaded_files_stay_files(request, call_next):
    # Files under /data come from players: the browser keeps the announced type
    # (nosniff), and a page stored there before 1.57.4 (avatar named .html) runs
    # sandboxed, without access to the app or its session
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/data/"):
        response.headers["X-Content-Type-Options"] = "nosniff"
        if path.startswith(("/data/avatars/", "/data/chat_images/", "/data/game_images/")):
            response.headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"
    return response

@app.middleware("http")
async def spa_page_navigation(request, call_next):
    if (request.method == "GET"
            and request.url.path.rstrip("/") in SPA_PAGES_SHARING_API_PATH
            and request.headers.get("sec-fetch-mode") == "navigate"):
        return await serve_spa("")
    return await call_next(request)

@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    import os
    candidate_dirs = [
        os.environ.get("FRONTEND_DIST_DIR"),
        "/app/frontend_dist",
        "/app/frontend/build",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "build")),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static")),
        os.path.abspath("frontend/build"),
        os.path.abspath("build")
    ]
    base_dir = next((d for d in candidate_dirs if d and os.path.isdir(d)), "/app/frontend_dist")
    
    # Handle empty path (root)
    if not full_path:
        full_path = "index.html"
        
    path = os.path.join(base_dir, full_path)
    
    # Security check to prevent path traversal
    if not os.path.abspath(path).startswith(os.path.abspath(base_dir)):
        index = os.path.join(base_dir, "index.html")
        return FileResponse(index, headers=_cache_headers(index))

    if os.path.isfile(path):
        return FileResponse(path, headers=_cache_headers(path))
        
    # Fallback to index.html for SPA routing
    index_path = os.path.join(base_dir, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path, headers=_cache_headers(index_path))
        
    # A Response, not a dict: the page-navigation middleware returns this as is
    from fastapi.responses import JSONResponse
    return JSONResponse({"error": "Frontend not built or not found"}, status_code=404)


