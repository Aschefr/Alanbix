import os
import json
import httpx
import asyncio
import uuid
import shutil
import base64
import time
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from ..websockets import manager as ws_manager
from .. import models, schemas, auth, database
from .. import ia_builtin_embed
from ..ia_knowledge import search_knowledge, knowledge_prompt, index_entry, reindex_all, status as knowledge_status
from ..ia_utils import ia_client, register_instance_keys, no_think
from starlette.requests import Request as StarletteRequest
from ..ia_compression import run_truncation, truncation_index, split_kept, message_line
from ..ia_title_utils import _is_default_title, _build_title_prompt, _clean_title
from ..clock import utcnow
from ..ia_access import conversation_for, message_for, chat_image_file, checked_image_path, send_to_owner_and_admins

router = APIRouter(prefix="/ia", tags=["IA"])

# --- Multi-instance Ollama support ---

_round_robin_idx = 0
_active_requests = {}  # url -> int (active generation count)

MIN_CONTEXT_WINDOW = 16384
DEFAULT_TEMPERATURE = 0.2  # the value the admin page recommends; also what a chat used when none was saved


def get_effective_config(db: Session):
    db_config = db.query(models.SystemConfig).filter(models.SystemConfig.key == "ia_settings").first()
    if db_config:
        # Assurer la compatibilité rétroactive des anciens réglages en BDD
        val = db_config.value
        if "network_tools_enabled" not in val:
            val["network_tools_enabled"] = True
        if "auto_moderation_enabled" not in val:
            val["auto_moderation_enabled"] = True
        if "tool_calling_mode" not in val:
            val["tool_calling_mode"] = "stream_intercept"
        # call_admin anti-spam settings
        if "call_admin_enabled" not in val:
            val["call_admin_enabled"] = True
        if "call_admin_button_enabled" not in val:
            val["call_admin_button_enabled"] = True
        if "call_admin_cooldown_minutes" not in val:
            val["call_admin_cooldown_minutes"] = 30
        if "call_admin_daily_limit" not in val:
            val["call_admin_daily_limit"] = 3
        if "call_admin_global_hourly_limit" not in val:
            val["call_admin_global_hourly_limit"] = 15
        # rag suggestion settings
        if "rag_suggestion_enabled" not in val:
            val["rag_suggestion_enabled"] = True
        if "rag_min_score" not in val:
            val["rag_min_score"] = 0.65
        # Thinking (Ollama): kept for the chats, which use tools; off for the tasks without tools,
        # where the 2026-11-08 bench found the same answers 2 to 7 times faster
        if "think_chat" not in val:
            val["think_chat"] = True
        if "think_tasks" not in val:
            val["think_tasks"] = False
        # Saved before the slider existed, or never set: the page showed "NaN" and the chat used 0.2 anyway
        if not isinstance(val.get("temperature"), (int, float)):
            val["temperature"] = DEFAULT_TEMPERATURE
        # The instructions and tool definitions alone take ~6,000 tokens: below 16K little is left
        try:
            val["context_window"] = max(int(val.get("context_window") or MIN_CONTEXT_WINDOW), MIN_CONTEXT_WINDOW)
        except (TypeError, ValueError):
            val["context_window"] = MIN_CONTEXT_WINDOW
        return val
    return {
        "ollama_host": os.getenv("OLLAMA_HOST") or "http://host.docker.internal:11434",
        "model": "",
        "rag_enabled": True,
        "network_tools_enabled": True,
        "auto_moderation_enabled": True,
        "tool_calling_mode": "stream_intercept",
        "call_admin_enabled": True,
        "call_admin_button_enabled": True,
        "call_admin_cooldown_minutes": 30,
        "call_admin_daily_limit": 3,
        "call_admin_global_hourly_limit": 15,
        "rag_suggestion_enabled": True,
        "rag_min_score": 0.65,
        "context_window": MIN_CONTEXT_WINDOW,
        "think_chat": True,
        "think_tasks": False,
        "temperature": DEFAULT_TEMPERATURE,
    }

def get_instances(db: Session):
    """Extract instance list from config. Returns [] if no instances configured."""
    cfg = get_effective_config(db)
    instances = cfg.get("ollama_instances")
    if instances and len(instances) > 0:
        register_instance_keys(instances)
        return instances
    # Legacy single-host fallback (only if ollama_host is explicitly set)
    host = cfg.get("ollama_host", os.getenv("OLLAMA_HOST", ""))
    model = cfg.get("model", "")
    if host and model:
        return [{"url": host, "label": "Default", "model": model, "enabled": True, "priority": 0}]
    return []

def is_openai_host(url: str) -> bool:
    clean = url.rstrip("/")
    return clean.endswith("/v1") or "/v1/" in clean or "openai" in clean.lower()

_health_cache = {}  # url -> (timestamp, ok, latency, models)

async def _check_instance_health(url: str, timeout: float = 3.0, api_key: str = ""):
    """Ping an Ollama or OpenAI instance, return (ok, latency_ms, models). Uses cache to prevent high latency.
    api_key tests a key that is not saved yet (the saved ones are added by ia_client)."""
    import time
    now = time.time()
    if url in _health_cache and not api_key:
        cached_time, ok, latency, models = _health_cache[url]
        if now - cached_time < 10.0:
            return ok, latency, models

    clean_url = url.rstrip("/")
    is_openai = is_openai_host(clean_url)

    try:
        async with ia_client(headers={"Authorization": f"Bearer {api_key}"} if api_key else None) as client:
            t0 = time.time()
            if is_openai:
                res = await client.get(f"{clean_url}/models", timeout=timeout)
                latency = round((time.time() - t0) * 1000)
                if res.status_code == 200:
                    data = res.json()
                    model_names = [m.get("id", "?") for m in data.get("data", [])]
                    _health_cache[url] = (now, True, latency, model_names)
                    return True, latency, model_names
            else:
                try:
                    res = await client.get(f"{clean_url}/api/tags", timeout=timeout)
                    latency = round((time.time() - t0) * 1000)
                    if res.status_code == 200:
                        data = res.json()
                        model_names = [m.get("name", "?") for m in data.get("models", [])]
                        _health_cache[url] = (now, True, latency, model_names)
                        return True, latency, model_names
                except Exception:
                    # Fallback check if it was configured as Ollama but is actually OpenAI
                    res = await client.get(f"{clean_url}/v1/models", timeout=timeout)
                    latency = round((time.time() - t0) * 1000)
                    if res.status_code == 200:
                        data = res.json()
                        model_names = [m.get("id", "?") for m in data.get("data", [])]
                        _health_cache[url] = (now, True, latency, model_names)
                        return True, latency, model_names
    except Exception:
        pass
    _health_cache[url] = (now, False, 0, [])
    return False, 0, []


async def pick_instance(db: Session, model: str = None):
    """Round-robin among enabled instances. Silent failover on unhealthy ones.
    If model is specified, prefer instances with matching model affinity."""
    global _round_robin_idx
    instances = [i for i in get_instances(db) if i.get("enabled", True)]
    if not instances:
        return None
    
    # Sort by priority (lower = higher priority), stable sort preserves order for equal priorities
    instances.sort(key=lambda i: i.get("priority", 10))
    
    # If model specified, prefer instances with that model affinity
    if model:
        affinity = [i for i in instances if i.get("model") == model]
        if affinity:
            instances = affinity
    
    n = len(instances)
    for attempt in range(n):
        idx = (_round_robin_idx + attempt) % n
        inst = instances[idx]
        ok, _, _ = await _check_instance_health(inst["url"], timeout=2.0)
        if ok:
            _round_robin_idx = (idx + 1) % n
            return inst
    # All down — return first anyway, let the caller handle the error
    return instances[0]

@router.get("/models")
async def list_models(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Merge models from all enabled instances (deduplicated)."""
    instances = [i for i in get_instances(db) if i.get("enabled", True)]
    seen = set()
    all_models = []
    for inst in instances:
        url = inst["url"].rstrip("/")
        is_openai = is_openai_host(url)
        try:
            async with ia_client() as client:
                if is_openai:
                    res = await client.get(f"{url}/models", timeout=5.0)
                    if res.status_code == 200:
                        for m in res.json().get("data", []):
                            name = m.get("id")
                            if name and name not in seen:
                                seen.add(name)
                                all_models.append({
                                    "name": name,
                                    "details": {"family": "openai", "parameter_size": "unknown"}
                                })
                else:
                    try:
                        res = await client.get(f"{url}/api/tags", timeout=5.0)
                        if res.status_code == 200:
                            for m in res.json().get("models", []):
                                if m["name"] not in seen:
                                    seen.add(m["name"])
                                    all_models.append(m)
                    except Exception:
                        # Fallback to OpenAI endpoint on Ollama host
                        res = await client.get(f"{url}/v1/models", timeout=5.0)
                        if res.status_code == 200:
                            for m in res.json().get("data", []):
                                name = m.get("id")
                                if name and name not in seen:
                                    seen.add(name)
                                    all_models.append({
                                        "name": name,
                                        "details": {"family": "openai", "parameter_size": "unknown"}
                                    })
        except Exception:
            pass
    return {"models": all_models}

@router.post("/test-connection")
async def test_connection(config: dict, admin: models.User = Depends(auth.get_current_admin)):
    url = config.get("url") or config.get("ollama_host", "")
    api_key = (config.get("api_key") or "").strip()
    ok, latency, model_names = await _check_instance_health(url, timeout=5.0, api_key=api_key)
    if ok:
        return {"status": "ok", "latency_ms": latency, "models": model_names}
    return {"status": "error", "detail": "Connection failed"}

@router.get("/instances/status")
async def instances_status(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Return health status of all configured instances."""
    from ..ia_queue import queue_manager
    from .i18n import bulk_translate_active_urls
    instances = get_instances(db)
    # Build a set of URLs currently being used by active queue entries
    active_urls = set()
    for entry in queue_manager._active.values():
        host = entry.payload.get("ollama_host", "")
        if host:
            active_urls.add(host.rstrip("/"))
    # Also include URLs busy with bulk i18n translation
    for url in bulk_translate_active_urls:
        active_urls.add(url.rstrip("/"))
    results = []
    for inst in instances:
        inst_url = inst["url"].rstrip("/")
        ok, latency, model_names = await _check_instance_health(inst["url"])
        is_busy = inst_url in active_urls
        avg_dur = queue_manager._instance_avg_durations.get(inst["url"], None)
        if avg_dur is None:
            avg_dur = queue_manager._instance_avg_durations.get(inst_url, None)
        results.append({
            "url": inst["url"],
            "label": inst.get("label", ""),
            "model": inst.get("model", ""),
            "enabled": inst.get("enabled", True),
            "online": ok,
            "latency_ms": latency,
            "available_models": model_names,
            "busy": is_busy,
            "active_requests": 1 if is_busy else 0,
            "avg_duration": round(avg_dur, 1) if avg_dur is not None else None
        })
    return results

def _public_instance(inst: dict) -> dict:
    """An instance as sent to the browser: the API key never leaves the server."""
    out = {k: v for k, v in inst.items() if k != "api_key"}
    out["has_api_key"] = bool((inst.get("api_key") or "").strip())
    return out


def _keep_saved_keys(new_instances: list, old_instances: list) -> None:
    """The browser never has the saved keys: an instance sent back without a key keeps
    the saved one, unless clear_api_key asks to remove it."""
    old_keys = {(i.get("url") or "").rstrip("/"): i.get("api_key") for i in old_instances or [] if i.get("api_key")}
    for inst in new_instances or []:
        typed = (inst.get("api_key") or "").strip()
        if typed:
            inst["api_key"] = typed
        elif not inst.get("clear_api_key") and old_keys.get((inst.get("url") or "").rstrip("/")):
            inst["api_key"] = old_keys[(inst.get("url") or "").rstrip("/")]
        else:
            inst.pop("api_key", None)
        inst.pop("has_api_key", None)
        inst.pop("clear_api_key", None)


@router.get("/config")
def get_ia_config(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    cfg = dict(get_effective_config(db))
    if cfg.get("ollama_instances"):
        cfg["ollama_instances"] = [_public_instance(i) for i in cfg["ollama_instances"]]
    # Include system_prompt from SystemConfig
    sp = db.query(models.SystemConfig).filter(models.SystemConfig.key == "system_prompt").first()
    cfg["system_prompt"] = sp.value if sp else ""
    # No AI server set up: players get a "call an organiser" page instead of an assistant that can only fail
    cfg["ai_ready"] = any(i.get("enabled", True) and i.get("url") for i in get_instances(db))
    return cfg

@router.post("/config")
async def update_ia_config(config_data: dict, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    config = db.query(models.SystemConfig).filter(models.SystemConfig.key == "ia_settings").first()
    _keep_saved_keys(config_data.get("ollama_instances"), (config.value or {}).get("ollama_instances") if config else [])
    register_instance_keys(config_data.get("ollama_instances"))
    if not config:
        config = models.SystemConfig(key="ia_settings", value=config_data)
        db.add(config)
    else:
        config.value = config_data
    db.commit()

    # Hot-restart queue workers to match new instance count (G-52)
    instances = config_data.get("ollama_instances", [])
    enabled_count = max(1, sum(1 for inst in instances if inst.get("enabled", True)))
    from ..ia_queue import queue_manager
    asyncio.create_task(queue_manager.restart_workers(enabled_count))

    await ws_manager.broadcast({"type": "ia_config_updated"})
    return {"status": "updated"}

def get_active_system_prompt(db: Session) -> str:
    lang_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_default_language").first()
    lang = lang_cfg.value if lang_cfg else "fr"
    
    try:
        from .i18n import load_i18n_merged
        i18n_data = load_i18n_merged(lang)
        prompt = i18n_data.get("system_prompt", "")
        if prompt:
            return prompt
    except Exception as e:
        print(f"[ERROR] Failed to read system_prompt for lang {lang}: {e}")
        
    sp_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == f"system_prompt_{lang}").first()
    if sp_cfg and sp_cfg.value:
        return sp_cfg.value
        
    if lang == "fr":
        legacy = db.query(models.SystemConfig).filter(models.SystemConfig.key == "system_prompt").first()
        if legacy and legacy.value:
            return legacy.value
        
    if lang == "en":
        return "You are Alanbix, the assistant of this LAN party. Talk like a player giving a hand: simple, direct, relaxed. Answer the question first, in one to three sentences. Joke only when the player jokes. If you don't know, say so, don't invent."
    return "Tu es Alanbix, l'assistant de cette LAN party. Parle comme un joueur qui donne un coup de main : simple, direct, détendu, et tutoie. Réponds d'abord à la question, en une à trois phrases. Plaisante seulement si le joueur plaisante. Si tu ne sais pas, dis-le, n'invente pas."

def get_active_closing_prompt(db: Session) -> str:
    lang_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_default_language").first()
    lang = lang_cfg.value if lang_cfg else "fr"
    
    try:
        from .i18n import load_i18n_merged
        i18n_data = load_i18n_merged(lang)
        prompt = i18n_data.get("tournament_closing_prompt", "")
        if prompt:
            return prompt
    except Exception as e:
        print(f"[ERROR] Failed to read tournament_closing_prompt for lang {lang}: {e}")
        
    cp_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == f"tournament_closing_prompt_{lang}").first()
    if cp_cfg and cp_cfg.value:
        return cp_cfg.value
        
    if lang == "fr":
        legacy = db.query(models.SystemConfig).filter(models.SystemConfig.key == "tournament_closing_prompt").first()
        if legacy and legacy.value:
            return legacy.value
            
    if lang == "en":
        return "You are an enthusiastic video game tournament (LAN) commentator. You can use sarcasm and gently tease players. Use humor as much as possible."
    return "Tu est un commentateur enthousiaste de tournois de jeux vidéo (LAN). Tu peut faire du sarcasme et gentiment taquiner les joueurs. Fait de l'humour autant que possible."

def build_base_prompt_parts(db: Session, user, player_lang: Optional[str]):
    """Layered prompt: editable personality, fixed operating rules, app guide, live context (who, when, where).
    Shared by the chat and the admin preview so the preview shows exactly what the model gets."""
    from ..ia_prompt import rules_block, app_guide_block, live_context_block
    from .i18n import list_all_languages
    lang_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_default_language").first()
    lan_lang = lang_cfg.value if lang_cfg and lang_cfg.value else "fr"
    # Rules, guide and live context follow the player's interface so button names match what they see;
    # the personality stays the admin's text in the LAN language
    prompt_lang = (player_lang or lan_lang).lower()[:2]
    if prompt_lang not in list_all_languages():
        prompt_lang = lan_lang
    parts = [get_active_system_prompt(db), rules_block(prompt_lang)]
    app_guide = app_guide_block(prompt_lang)
    if app_guide:
        parts.append(app_guide)
    parts.append(live_context_block(db, models, user, prompt_lang))
    return parts, prompt_lang, lan_lang


@router.get("/admin/prompt-preview")
def admin_prompt_preview(lang: Optional[str] = None, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """The base system prompt as the model receives it, built for the requesting admin.
    Per-request parts (knowledge base excerpts, admin-call limits, compressed history) are added on top."""
    from ..ia_prompt import language_block
    parts, prompt_lang, _ = build_base_prompt_parts(db, admin, lang)
    parts.append(language_block(prompt_lang))
    text = "\n\n".join(parts)
    return {"prompt": text, "lang": prompt_lang, "chars": len(text), "estimated_tokens": int(len(text) / 3.5)}


@router.get("/conversations")
def list_conversations(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    convs = db.query(models.Conversation).filter(models.Conversation.user_id == user.id).order_by(models.Conversation.created_at.desc()).all()
    results = []
    for c in convs:
        unread_count = db.query(models.ChatMessage).filter(
            models.ChatMessage.conversation_id == c.id,
            models.ChatMessage.id > (c.player_last_read_message_id or 0),
            models.ChatMessage.role.in_(["bot", "admin"])
        ).count()
        results.append({
            "id": c.id,
            "title": c.title,
            "user_id": c.user_id,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "model": c.model,
            "unread_count": unread_count,
            "has_new_messages": unread_count > 0
        })
    return results

@router.post("/conversations", response_model=schemas.Conversation)
def create_conversation(conv: schemas.ConversationBase, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    if user.ia_blocked:
        raise HTTPException(403, detail="Votre accès à l'IA a été suspendu par un administrateur.")
    db_conv = models.Conversation(title=conv.title, user_id=user.id)
    db.add(db_conv)
    db.commit()
    db.refresh(db_conv)
    return db_conv

CHAT_IMAGES_DIR = os.path.join(os.path.dirname(os.getenv("DATABASE_PATH", "/app/data/alanbix.db")), "chat_images")
MAX_IMAGE_SIZE = 8 * 1024 * 1024  # 8 Mo
ALLOWED_MIME = {"image/jpeg", "image/png", "image/gif", "image/webp"}

@router.post("/upload-image")
async def upload_image(conversation_id: int = Form(...), file: UploadFile = File(...), db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Upload an image for a chat message. Returns the relative path."""
    conversation_for(db, conversation_id, user)
    if user.ia_blocked:
        raise HTTPException(403, detail="Votre accès à l'IA a été suspendu par un administrateur.")
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(400, detail="Type de fichier non supporté. JPEG, PNG, GIF, WebP uniquement.")
    data = await file.read(MAX_IMAGE_SIZE + 1)  # never more than the limit in memory
    if len(data) > MAX_IMAGE_SIZE:
        raise HTTPException(400, detail="Image trop volumineuse (max 8 Mo).")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else "jpg"
    if ext not in ("jpg", "jpeg", "png", "gif", "webp"):
        ext = "jpg"
    img_dir = os.path.join(CHAT_IMAGES_DIR, str(conversation_id))
    os.makedirs(img_dir, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(img_dir, filename)
    with open(filepath, "wb") as f:
        f.write(data)
    rel_path = f"chat_images/{conversation_id}/{filename}"
    return {"image_path": rel_path}

@router.delete("/conversations/{conv_id}")
def delete_conversation(conv_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    conv = db.query(models.Conversation).filter(models.Conversation.id == conv_id, models.Conversation.user_id == user.id).first()
    if not conv:
        raise HTTPException(status_code=404)
    # Clean up image files
    img_dir = os.path.join(CHAT_IMAGES_DIR, str(conv_id))
    if os.path.isdir(img_dir):
        shutil.rmtree(img_dir, ignore_errors=True)
    db.delete(conv)
    db.commit()
    return {"status": "ok"}

@router.get("/conversations/{conv_id}/messages")
def get_messages(conv_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    conv = conversation_for(db, conv_id, user)
    messages = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == conv_id).order_by(models.ChatMessage.timestamp.asc()).all()
    old_last_read = conv.player_last_read_message_id or 0
    if messages:
        conv.player_last_read_message_id = messages[-1].id
        db.commit()
    
    # Estimate tokens — only count messages that Ollama will see (post-compression) + compressed context
    # Add overhead for system prompt + user identity + tool definitions (~1300 tokens)
    SYSTEM_OVERHEAD_TOKENS = 1300
    if conv.compressed_at:
        active_msgs = [m for m in messages if m.timestamp >= conv.compressed_at]
    else:
        active_msgs = messages
    active_chars = sum(len(m.content) for m in active_msgs)
    ctx_chars = len(conv.compressed_context or "") if conv.compressed_context else 0
    est_tokens = int((active_chars + ctx_chars) / 3.5) + SYSTEM_OVERHEAD_TOKENS
    
    return {
        "messages": [
            {"id": m.id, "role": m.role, "content": m.content, "image_path": m.image_path, "timestamp": m.timestamp.isoformat(), "meta": m.meta}
            for m in messages
        ],
        "usage": {"estimated_tokens": est_tokens},
        "admin_override": conv.admin_override or False,
        "last_read_message_id": old_last_read,
        "compression": {
            "mode": conv.compression_mode,
            "auto_mode": conv.auto_compression_mode,
            "compressed_at": conv.compressed_at.isoformat() if conv.compressed_at else None,
            "context": conv.compressed_context
        }
    }

class CompressRequest(BaseModel):
    mode: str
    lang: Optional[str] = None  # the player's interface language, for the summary's language and titles

@router.post("/compress/{conv_id}")
async def compress_context(conv_id: int, req: CompressRequest, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    conv = conversation_for(db, conv_id, user)
    if user.ia_blocked:
        raise HTTPException(403, detail="Votre accès à l'IA a été suspendu par un administrateur.")
        
    history = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == conv_id).order_by(models.ChatMessage.timestamp.asc()).all()

    # Determine which messages to process
    # "compact", the former third mode, is now the summary (conversations and phones may still ask for it)
    mode = "truncate" if req.mode == "truncate" else "summary"
    old_mode = "truncate" if conv.compression_mode == "truncate" else "summary"
    mode_switch = conv.compressed_at and conv.compression_mode and old_mode != mode
    if mode_switch:
        # Mode change: re-compress ONLY the original pre-compression messages (before compressed_at)
        # to replace the summary without touching the post-compression conversation.
        messages_to_process = [m for m in history if m.timestamp < conv.compressed_at]
        # Preserve original cutoff — don't change compressed_at
        preserving_cutoff = True
    else:
        # Normal case: compress messages after last compression boundary (new messages)
        messages_to_process = [m for m in history if not conv.compressed_at or m.timestamp >= conv.compressed_at]
        preserving_cutoff = False

    if not messages_to_process:
        return {"status": "ok"}
        
    ia_cfg = get_effective_config(db)
    model_to_use = conv.model or ia_cfg.get('model', '')
    instance = await pick_instance(db, model=model_to_use)
    if not instance:
        raise HTTPException(503, "Aucune instance IA configurée par l'administrateur")
    url = instance["url"]
    if not conv.model and instance.get("model"):
        model_to_use = instance["model"]
    model = model_to_use
    
    num_ctx = ia_cfg.get("context_window") or 16384
    # When switching mode, the old context is not carried over: start fresh from the raw messages
    previous = conv.compressed_context if conv.compressed_context and not mode_switch else ""

    if mode == "truncate":
        # A mode switch re-processes messages already out of the context: they all go to the index
        dropped, kept = (messages_to_process, []) if mode_switch else run_truncation(messages_to_process, num_ctx)
        if dropped:
            conv.compressed_context = truncation_index(previous, dropped, num_ctx)
            if not preserving_cutoff:
                conv.compressed_at = kept[0].timestamp if kept else utcnow()
            conv.compression_mode = "truncate"
            conv.auto_compression_mode = "truncate"
            db.commit()
        return {"status": "ok"}

    # Summary ("compact", the former mode, now does the same). The last exchanges stay word for word,
    # except on a mode switch, where every message to process is already out of the context.
    to_summarize, kept = (messages_to_process, []) if mode_switch else split_kept(messages_to_process, num_ctx)
    if not to_summarize:
        return {"status": "ok"}
    lines = [message_line(m.role, m.content) for m in to_summarize]
    cutoff_time = conv.compressed_at if preserving_cutoff else (kept[0].timestamp if kept else utcnow())

    # The summary is written in the player's interface language, else the LAN's
    lan_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_default_language").first()
    summary_lang = req.lang or (lan_cfg.value if lan_cfg and lan_cfg.value else "fr")

    # Route through AI queue for compact/summary (requires GPU)
    from ..ia_queue import queue_manager, QueueEntry
    entry = QueueEntry(
        priority=15,
        created_at=time.time(),
        user_id=user.id,
        username=user.username,
        conversation_id=conv_id,
        task_type="compress",
        payload={
            "ollama_host": url,
            "model": model,
            "previous": previous,
            "lines": lines,
            "num_ctx": num_ctx,
            "think": ia_cfg.get("think_tasks", False),
            "lang": summary_lang,
        }
    )
    entry, position = await queue_manager.enqueue(entry)

    # Wait for the worker to finish (with timeout): loading a big model, then one call per part of a long text
    try:
        await asyncio.wait_for(entry.done_event.wait(), timeout=600.0)
    except asyncio.TimeoutError:
        await queue_manager.cancel(entry.id)
        raise HTTPException(504, "Timeout — la file d'attente IA est saturée. Réessayez plus tard.")
    
    # Read result
    result_data = await entry.result_stream.get()
    if result_data.get("rejected"):
        raise HTTPException(500, "Le résumé de l'IA était incomplet ; la conversation n'a pas été modifiée. Réessayez.")
    if result_data.get("error"):
        raise HTTPException(500, result_data.get("result", "Erreur de compression"))
    
    res = result_data.get("result", "")
    if not res or not res.strip():
        raise HTTPException(500, "L'IA n'a pas pu compresser le contexte (réponse vide). Réessayez ou choisissez un autre mode.")
        
    conv.compressed_context = res.strip()
    conv.compressed_at = cutoff_time
    conv.compression_mode = "summary"
    conv.auto_compression_mode = "summary"
    db.commit()
        
    return {"status": "ok"}

@router.delete("/compress/{conv_id}")
async def revert_compression(conv_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    conv = conversation_for(db, conv_id, user)
    if conv:
        conv.compression_mode = None
        conv.auto_compression_mode = None
        conv.compressed_context = None
        conv.compressed_at = None
        db.commit()
    return {"status": "ok"}

@router.delete("/message/{msg_id}")
async def delete_message(msg_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    msg = db.query(models.ChatMessage).filter(models.ChatMessage.id == msg_id).first()
    if msg:
        conversation_for(db, msg.conversation_id, user)
        if msg.role == "admin" and not user.is_admin:
            raise HTTPException(status_code=403, detail="Vous n'êtes pas autorisé à supprimer un message de l'administrateur.")
        
        conversation_id = msg.conversation_id
        db.delete(msg)
        db.commit()
        await ws_manager.broadcast({
            "type": "ia_message_deleted",
            "conversation_id": conversation_id,
            "message_id": msg_id
        })
    return {"status": "ok"}

class MessageEdit(BaseModel):
    content: str

@router.put("/message/{msg_id}")
async def edit_message(msg_id: int, body: MessageEdit, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    msg = message_for(db, msg_id, user)
    msg.content = body.content
    db.commit()
    return {"status": "ok"}

class CompressedContextEdit(BaseModel):
    context: str

@router.put("/compress/{conv_id}/edit")
async def edit_compressed_context(conv_id: int, body: CompressedContextEdit, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    conv = conversation_for(db, conv_id, user)
    conv.compressed_context = body.context
    db.commit()
    return {"status": "ok"}

@router.post("/regenerate/{conv_id}")
async def regenerate_last(conv_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    conversation_for(db, conv_id, user)
    last_assistant = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == conv_id, models.ChatMessage.role == "bot").order_by(models.ChatMessage.timestamp.desc()).first()
    if last_assistant:
        db.delete(last_assistant)
        db.commit()
    last_user = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == conv_id, models.ChatMessage.role == "user").order_by(models.ChatMessage.timestamp.desc()).first()
    if not last_user:
        raise HTTPException(404)
    return {"status": "ok", "last_user_content": last_user.content}

class RenameRequest(BaseModel):
    title: str

@router.patch("/conversations/{conv_id}/title")
def rename_conversation(conv_id: int, body: RenameRequest, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Manually rename a conversation."""
    conv = db.query(models.Conversation).filter(
        models.Conversation.id == conv_id,
        models.Conversation.user_id == user.id
    ).first()
    if not conv:
        raise HTTPException(404)
    title = body.title.strip()
    if not title or len(title) > 100:
        raise HTTPException(400, "Titre invalide (1–100 caractères)")
    conv.title = title
    db.commit()
    return {"status": "ok", "title": conv.title}

@router.post("/conversations/{conv_id}/suggest-title")
async def suggest_title(conv_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Fire-and-forget title suggestion via the IA queue. Returns immediately; result pushed via WebSocket."""
    if user.ia_blocked:
        raise HTTPException(403, detail="Votre accès à l'IA a été suspendu par un administrateur.")
    conv = db.query(models.Conversation).filter(
        models.Conversation.id == conv_id,
        models.Conversation.user_id == user.id
    ).first()
    if not conv:
        raise HTTPException(404)

    msgs = db.query(models.ChatMessage).filter(
        models.ChatMessage.conversation_id == conv_id,
        models.ChatMessage.role.in_(["user", "bot"])
    ).order_by(models.ChatMessage.timestamp.asc()).limit(6).all()

    if not msgs:
        raise HTTPException(400, "Aucun message dans cette conversation")

    excerpt_parts = []
    for m in msgs:
        prefix = "User" if m.role == "user" else "Assistant"
        excerpt_parts.append(f"{prefix}: {m.content[:200]}")
    excerpt = "\n".join(excerpt_parts)

    cfg = get_effective_config(db)
    model = conv.model or cfg.get("model", "")
    instance = await pick_instance(db, model=model)
    if not instance:
        raise HTTPException(503, "Aucune instance IA configurée par l'administrateur")
    ollama_host = instance["url"]
    if instance.get("model"):
        model = instance["model"]

    from ..ia_queue import queue_manager, QueueEntry
    # A title job runs before players' chats and outside the 1-per-user limit,
    # so each player gets at most one waiting or running at a time
    title_jobs = list(queue_manager._pending.values()) + list(queue_manager._active.values())
    if any(e.task_type == "title_suggestion" and (e.payload or {}).get("user_id") == user.id for e in title_jobs):
        return {"status": "pending"}
    import time
    entry = QueueEntry(
        priority=5,           # between admin (0) and player (10) — doesn't block chat
        created_at=time.time(),
        user_id=0,            # 0 = system task, not subject to 1-per-user limit
        username=f"system:title:{user.id}",
        conversation_id=conv_id,
        task_type="title_suggestion",
        payload={
            "ollama_host": ollama_host,
            "model": model,
            "excerpt": excerpt,
            "conversation_id": conv_id,
            "user_id": user.id,
            "num_ctx": cfg.get("context_window"),
        }
    )
    await queue_manager.enqueue(entry)
    return {"status": "pending"}


# Global dict to track user active conversations: user_id -> (conversation_id, timestamp)
active_chats = {}

@router.post("/active-chat/{conv_id}")
async def set_active_chat(conv_id: int, user: models.User = Depends(auth.get_current_user)):
    active_chats[user.id] = (conv_id, time.time())
    return {"status": "ok"}


class QueryRequest(BaseModel):
    prompt: str
    conversation_id: int
    game_id: Optional[int] = None
    image_path: Optional[str] = None
    skip_save_user: Optional[bool] = False
    lang: Optional[str] = None  # player's interface language

@router.post("/stream")
async def stream_query(request: QueryRequest, raw_request: StarletteRequest, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    conv = conversation_for(db, request.conversation_id, user)
    image_path = checked_image_path(request.image_path, conv.id, CHAT_IMAGES_DIR)
    
    # Block user if admin has banned them from AI
    if user.ia_blocked:
        blocked_msg = json.dumps({"text": "🚫 Votre accès à l'IA a été suspendu par un administrateur.", "done": True, "ia_blocked": True})
        async def blocked_response():
            yield f"data: {blocked_msg}\n\n"
        return StreamingResponse(blocked_response(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    
    # Block AI when admin has taken over
    if conv.admin_override:
        if not request.skip_save_user:
            # Still save the user message so admin can see it
            user_msg = models.ChatMessage(conversation_id=request.conversation_id, role="user", content=request.prompt, image_path=image_path)
            db.add(user_msg)
            db.commit()
        # Notify admin via WS that user sent a message
        await send_to_owner_and_admins(db, ws_manager, conv.user_id, {
            "type": "user_message_during_override",
            "conversation_id": request.conversation_id,
            "user_id": conv.user_id,
            "content": request.prompt
        })
        async def admin_mode_response():
            yield f"data: {json.dumps({'text': '🛡️ Un administrateur gère cette conversation. Votre message a été transmis.', 'done': True})}\n\n"
        return StreamingResponse(admin_mode_response(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    ia_cfg = get_effective_config(db)
    model_to_use = conv.model or ia_cfg.get('model', '')
    instance = await pick_instance(db, model=model_to_use)
    if not instance:
        raise HTTPException(503, "Aucune instance IA configurée par l'administrateur")
    ollama_host = instance["url"]
    # Use instance's model affinity if conversation has no override
    if not conv.model and instance.get("model"):
        model_to_use = instance["model"]
    
    # 1. RAG: keywords + meaning (ia_knowledge); keywords alone when no embedding model answers
    # The previous player message joins the query so a follow-up ("and how do I do that?") still finds its topic
    knowledge_docs = []
    if ia_cfg.get("rag_enabled", True):
        prev_user = db.query(models.ChatMessage).filter(
            models.ChatMessage.conversation_id == request.conversation_id,
            models.ChatMessage.role == "user"
        ).order_by(models.ChatMessage.timestamp.desc()).first()
        query_text = request.prompt
        if prev_user and not request.skip_save_user and prev_user.content != request.prompt:
            query_text = f"{prev_user.content[:300]}\n{request.prompt}"
        knowledge_docs = await search_knowledge(db, models, query_text, ollama_host, ia_cfg, game_id=request.game_id)

    # 2. History
    history_query = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == request.conversation_id)
    if conv.compressed_at:
        history_query = history_query.filter(models.ChatMessage.timestamp >= conv.compressed_at)
    history = history_query.order_by(models.ChatMessage.timestamp.asc()).all()
    
    user_msg_id = None
    if not request.skip_save_user:
        user_msg = models.ChatMessage(conversation_id=request.conversation_id, role="user", content=request.prompt, image_path=image_path)
        db.add(user_msg)
        db.commit()
        user_msg_id = user_msg.id
        # Notify admin monitoring panel in real-time that a user message was sent
        await ws_manager.broadcast({"type": "chat_updated", "conversation_id": request.conversation_id, "user_id": conv.user_id, "role": "user"})
    
    # Build system prompt — read from SystemConfig, fallback to i18n JSON, then default
    system_parts, prompt_lang, lan_lang = build_base_prompt_parts(db, user, request.lang)

    # Inject call_admin restriction status if currently limited / on cooldown
    try:
        import datetime as dt
        cooldown_min = int(ia_cfg.get("call_admin_cooldown_minutes", 30))
        daily_limit = int(ia_cfg.get("call_admin_daily_limit", 3))
        global_hourly_limit = int(ia_cfg.get("call_admin_global_hourly_limit", 15))
        now = utcnow()
        
        # User cooldown
        cutoff_cooldown = now - dt.timedelta(minutes=cooldown_min)
        recent = db.query(models.AdminCallRequest).filter(
            models.AdminCallRequest.user_id == user.id,
            models.AdminCallRequest.created_at >= cutoff_cooldown
        ).first()
        
        # User daily limit
        cutoff_day = now - dt.timedelta(hours=24)
        daily_count = db.query(models.AdminCallRequest).filter(
            models.AdminCallRequest.user_id == user.id,
            models.AdminCallRequest.created_at >= cutoff_day
        ).count()
        
        # Global hourly limit
        cutoff_hour = now - dt.timedelta(hours=1)
        global_count = db.query(models.AdminCallRequest).filter(
            models.AdminCallRequest.created_at >= cutoff_hour
        ).count()
        
        cooldown_reasons = []
        if not ia_cfg.get("call_admin_enabled", True):
            cooldown_reasons.append("The admin call tool is currently disabled by configuration.")
        elif recent:
            minutes_left = cooldown_min - int((now - recent.created_at).total_seconds() / 60)
            minutes_left = max(1, minutes_left)
            cooldown_reasons.append(f"The player is currently on cooldown. They must wait {minutes_left} more minute(s) before a new request can be transmitted.")
        elif daily_count >= daily_limit:
            cooldown_reasons.append(f"Daily limit of admin calls reached ({daily_limit}/day) for this player.")
        elif global_count >= global_hourly_limit:
            cooldown_reasons.append("The system is temporarily saturated with admin calls globally.")
            
        if cooldown_reasons:
            reasons_str = "\n".join(f"- {r}" for r in cooldown_reasons)
            tool_restrictions = (
                "=== TOOL RESTRICTIONS (CRITICAL) ===\n"
                "The `call_admin` tool is CURRENTLY BLOCKED for this user due to the following spam/limit rule:\n"
                f"{reasons_str}\n\n"
                "Do NOT invoke the `call_admin` tool. Directly and politely explain to the player (in their language, e.g. French) "
                "that you cannot contact the administrators right now due to anti-spam/frequency limits. "
                "Never promise to send the alert later by yourself: you can only act while answering. "
                "Tell them to send their request again once the wait is over, or, if it is urgent, to go and see an organiser in person."
            )
            system_parts.append(tool_restrictions)
    except Exception as e:
        print(f"[Error checking cooldown context] {e}")
    if conv.compressed_context:
        from ..ia_prompt import summary_block
        system_parts.append(summary_block(conv.compressed_context))
    if knowledge_docs:
        system_parts.append(knowledge_prompt(knowledge_docs, prompt_lang))
        
    from ..ia_prompt import language_block, LANG_NAMES
    system_parts.append(language_block(prompt_lang))
    ollama_messages = [{"role": "system", "content": "\n\n".join(system_parts)}]
    
    # Inject conversation history (include images as base64 for vision models)
    for m in history:
        msg_entry = {"role": "user" if m.role == "user" else "assistant", "content": m.content}
        img_full = chat_image_file(m.image_path, m.conversation_id, CHAT_IMAGES_DIR)
        if img_full:
            with open(img_full, "rb") as imgf:
                msg_entry["images"] = [base64.b64encode(imgf.read()).decode("utf-8")]
        ollama_messages.append(msg_entry)
    
    # Current user message (with image if attached)
    current_msg = {"role": "user", "content": request.prompt}
    # Small models drift back to the language of the personality text: remind them on the turn itself
    # (sent to the model only, the stored message stays as typed)
    if prompt_lang != lan_lang and prompt_lang in LANG_NAMES:
        current_msg["content"] += f"\n\n(Reply in {LANG_NAMES[prompt_lang]}.)"
    img_full = chat_image_file(image_path, conv.id, CHAT_IMAGES_DIR)
    if img_full:
        with open(img_full, "rb") as imgf:
            current_msg["images"] = [base64.b64encode(imgf.read()).decode("utf-8")]
    ollama_messages.append(current_msg)
    
    # ── Enqueue into AI Queue (G-52) ──
    from ..ia_queue import queue_manager, QueueEntry
    from ..ia_tools import chat_tools

    tool_calling_mode = ia_cfg.get("tool_calling_mode", "stream_intercept")
    enabled_tools = chat_tools(ia_cfg, bool(user.is_admin))

    # The same size as every other call (get_effective_config keeps it at MIN_CONTEXT_WINDOW or more, enough for
    # the tool definitions): a different size would make Ollama reload the model
    num_ctx = ia_cfg.get('context_window') or MIN_CONTEXT_WINDOW

    req_data = {
        "model": model_to_use,
        "messages": ollama_messages,
        "stream": True,
        "options": {
            "temperature": ia_cfg.get('temperature', 0.2),
            "num_ctx": num_ctx
        },
        "tools": enabled_tools,
        **no_think(ollama_host, ia_cfg.get("think_chat", True)),
    }
    queue_entry = QueueEntry(
        priority=0 if user.is_admin else 10,
        created_at=time.time(),
        user_id=user.id,
        username=user.username,
        conversation_id=request.conversation_id,
        task_type="chat",
        payload={
            "ollama_host": ollama_host,
            "req_data": req_data,
            "conversation_id": request.conversation_id,
            "raw_request": raw_request,
            "model_info": {"model": model_to_use, "instance": instance.get('label', 'Default') if instance else 'Default'},
            "tool_calling_mode": tool_calling_mode,
            # Chosen by the player for this conversation: another server may only take over with this model
            "model_fixed": bool(conv.model),
        }
    )
    queue_entry, position = await queue_manager.enqueue(queue_entry)

    async def event_generator():
        _active_requests[ollama_host] = _active_requests.get(ollama_host, 0) + 1
        try:
            avg_dur = queue_manager._instance_avg_durations.get(ollama_host, queue_manager._avg_duration)
            # Yield model info immediately so frontend knows who we are querying
            yield f"data: {json.dumps({'model_info': {'model': model_to_use, 'instance': instance.get('label', 'Default') if instance else 'Default'}, 'avg_duration': round(avg_dur, 1), 'user_message_id': user_msg_id})}\n\n"
            # ── Phase 1: Queue wait (send position updates via SSE) ──
            if position > 0:
                yield f"data: {json.dumps({'queued': True, 'position': position, 'estimated_wait': round(position * avg_dur), 'avg_duration': round(avg_dur, 1)})}\n\n"
                # Wait for worker to pick us up, sending position updates
                while not queue_entry.processing_event.is_set():
                    try:
                        await asyncio.wait_for(queue_entry.processing_event.wait(), timeout=3.0)
                    except asyncio.TimeoutError:
                        if queue_entry.cancelled:
                            yield f"data: {json.dumps({'text': '❌ Requête annulée.', 'done': True})}\n\n"
                            return
                        if await raw_request.is_disconnected():
                            await queue_manager.cancel(queue_entry.id)
                            return
                        # Send updated position
                        new_pos = queue_manager._get_position(queue_entry.id)
                        if new_pos > 0:
                            yield f"data: {json.dumps({'position': new_pos, 'estimated_wait': round(new_pos * avg_dur), 'avg_duration': round(avg_dur, 1)})}\n\n"
                yield f"data: {json.dumps({'processing': True})}\n\n"

            # ── Phase 2: Stream tokens from worker ──
            full_response = ""
            while True:
                try:
                    chunk = await asyncio.wait_for(queue_entry.result_stream.get(), timeout=300.0)
                except asyncio.TimeoutError:
                    yield f"data: {json.dumps({'text': '⏱️ Timeout de génération.', 'done': True, 'error': True})}\n\n"
                    break

                if chunk.get("cancelled"):
                    yield f"data: {json.dumps({'text': '❌ Requête annulée.', 'done': True})}\n\n"
                    break

                if chunk.get("status"):
                    yield f"data: {json.dumps(chunk)}\n\n"
                    continue

                if chunk.get("text") and not chunk.get("done"):
                    full_response += chunk["text"]
                    yield f"data: {json.dumps({'text': chunk['text']})}\n\n"

                if chunk.get("done"):
                    if chunk.get("error"):
                        error_text = chunk.get("text", "Erreur IA inconnue")
                        if error_text:
                            full_response += error_text
                        failure = {'text': error_text, 'done': True, 'error': True}
                        if chunk.get("code"):
                            failure.update(code=chunk["code"], model=chunk.get("model"))
                        yield f"data: {json.dumps(failure)}\n\n"
                        break

                    # Worker finished — compute tokens + auto-title
                    worker_response = chunk.get("full_response", full_response)
                    if not worker_response:
                        worker_response = full_response

                    meta_val = chunk.get("meta") or {
                        "model_info": {"model": model_to_use, "instance": instance.get('label', 'Default') if instance else 'Default'},
                        "used_tools": chunk.get("meta", {}).get("used_tools", [])
                    }
                    with database.SessionLocal() as s:
                        # Only save if the worker hasn't already persisted the message
                        if not chunk.get("saved_by_worker"):
                            ai_msg = models.ChatMessage(
                                conversation_id=request.conversation_id, 
                                role="bot", 
                                content=worker_response,
                                meta=meta_val
                            )
                            s.add(ai_msg)
                            s.commit()
                        # Notify admin monitoring panel that AI response is ready (bot role = not new unread for admin)
                        await ws_manager.broadcast({"type": "chat_updated", "conversation_id": request.conversation_id, "user_id": conv.user_id, "role": "bot"})
                        # Compute updated token estimate for frontend
                        conv_obj = s.query(models.Conversation).filter(models.Conversation.id == request.conversation_id).first()
                        post_msgs = s.query(models.ChatMessage).filter(
                            models.ChatMessage.conversation_id == request.conversation_id
                        )
                        if conv_obj and conv_obj.compressed_at:
                            post_msgs = post_msgs.filter(models.ChatMessage.timestamp >= conv_obj.compressed_at)
                        post_msgs = post_msgs.all()
                        ctx_chars = len(conv_obj.compressed_context or "") if conv_obj else 0
                        est_tokens = int((sum(len(m.content) for m in post_msgs) + ctx_chars) / 3.5) + 1300  # +system overhead
                        
                        # ── Auto-title: queue task (G-50) ──
                        if conv_obj and not conv_obj.title_generation_attempted and _is_default_title(conv_obj.title):
                            # Mark as attempted so we never enqueue redundant generations
                            conv_obj.title_generation_attempted = True
                            s.commit()
                            
                            # Collect up to 3 exchanges (user + bot pairs) for richer context
                            first_msgs = s.query(models.ChatMessage).filter(
                                models.ChatMessage.conversation_id == request.conversation_id,
                                models.ChatMessage.role.in_(["user", "bot"])
                            ).order_by(models.ChatMessage.timestamp.asc()).limit(6).all()
                            if first_msgs:
                                # Build excerpt for the prompt
                                excerpt_parts = []
                                for m in first_msgs:
                                    prefix = "User" if m.role == "user" else "Assistant"
                                    excerpt_parts.append(f"{prefix}: {m.content[:300]}")
                                _excerpt = "\n".join(excerpt_parts[:6])
                                
                                # Enqueue the task
                                from ..ia_queue import QueueEntry
                                import time
                                entry = QueueEntry(
                                    priority=20,          # background priority (doesn't block player queries)
                                    created_at=time.time(),
                                    user_id=0,            # system task (no 1-per-user limit)
                                    username="system:autotitle",
                                    conversation_id=request.conversation_id,
                                    task_type="auto_title",
                                    payload={
                                        "ollama_host": ollama_host,
                                        "model": model_to_use,
                                        "excerpt": _excerpt,
                                        "conversation_id": request.conversation_id,
                                        "user_id": conv_obj.user_id,
                                        "num_ctx": num_ctx,
                                    }
                                )
                                await queue_manager.enqueue(entry)
                        
                    done_payload = {'done': True, 'estimated_tokens': est_tokens, 'meta': meta_val}
                    yield f"data: {json.dumps(done_payload)}\n\n"
                    break
        except Exception as stream_err:
            error_msg = f"Erreur IA ({type(stream_err).__name__}): {str(stream_err)[:200]}"
            yield f"data: {json.dumps({'text': error_msg, 'done': True, 'error': True})}\n\n"
        finally:
            _active_requests[ollama_host] = max(0, _active_requests.get(ollama_host, 1) - 1)
            
    return StreamingResponse(event_generator(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

# ── Queue status endpoints (G-52) ────────────────────────────────────────────
@router.get("/queue/status")
async def queue_status(user: models.User = Depends(auth.get_current_user)):
    """Get the current user's position in the AI queue."""
    from ..ia_queue import queue_manager
    info = queue_manager.get_user_position(user.id)
    if not info:
        return {"queued": False}
    return {"queued": True, **info}

@router.get("/queue/admin")
async def queue_admin(admin: models.User = Depends(auth.get_current_admin)):
    """Full queue status for admin dashboard."""
    from ..ia_queue import queue_manager
    return queue_manager.get_full_status()

@router.delete("/queue/{entry_id}")
async def queue_cancel(entry_id: str, user: models.User = Depends(auth.get_current_user)):
    """Cancel a queued request. Players can cancel their own; admins can cancel any."""
    from ..ia_queue import queue_manager
    # Check ownership (unless admin)
    entry = queue_manager._pending.get(entry_id)
    if entry and not user.is_admin and entry.user_id != user.id:
        raise HTTPException(403, "Vous ne pouvez annuler que vos propres requêtes.")
    ok = await queue_manager.cancel(entry_id)
    if not ok:
        raise HTTPException(404, "Entrée non trouvée dans la file.")
    return {"status": "cancelled"}

@router.delete("/queue/user/cancel")
async def queue_cancel_own(user: models.User = Depends(auth.get_current_user)):
    """Cancel the current user's pending queue entry."""
    from ..ia_queue import queue_manager
    ok = await queue_manager.cancel_by_user(user.id)
    return {"status": "cancelled" if ok else "not_found"}

# NOTE: Legacy /auto-title/{conv_id} endpoint removed — title generation is now
# handled exclusively via IAQueueManager._process_auto_title (enqueued from /stream).


# ── Admin conversation monitoring endpoints ──────────────────────────────────
@router.get("/admin/conversations")
async def admin_list_conversations(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """List ALL conversations across all users (admin only)."""
    convs = db.query(models.Conversation).all()
    results = []
    for c in convs:
        user = db.query(models.User).filter(models.User.id == c.user_id).first()
        
        # Get the last message in this conversation
        last_msg = db.query(models.ChatMessage).filter(
            models.ChatMessage.conversation_id == c.id
        ).order_by(models.ChatMessage.timestamp.desc()).first()
        
        msg_count = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == c.id).count()
        
        last_message_at = last_msg.timestamp if last_msg else c.created_at
        last_message_role = last_msg.role if last_msg else None
        last_message_preview = last_msg.content[:60] + "..." if last_msg and len(last_msg.content) > 60 else (last_msg.content if last_msg else None)
        
        unread_count = db.query(models.ChatMessage).filter(
            models.ChatMessage.conversation_id == c.id,
            models.ChatMessage.id > (c.admin_last_read_message_id or 0),
            models.ChatMessage.role == "user"
        ).count()
        
        results.append({
            "id": c.id,
            "title": c.title,
            "user_id": c.user_id,
            "username": user.username if user else "?",
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "message_count": msg_count,
            "admin_override": c.admin_override or False,
            "last_message_at": last_message_at.isoformat() if last_message_at else None,
            "last_message_role": last_message_role,
            "last_message_preview": last_message_preview,
            "has_new_messages": unread_count > 0,
            "unread_count": unread_count,
            "is_online": user.is_online if user else False
        })
        
    # Sort by last message time descending (recent first)
    results.sort(key=lambda x: x["last_message_at"] or "", reverse=True)
    return results

@router.get("/admin/conversations/{conv_id}/messages")
async def admin_get_messages(conv_id: int, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Read all messages of any conversation (admin only)."""
    conv = db.query(models.Conversation).filter(models.Conversation.id == conv_id).first()
    if not conv:
        raise HTTPException(404)
    messages = db.query(models.ChatMessage).filter(
        models.ChatMessage.conversation_id == conv_id
    ).order_by(models.ChatMessage.timestamp.asc()).all()
    
    old_last_read = conv.admin_last_read_message_id or 0
    if messages:
        conv.admin_last_read_message_id = messages[-1].id
        db.commit()
        
    user = db.query(models.User).filter(models.User.id == conv.user_id).first()
    return {
        "conversation": {
            "id": conv.id,
            "title": conv.title,
            "username": user.username if user else "?",
            "admin_override": conv.admin_override or False
        },
        "last_read_message_id": old_last_read,
        "messages": [
            {"id": m.id, "role": m.role, "content": m.content, "image_path": m.image_path, "timestamp": m.timestamp.isoformat(), "meta": m.meta}
            for m in messages
        ]
    }

class AdminInterveneRequest(BaseModel):
    content: str
    image_path: Optional[str] = None

@router.post("/admin/conversations/{conv_id}/intervene")
async def admin_intervene(conv_id: int, body: AdminInterveneRequest, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Inject an admin message into a player's conversation."""
    conv = db.query(models.Conversation).filter(models.Conversation.id == conv_id).first()
    if not conv:
        raise HTTPException(404)
    # Save as role 'admin' with the admin's username in the content prefix
    msg = models.ChatMessage(
        conversation_id=conv_id,
        role="admin",
        content=f"[{admin.username}] {body.content}",
        image_path=checked_image_path(body.image_path, conv_id, CHAT_IMAGES_DIR)
    )
    db.add(msg)
    # Auto-enable admin override
    conv.admin_override = True
    db.commit()
    # Broadcast to all connected clients so user sees it in real-time
    await send_to_owner_and_admins(db, ws_manager, conv.user_id, {
        "type": "admin_message",
        "conversation_id": conv_id,
        "user_id": conv.user_id,
        "admin_name": admin.username,
        "content": body.content,
        "message_id": msg.id
    })
    # Create notification for the user ONLY if they are not actively looking at the conversation
    is_active = False
    if conv.user_id in active_chats:
        act_conv, act_time = active_chats[conv.user_id]
        if act_conv == conv_id and (time.time() - act_time < 8.0):
            is_active = True

    if not is_active:
        from .notifications import notify_user, localized_text
        title, text, meta = localized_text(db, "notif_admin_reply_title", params={"admin": admin.username},
                                           icon="🛡️", body=body.content[:200])
        await notify_user(
            db=db,
            user_id=conv.user_id,
            category="ai_reply",
            title=title,
            body=text,
            link="/dashboard/ai",
            data={"conversation_id": conv_id, **meta}
        )
    return {"status": "ok", "message_id": msg.id}

class OverrideRequest(BaseModel):
    admin_override: bool

@router.put("/admin/conversations/{conv_id}/override")
async def admin_toggle_override(conv_id: int, body: OverrideRequest, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Toggle admin_override flag on a conversation."""
    conv = db.query(models.Conversation).filter(models.Conversation.id == conv_id).first()
    if not conv:
        raise HTTPException(404)
    conv.admin_override = body.admin_override
    db.commit()
    await ws_manager.broadcast({
        "type": "admin_override_updated",
        "conversation_id": conv.id,
        "user_id": conv.user_id,
        "admin_override": conv.admin_override
    })
    return {"status": "ok", "admin_override": conv.admin_override}


class UploadDocumentRequest(BaseModel):
    content: str
    metadata: dict = {}

@router.post("/upload-document")
async def upload_document(req: UploadDocumentRequest, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    instance = await pick_instance(db)
    host = instance["url"] if instance else get_effective_config(db).get('ollama_host', 'http://localhost:11434')
    doc = models.KnowledgeBase(content=req.content, metadata_json=req.metadata)
    num_chunks = await index_entry(doc, host)
    embedding = doc.embedding_json
    db.add(doc)
    db.commit()
    db.refresh(doc)
    await ws_manager.broadcast({"type": "knowledge_updated"})
    result = {"status": "uploaded", "id": doc.id, "content_length": len(req.content), "chunks": num_chunks}
    if not embedding:
        result["has_embedding"] = False
    else:
        result["has_embedding"] = True
    return result

@router.get("/knowledge")
async def list_knowledge(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """List all RAG knowledge base entries (without full embedding data for performance)."""
    docs = db.query(models.KnowledgeBase).all()
    return [{
        "id": d.id,
        "content": d.content[:200] + ("…" if len(d.content) > 200 else ""),
        "content_length": len(d.content),
        "has_embedding": d.embedding_json is not None and len(d.embedding_json or "") > 10,
        "metadata": d.metadata_json
    } for d in docs]

@router.get("/knowledge/status")
async def get_knowledge_status(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Meaning search available or not (embedding model), and how many entries need re-indexing."""
    instance = await pick_instance(db)
    return await knowledge_status(db, models, instance["url"] if instance else "", get_effective_config(db))

@router.post("/knowledge/reindex")
async def reindex_knowledge(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Re-compute every entry's embedding with the current model (after a model change)."""
    instance = await pick_instance(db)
    if not instance and not ia_builtin_embed.is_installed():
        raise HTTPException(503, "Aucune instance IA configurée")
    result = await reindex_all(db, models, instance["url"] if instance else "")
    await ws_manager.broadcast({"type": "knowledge_updated"})
    return result

@router.get("/knowledge/builtin")
async def builtin_model_state(admin: models.User = Depends(auth.get_current_admin)):
    """Built-in embedding model: installed or not, download progress (polled while downloading)."""
    return ia_builtin_embed.install_state()

_builtin_install_task = None  # keeps the running task alive

@router.post("/knowledge/builtin/install")
async def install_builtin_model(admin: models.User = Depends(auth.get_current_admin)):
    """Download the built-in embedding model in the background, then index the entries with it."""
    global _builtin_install_task

    async def run():
        if not await ia_builtin_embed.install():
            return
        with database.SessionLocal() as db:
            await reindex_all(db, models, "")
        await ws_manager.broadcast({"type": "knowledge_updated"})

    state = ia_builtin_embed.install_state()
    if not state["installed"] and not state["downloading"]:
        _builtin_install_task = asyncio.create_task(run())
    return ia_builtin_embed.install_state()

@router.delete("/knowledge/{doc_id}")
async def delete_knowledge(doc_id: int, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Delete a knowledge base entry."""
    doc = db.query(models.KnowledgeBase).filter(models.KnowledgeBase.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    db.delete(doc)
    db.commit()
    await ws_manager.broadcast({"type": "knowledge_updated"})
    return {"status": "deleted", "id": doc_id}

@router.get("/knowledge/{doc_id}")
async def get_knowledge_doc(doc_id: int, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Get full content of a knowledge base entry."""
    doc = db.query(models.KnowledgeBase).filter(models.KnowledgeBase.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": doc.id,
        "content": doc.content,
        "content_length": len(doc.content),
        "has_embedding": doc.embedding_json is not None and len(doc.embedding_json or "") > 10,
        "metadata": doc.metadata_json
    }

class UpdateDocumentRequest(BaseModel):
    content: str
    metadata: dict = {}

@router.put("/knowledge/{doc_id}")
async def update_knowledge_doc(doc_id: int, req: UpdateDocumentRequest, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Update a knowledge base entry: replace content and re-vectorize."""
    doc = db.query(models.KnowledgeBase).filter(models.KnowledgeBase.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    instance = await pick_instance(db)
    host = instance["url"] if instance else get_effective_config(db).get('ollama_host', 'http://localhost:11434')
    doc.content = req.content
    doc.metadata_json = req.metadata if req.metadata else doc.metadata_json
    num_chunks = await index_entry(doc, host)
    embedding = doc.embedding_json
    db.commit()
    await ws_manager.broadcast({"type": "knowledge_updated"})
    
    result = {"status": "updated", "id": doc.id, "content_length": len(req.content), "chunks": num_chunks}
    if not embedding:
        result["has_embedding"] = False
    else:
        result["has_embedding"] = True
    return result

@router.delete("/admin/nuke-images")
async def admin_nuke_images(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Purge ALL chat images from the server."""
    if os.path.isdir(CHAT_IMAGES_DIR):
        shutil.rmtree(CHAT_IMAGES_DIR, ignore_errors=True)
    os.makedirs(CHAT_IMAGES_DIR, exist_ok=True)
    # The folder also held private, team and public chat images: their upload folders must exist again
    for sub in ("players", "public"):
        os.makedirs(os.path.join(CHAT_IMAGES_DIR, sub), exist_ok=True)
    # Clear image_path references in DB (AI, private, team and public messages)
    for model in (models.ChatMessage, models.PrivateMessage, models.GroupMessage, models.PublicChatMessage):
        db.query(model).filter(model.image_path != None).update({"image_path": None}, synchronize_session=False)
    db.commit()
    return {"status": "ok", "message": "Toutes les images ont été supprimées."}

@router.post("/client-tool-response/{call_id}")
async def client_tool_response(call_id: str, payload: dict):
    from ..ia_tools import pending_client_calls
    if call_id not in pending_client_calls:
        raise HTTPException(404, "Identifiant d'appel non trouvé ou expiré.")
    
    event, _ = pending_client_calls[call_id]
    pending_client_calls[call_id] = (event, payload)
    event.set()
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Admin Call Requests endpoints
# ---------------------------------------------------------------------------

class ManualCallAdminRequest(BaseModel):
    reason: str
    question: str
    conversation_id: Optional[int] = None

@router.get("/call-admin/check-cooldown")
async def check_call_admin_cooldown(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Vérifie si l'utilisateur a le droit d'appeler l'admin ou s'il subit un cooldown/anti-spam."""
    import datetime as dt
    ia_cfg = get_effective_config(db)
    
    if not ia_cfg.get("call_admin_button_enabled", True):
        return {"allowed": False, "error_code": "disabled", "params": {}}

    cooldown_min = int(ia_cfg.get("call_admin_cooldown_minutes", 30))
    daily_limit = int(ia_cfg.get("call_admin_daily_limit", 3))
    global_hourly_limit = int(ia_cfg.get("call_admin_global_hourly_limit", 15))

    now = utcnow()

    # Cooldown par utilisateur
    cutoff_cooldown = now - dt.timedelta(minutes=cooldown_min)
    recent = db.query(models.AdminCallRequest).filter(
        models.AdminCallRequest.user_id == user.id,
        models.AdminCallRequest.created_at >= cutoff_cooldown
    ).first()
    if recent:
        minutes_left = cooldown_min - int((now - recent.created_at).total_seconds() / 60)
        return {"allowed": False, "error_code": "cooldown", "params": {"minutes_left": max(1, minutes_left)}}

    # Limite journalière par utilisateur
    cutoff_day = now - dt.timedelta(hours=24)
    daily_count = db.query(models.AdminCallRequest).filter(
        models.AdminCallRequest.user_id == user.id,
        models.AdminCallRequest.created_at >= cutoff_day
    ).count()
    if daily_count >= daily_limit:
        return {"allowed": False, "error_code": "daily_limit", "params": {"limit": daily_limit}}

    # Limite globale horaire
    cutoff_hour = now - dt.timedelta(hours=1)
    global_count = db.query(models.AdminCallRequest).filter(
        models.AdminCallRequest.created_at >= cutoff_hour
    ).count()
    if global_count >= global_hourly_limit:
        return {"allowed": False, "error_code": "global_limit", "params": {}}

    return {"allowed": True}


@router.post("/call-admin")
async def manual_call_admin(req: ManualCallAdminRequest, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Déclenchement manuel du bouton 'Appeler un Admin' côté joueur."""
    from ..ia_tools import _tool_call_admin
    ia_cfg = get_effective_config(db)
    if not ia_cfg.get("call_admin_button_enabled", True):
        raise HTTPException(400, "Le bouton manuel d'appel admin est désactivé par l'administrateur.")

    result_json = await _tool_call_admin(
        db, models,
        {"reason": req.reason, "question": req.question},
        user_id=user.id,
        conversation_id=req.conversation_id or 0,
        bypass_enabled_check=True
    )
    import json as _json
    result = _json.loads(result_json)
    if result.get("error"):
        raise HTTPException(
            status_code=429,
            detail={
                "message": result["error"],
                "error_code": result.get("error_code", "cooldown"),
                "params": result.get("params", {})
            }
        )
    return result

@router.get("/admin-calls")
async def list_admin_calls(status: Optional[str] = "pending", db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Liste des appels admin (admin seulement)."""
    if not user.is_admin:
        raise HTTPException(403)
    query = db.query(models.AdminCallRequest)
    if status:
        query = query.filter(models.AdminCallRequest.status == status)
    calls = query.order_by(models.AdminCallRequest.created_at.desc()).all()
    result = []
    for c in calls:
        caller = db.query(models.User).filter(models.User.id == c.user_id).first()
        # Calls made outside a conversation point to the player's latest one
        conv_id = c.conversation_id
        if not conv_id:
            latest = db.query(models.Conversation.id).filter(models.Conversation.user_id == c.user_id).order_by(models.Conversation.id.desc()).first()
            conv_id = latest[0] if latest else None
        result.append({
            "id": c.id, "username": caller.username if caller else f"#{c.user_id}",
            "reason": c.reason, "question": c.question, "source": c.source,
            "status": c.status, "created_at": c.created_at.isoformat(),
            "conversation_id": conv_id, "resolution_note": c.resolution_note,
            "user_id": c.user_id
        })
    return result

@router.put("/admin-calls/{call_id}/resolve")
async def resolve_admin_call(call_id: int, payload: dict, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    if not user.is_admin:
        raise HTTPException(403)
    call = db.query(models.AdminCallRequest).filter(models.AdminCallRequest.id == call_id).first()
    if not call:
        raise HTTPException(404)
    call.status = "resolved"
    call.resolved_by = user.id
    call.resolved_at = utcnow()
    call.resolution_note = payload.get("note", "")
    db.commit()
    await ws_manager.broadcast({"type": "admin_calls_updated"})
    return {"status": "ok"}

@router.put("/admin-calls/{call_id}/dismiss")
async def dismiss_admin_call(call_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    if not user.is_admin:
        raise HTTPException(403)
    call = db.query(models.AdminCallRequest).filter(models.AdminCallRequest.id == call_id).first()
    if not call:
        raise HTTPException(404)
    call.status = "dismissed"
    call.resolved_by = user.id
    call.resolved_at = utcnow()
    db.commit()
    await ws_manager.broadcast({"type": "admin_calls_updated"})
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# RAG Suggestions endpoints
# ---------------------------------------------------------------------------

@router.get("/rag-suggestions")
async def list_rag_suggestions(status: Optional[str] = "pending", db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Liste des suggestions RAG (admin seulement)."""
    if not user.is_admin:
        raise HTTPException(403)
    query = db.query(models.RagSuggestion)
    if status:
        query = query.filter(models.RagSuggestion.status == status)
    suggestions = query.order_by(models.RagSuggestion.created_at.desc()).all()
    result = []
    for s in suggestions:
        submitter = db.query(models.User).filter(models.User.id == s.user_id).first()
        result.append({
            "id": s.id, "username": submitter.username if submitter else f"#{s.user_id}",
            "question": s.question, "context": s.context, "category": s.category,
            "status": s.status, "created_at": s.created_at.isoformat(),
            "conversation_id": s.conversation_id, "approved_content": s.approved_content
        })
    return result

@router.put("/rag-suggestions/{suggestion_id}/approve")
async def approve_rag_suggestion(suggestion_id: int, payload: dict, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Approuver une suggestion RAG et l'injecter dans la base de connaissances."""
    if not user.is_admin:
        raise HTTPException(403)
    suggestion = db.query(models.RagSuggestion).filter(models.RagSuggestion.id == suggestion_id).first()
    if not suggestion:
        raise HTTPException(404)
    answer = payload.get("answer", "").strip()
    if not answer:
        raise HTTPException(400, "La réponse admin est requise pour approuver une suggestion.")

    # Injection dans la base RAG : format Q&R
    content = f"Q: {suggestion.question}\nR: {answer}"
    meta = {"category": suggestion.category or "general", "source": "rag_suggestion", "suggestion_id": suggestion_id}
    
    # Embed and store in KnowledgeBase (kept for the keyword search if the embedding model is down)
    instance = await pick_instance(db)
    host = instance["url"] if instance else get_effective_config(db).get('ollama_host', 'http://localhost:11434')
    kb_entry = models.KnowledgeBase(content=content, metadata_json=meta)
    await index_entry(kb_entry, host)
    db.add(kb_entry)

    suggestion.status = "approved"
    suggestion.approved_by = user.id
    suggestion.approved_at = utcnow()
    suggestion.approved_content = answer
    db.commit()
    await ws_manager.broadcast({"type": "rag_suggestions_updated"})
    await ws_manager.broadcast({"type": "knowledge_updated"})
    return {"status": "ok", "message": "Suggestion approuvée et injectée dans la base RAG."}

@router.put("/rag-suggestions/{suggestion_id}/reject")
async def reject_rag_suggestion(suggestion_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    if not user.is_admin:
        raise HTTPException(403)
    suggestion = db.query(models.RagSuggestion).filter(models.RagSuggestion.id == suggestion_id).first()
    if not suggestion:
        raise HTTPException(404)
    suggestion.status = "rejected"
    suggestion.approved_by = user.id
    suggestion.approved_at = utcnow()
    db.commit()
    await ws_manager.broadcast({"type": "rag_suggestions_updated"})
    return {"status": "ok"}
