from fastapi import APIRouter, Depends, HTTPException, UploadFile, Request
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from .. import models, schemas, auth, database
from ..websockets import manager
from .tournament_notify import _notify_match_ready
from .tournament_ai_messages import _build_closing_prompt, _generate_tournament_notifications
from ..tournament_engine import Duel, RoundRobin, FFA, MatchId, split_sizes
from .tournament_score_rules import check_score, merge_scores
import asyncio
import json
import httpx

async def _hidden_tournament_guard(
    request: Request,
    db: Session = Depends(database.get_db),
    user: Optional[models.User] = Depends(auth.get_optional_user),
):
    """A hidden tournament does not exist for anybody but the administrators."""
    tid = request.path_params.get("tournament_id")
    if tid is None:
        return
    row = db.query(models.Tournament.is_hidden).filter(models.Tournament.id == tid).first()
    if row and row[0] and not (user and user.is_admin):
        raise HTTPException(status_code=404, detail="Tournament not found")


router = APIRouter(prefix="/tournaments", tags=["Tournaments"], dependencies=[Depends(_hidden_tournament_guard)])


# --- Helper: persistent upload directory for game images ---
def _get_game_images_dir() -> str:
    """Return the persistent directory for game cover images (inside /app/data)."""
    import os
    data_dir = os.path.dirname(os.getenv("DATABASE_PATH", "/app/data/alanbix.db"))
    upload_dir = os.path.join(data_dir, "game_images")
    os.makedirs(upload_dir, exist_ok=True)
    return upload_dir

# --- Helper: download external images locally ---
def _localize_image_url(url: str) -> str:
    """If url is external (http), download it to the persistent data volume and return local path."""
    if not url or not url.startswith(("http://", "https://")):
        return url  # already local
    import os, uuid, httpx
    upload_dir = _get_game_images_dir()
    try:
        resp = httpx.get(url, timeout=10.0, follow_redirects=True)
        if resp.status_code != 200:
            return url  # keep external if download fails
        ct = resp.headers.get("content-type", "")
        ext = "png"
        if "jpeg" in ct or "jpg" in ct:
            ext = "jpg"
        elif "webp" in ct:
            ext = "webp"
        elif "gif" in ct:
            ext = "gif"
        filename = f"{uuid.uuid4().hex[:12]}.{ext}"
        filepath = os.path.join(upload_dir, filename)
        with open(filepath, "wb") as f:
            f.write(resp.content)
        return f"/data/game_images/{filename}"
    except Exception:
        return url  # keep external on error

# --- GAMES ---

@router.get("/games", response_model=List[schemas.Game])
def list_games(db: Session = Depends(database.get_db)):
    """Public endpoint — no auth required."""
    return db.query(models.Game).all()

@router.post("/games", response_model=schemas.Game)
async def create_game(game: schemas.GameCreate, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    data = game.model_dump()
    if data.get("image_url"):
        data["image_url"] = _localize_image_url(data["image_url"])
    db_game = models.Game(**data)
    db.add(db_game)
    db.commit()
    db.refresh(db_game)
    await manager.broadcast({"type": "games_updated"})
    return db_game

@router.put("/games/{game_id}", response_model=schemas.Game)
async def update_game(game_id: int, game_update: schemas.GameUpdate, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    db_game = db.query(models.Game).filter(models.Game.id == game_id).first()
    if not db_game:
        raise HTTPException(status_code=404, detail="Game not found")
    
    update_data = game_update.model_dump(exclude_unset=True)
    if "image_url" in update_data and update_data["image_url"]:
        update_data["image_url"] = _localize_image_url(update_data["image_url"])
    for key, value in update_data.items():
        setattr(db_game, key, value)
        
    db.commit()
    db.refresh(db_game)
    await manager.broadcast({"type": "games_updated"})
    return db_game

@router.delete("/games/{game_id}")
async def delete_game(game_id: int, force: bool = False, unlink: bool = False, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    game = db.query(models.Game).filter(models.Game.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
        
    linked_tournaments = db.query(models.Tournament).filter(models.Tournament.game_id == game_id).all()
    if linked_tournaments and not force and not unlink:
        raise HTTPException(
            status_code=409, 
            detail=f"Ce jeu est lié à {len(linked_tournaments)} tournoi(s). Veuillez confirmer la suppression ou délier les tournois.", 
            headers={"X-Affected-Tournaments": str(len(linked_tournaments))}
        )
        
    if unlink:
        for t in linked_tournaments:
            t.game_id = None
        db.commit()
    elif force and linked_tournaments:
        for t in linked_tournaments:
            db.query(models.MatchReport).filter(models.MatchReport.tournament_id == t.id).delete(synchronize_session=False)
            db.query(models.Conflict).filter(models.Conflict.tournament_id == t.id).delete(synchronize_session=False)
            db.delete(t)
        db.commit()
        
    db.delete(game)
    db.commit()
    await manager.broadcast({"type": "games_updated"})
    await manager.broadcast({"type": "tournaments_updated"})
    return {"status": "deleted"}

@router.post("/games/localize-images")
async def localize_all_images(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Download all external game images to local storage."""
    games = db.query(models.Game).all()
    count = 0
    for g in games:
        if g.image_url and g.image_url.startswith(("http://", "https://")):
            new_url = _localize_image_url(g.image_url)
            if new_url != g.image_url:
                g.image_url = new_url
                count += 1
    db.commit()
    if count > 0:
        await manager.broadcast({"type": "games_updated"})
    return {"status": "ok", "localized": count}

@router.post("/games/upload-image")
async def upload_game_image(
    file: UploadFile,
    admin: models.User = Depends(auth.get_current_admin)
):
    """Upload a game cover image to persistent data volume."""
    import os, uuid
    upload_dir = _get_game_images_dir()
    
    ext = file.filename.rsplit(".", 1)[-1] if "." in file.filename else "png"
    filename = f"{uuid.uuid4().hex[:12]}.{ext}"
    filepath = os.path.join(upload_dir, filename)
    
    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)
    
    return {"url": f"/data/game_images/{filename}"}

@router.get("/games/search-covers")
async def search_game_covers(q: str, db: Session = Depends(database.get_db)):
    """Search game covers via self-hosted SearXNG image search."""
    import httpx
    searxng_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "searxng_url").first()
    searxng_url = searxng_cfg.value if (searxng_cfg and searxng_cfg.value) else "http://searxng:8080"
    
    if not searxng_url.strip():
        return {"results": [], "not_configured": True}
        
    searxng_url = searxng_url.rstrip("/")
    if not searxng_url.endswith("/search"):
        target_url = f"{searxng_url}/search"
    else:
        target_url = searxng_url

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                target_url,
                params={
                    "q": f"{q} game cover",
                    "format": "json",
                    "categories": "images",
                    "language": "en",
                },
                timeout=8.0
            )
            if resp.status_code != 200:
                return {"results": [], "unreachable": True}
            data = resp.json()
            seen = set()
            results = []
            for g in data.get("results", []):
                img = g.get("img_src", "")
                if not img or img in seen:
                    continue
                seen.add(img)
                results.append({
                    "name": g.get("title", ""),
                    "image": img,
                    "thumbnail": g.get("thumbnail_src", img),
                })
                if len(results) >= 12:
                    break
            return {"results": results}
    except:
        # SearXNG not installed or not answering: say so, the organiser then adds the cover by address or file
        return {"results": [], "unreachable": True}

# --- TOURNAMENTS ---

@router.get("", response_model=List[schemas.Tournament])
def list_tournaments(
    db: Session = Depends(database.get_db),
    user: Optional[models.User] = Depends(auth.get_optional_user),
):
    """Public endpoint — no auth required (for spectator mode). Hidden tournaments: admins only."""
    if user and user.is_admin:
        return db.query(models.Tournament).all()
    from ..visibility import visible_tournaments
    return visible_tournaments(db).all()

@router.post("", response_model=schemas.Tournament)
async def create_tournament(
    tournament: schemas.TournamentCreate, 
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    game = db.query(models.Game).filter(models.Game.id == tournament.game_id).first()
    # Fallback name to game name if empty
    if not tournament.name:
        tournament.name = game.name if game else f"Tournoi #{tournament.game_id}"
    if tournament.config is None:
        if game and game.default_config:
            tournament.config = game.default_config
    tournament.config = _without_conflicting_options(tournament.config)
            
    db_tournament = models.Tournament(**tournament.model_dump())
    db.add(db_tournament)
    db.commit()
    db.refresh(db_tournament)
    
    await manager.broadcast({"type": "tournament_created", "data": schemas.Tournament.model_validate(db_tournament).model_dump()})
    return db_tournament

@router.get("/{tournament_id}", response_model=schemas.Tournament)
def get_tournament(tournament_id: int, db: Session = Depends(database.get_db)):
    """Public endpoint — no auth required (for spectator mode)."""
    t = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")
    return t

@router.put("/{tournament_id}", response_model=schemas.Tournament)
async def update_tournament(
    tournament_id: int,
    tournament_update: schemas.TournamentUpdate,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    db_tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not db_tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
        
    update_data = tournament_update.model_dump(exclude_unset=True)
    new_status = update_data.get("status")
    if new_status and new_status != db_tournament.status and "CLOSED" in (new_status, db_tournament.status):
        # Closing hands out the points and reopening takes them back: only their own routes do that
        raise HTTPException(status_code=409, detail="Use the close or reopen button to change this status")

    # The edit dialog sends the whole config: keep what only the server writes
    if isinstance(update_data.get("config"), dict) and update_data.get("status") != "OPEN":
        old_cfg = db_tournament.config or {}
        for key in SERVER_OWNED_CONFIG_KEYS:
            if key in old_cfg:
                update_data["config"][key] = old_cfg[key]
        if old_cfg.get("stage") in ("groups", "knockout"):
            update_data["config"]["bracket_type"] = old_cfg.get("bracket_type")

    if not db_tournament.bracket or update_data.get("status") == "OPEN":
        if "config" in update_data:
            update_data["config"] = _without_conflicting_options(update_data["config"])

    # Once the bracket exists, the structure that produced it cannot change under it
    # (unless the same request resets the tournament to OPEN, which wipes the bracket).
    if db_tournament.bracket and update_data.get("status") != "OPEN" and isinstance(update_data.get("config"), dict):
        old_cfg = db_tournament.config or {}
        new_cfg = update_data["config"]
        defaults = {"bracket_type": "single_elim", "use_teams": False, "phases": "single",
                    "lower_score_is_better": False, "boolean_mode": False, "allow_draws": False, "meet_twice": False}
        structural = ("bracket_type", "use_teams", "phases", "lower_score_is_better", "boolean_mode",
                      "allow_draws", "meet_twice", "team_size", "group_size", "advancers_count", "ffa_group_size")
        for key in structural:
            if key not in new_cfg:
                continue
            # the qualifiers are only read when the knockout starts: they stay open during the groups
            if key == "advancers_count" and old_cfg.get("stage") == "groups":
                wanted = int(new_cfg[key] or 0)
                tables = _group_tables(db_tournament.bracket, old_cfg.get("lower_score_is_better", False))
                if wanted < 1 or sum(min(wanted, len(rows)) for rows in tables.values()) < 2:
                    raise HTTPException(status_code=400, detail="Il faut au moins 2 qualifiés en tout pour lancer la phase finale")
                continue
            if key in defaults:
                before = old_cfg.get(key, defaults[key])
            elif key in old_cfg:
                before = old_cfg[key]
            else:
                continue
            if new_cfg[key] != before:
                raise HTTPException(
                    status_code=409,
                    detail="Le tournoi a déjà démarré : sa structure ne peut plus être modifiée. Réinitialisez-le pour la changer."
                )

    if "game_id" in update_data:
        new_gid = update_data["game_id"]
        if new_gid is not None:
            game_exists = db.query(models.Game).filter(models.Game.id == new_gid).first()
            if not game_exists:
                raise HTTPException(status_code=404, detail="Jeu introuvable")
        db_tournament.game_id = new_gid

    for key, value in update_data.items():
        if key != "game_id":
            setattr(db_tournament, key, value)
    
    # Ensure JSON column mutations are detected by SQLAlchemy
    from sqlalchemy.orm.attributes import flag_modified
    for json_col in ("bracket", "config", "results"):
        if json_col in update_data:
            flag_modified(db_tournament, json_col)
    
    # If resetting to OPEN, also clear results
    if update_data.get("status") == "OPEN":
        cfg = dict(db_tournament.config or {})
        if cfg.get("ko_type"):
            cfg["bracket_type"] = cfg.pop("ko_type")
        cfg.pop("stage", None)
        cfg.pop("group_stage", None)
        db_tournament.config = cfg
        flag_modified(db_tournament, "config")
        db_tournament.bracket = None
        db_tournament.results = None
        flag_modified(db_tournament, "bracket")
        flag_modified(db_tournament, "results")
    
    healed = _heal_two_phase_config(dict(db_tournament.config or {}), db_tournament.bracket)
    if healed:
        fixed = dict(db_tournament.config or {})
        _heal_two_phase_config(fixed, db_tournament.bracket)
        db_tournament.config = fixed
        flag_modified(db_tournament, "config")
    db.commit()
    db.refresh(db_tournament)
    
    tournament_dict = schemas.Tournament.model_validate(db_tournament).model_dump()
    if not db_tournament.is_hidden:
        await manager.broadcast({"type": "tournament_updated", "data": tournament_dict, "tournament_id": tournament_id})
    await manager.broadcast({"type": "tournaments_updated"})
    return db_tournament

@router.delete("/{tournament_id}")
async def delete_tournament(tournament_id: int, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    t = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Tournament not found")
    db.delete(t)
    db.commit()
    await manager.broadcast({"type": "tournament_deleted", "tournament_id": tournament_id})
    return {"status": "deleted"}

class JoinRequest(BaseModel):
    user_id: Optional[int] = None

@router.post("/{tournament_id}/join")
async def join_tournament(
    tournament_id: int,
    body: JoinRequest = JoinRequest(),
    db: Session = Depends(database.get_db),
    user: models.User = Depends(auth.get_current_user)
):
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    
    # Admin force-add: use body.user_id if provided and caller is admin
    target_id = user.id
    if body.user_id and user.is_admin:
        target_id = body.user_id
    
    existing = db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament_id,
        models.TournamentParticipant.user_id == target_id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Already joined")
    if tournament.status != "OPEN":
        # the bracket is drawn: a late entrant would be in no match
        raise HTTPException(status_code=400, detail="Les inscriptions sont fermées : le tournoi a déjà été lancé.")

    participant = models.TournamentParticipant(tournament_id=tournament_id, user_id=target_id)
    db.add(participant)
    db.commit()
    await manager.broadcast({"type": "participant_joined", "tournament_id": tournament_id, "user_id": target_id})
    return {"status": "joined"}

@router.get("/{tournament_id}/participants")
def get_tournament_participants(
    tournament_id: int,
    db: Session = Depends(database.get_db)
):
    participants = db.query(models.TournamentParticipant).filter(models.TournamentParticipant.tournament_id == tournament_id).all()
    users = db.query(models.User).filter(models.User.id.in_([p.user_id for p in participants])).all()
    user_map = {u.id: {"username": u.username, "team_name": u.team_name, "avatar_url": u.avatar_url, "avatar_shape": u.avatar_shape} for u in users}
    
    return [
        {"id": p.id, "user_id": p.user_id, "username": user_map.get(p.user_id, {}).get("username", "Unknown"), "team_name": user_map.get(p.user_id, {}).get("team_name"), "avatar_url": user_map.get(p.user_id, {}).get("avatar_url"), "avatar_shape": user_map.get(p.user_id, {}).get("avatar_shape")} 
        for p in participants
    ]

@router.delete("/{tournament_id}/participants/{user_id}")
async def delete_tournament_participant(
    tournament_id: int,
    user_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    participant = db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament_id,
        models.TournamentParticipant.user_id == user_id
    ).first()
    if not participant:
        raise HTTPException(status_code=404, detail="Participant not found")
    
    db.delete(participant)
    
    # Also remove from any teams in this tournament
    teams = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == tournament_id).all()
    for t in teams:
        db.query(models.TournamentTeamMember).filter(
            models.TournamentTeamMember.team_id == t.id,
            models.TournamentTeamMember.user_id == user_id
        ).delete()
        
    db.commit()
    await manager.broadcast({"type": "participant_left", "tournament_id": tournament_id, "user_id": user_id})
    return {"status": "deleted"}

@router.post("/{tournament_id}/leave")
async def leave_tournament(
    tournament_id: int,
    db: Session = Depends(database.get_db),
    user: models.User = Depends(auth.get_current_user)
):
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if tournament.status != "OPEN":
        raise HTTPException(status_code=400, detail="Tournament must be OPEN to leave")
    
    participant = db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament_id,
        models.TournamentParticipant.user_id == user.id
    ).first()
    if not participant:
        raise HTTPException(status_code=404, detail="Not registered in this tournament")
    
    db.delete(participant)
    
    # Also remove from any teams in this tournament
    teams = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == tournament_id).all()
    for t in teams:
        db.query(models.TournamentTeamMember).filter(
            models.TournamentTeamMember.team_id == t.id,
            models.TournamentTeamMember.user_id == user.id
        ).delete()
        
    db.commit()
    await manager.broadcast({"type": "participant_left", "tournament_id": tournament_id, "user_id": user.id})
    return {"status": "left"}

@router.post("/{tournament_id}/join-all")
async def join_all_players(
    tournament_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    """Admin bulk-registers ALL users into the tournament."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if tournament.status != "OPEN":
        raise HTTPException(status_code=400, detail="Tournament must be OPEN")
    all_users = db.query(models.User).all()
    existing_ids = {p.user_id for p in db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament_id
    ).all()}
    added = 0
    for u in all_users:
        if u.id not in existing_ids:
            db.add(models.TournamentParticipant(tournament_id=tournament_id, user_id=u.id))
            added += 1
    db.commit()
    await manager.broadcast({"type": "participant_joined", "tournament_id": tournament_id})
    return {"status": "ok", "added": added}

@router.post("/{tournament_id}/leave-all")
async def leave_all_players(
    tournament_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    """Admin bulk-removes ALL participants from the tournament."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if tournament.status != "OPEN":
        raise HTTPException(status_code=400, detail="Tournament must be OPEN")
    count = db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament_id
    ).delete()
    # Also remove team memberships
    teams = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == tournament_id).all()
    for t in teams:
        db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id == t.id).delete()
    db.commit()
    await manager.broadcast({"type": "participant_left", "tournament_id": tournament_id})
    return {"status": "ok", "removed": count}

# --- Groups + knockout -------------------------------------------------------
# A "groups then knockout" tournament (config.phases == "double") runs in two stages
# on the same bracket list:
#   1. config.stage == "groups": round-robin matches, section id 100 + group number,
#      config.bracket_type is "round_robin" and config.ko_type remembers the knockout format.
#   2. config.stage == "knockout": the qualifiers are seeded into an elimination bracket
#      (sections 1 and 2) appended to the group matches, config.bracket_type becomes ko_type.
GROUP_SECTION_BASE = 100
# Keys written by the server while a groups + knockout tournament runs: an edit from the
# interface must never drop or change them.
SERVER_OWNED_CONFIG_KEYS = ("ko_type", "stage", "group_stage", "_team_map")


def _heal_two_phase_config(config, bracket):
    """Repair a groups + knockout config whose server-owned keys were lost (older edit dialogs
    overwrote them). Returns True when the config was changed."""
    if not isinstance(config, dict) or config.get("phases") != "double" or config.get("stage"):
        return False
    if not any(m["id"]["s"] >= GROUP_SECTION_BASE for m in (bracket or [])):
        return False
    knockout = [m for m in bracket if m["id"]["s"] < GROUP_SECTION_BASE]
    ko_type = config.get("ko_type")
    if not ko_type:
        ko_type = "double_elim" if any(m["id"]["s"] == 2 for m in knockout) else (
            config.get("bracket_type") if config.get("bracket_type") in ("single_elim", "double_elim") else "single_elim")
    config["ko_type"] = ko_type
    config["stage"] = "knockout" if knockout else "groups"
    config["bracket_type"] = ko_type if knockout else "round_robin"
    return True


def _without_conflicting_options(config):
    """The win / loss buttons send 1 for the winner: with "the lower score wins" on top, the player who
    pressed "win" lost the match. Free-for-alls have no such buttons: their config is left alone."""
    if not isinstance(config, dict) or config.get("bracket_type") == "ffa":
        return config
    if config.get("boolean_mode") and config.get("lower_score_is_better"):
        return {**config, "lower_score_is_better": False}
    return config


def _is_group_match(match) -> bool:
    return match["id"]["s"] >= GROUP_SECTION_BASE


def _match_is_scored(match) -> bool:
    s = match.get("score") or []
    return len(s) >= 2 and s[0] is not None and s[1] is not None and (s[0] != 0 or s[1] != 0)


def _build_elimination_bracket(opponent_ids, bracket_type, config):
    """Seeded single/double elimination bracket for the given entities (seed order), BYEs resolved."""
    import math
    num = len(opponent_ids)
    engine = Duel(num, double_elim=(bracket_type == "double_elim"), config=config)
    p_val = getattr(engine, "p", None)
    if p_val is None:
        p_val = math.ceil(math.log2(num)) if num > 0 else 0

    # Standard seed order for a bracket of size 2^p spreads the BYEs evenly
    order = [1, 2] if p_val > 0 else [1]
    for r in range(2, p_val + 1):
        next_order = []
        for seed in order:
            next_order.extend([seed, 2**r + 1 - seed])
        order = next_order
    ordered = [opponent_ids[seed - 1] if seed <= num else 0 for seed in order]

    idx = 0
    for match in engine.matches:
        if match.id.r == 1 and match.id.s == 1:
            match.p[0] = ordered[idx]
            match.p[1] = ordered[idx + 1]
            idx += 2

    data = [{"id": {"s": m.id.s, "r": m.id.r, "m": m.id.m}, "p": list(m.p), "score": [None] * len(m.p)} for m in engine.matches]
    _resolve_byes(data, bracket_type, config)
    return data


def _group_tables(bracket, lower_is_better=False):
    """Per-group tables {group: [row, ...]} sorted by points, score difference, score for, head-to-head, id.

    A win is worth 3 points, a draw 1. With "lower score wins", the difference is inverted.
    """
    groups = {}
    for m in bracket:
        if not _is_group_match(m):
            continue
        g = m["id"]["s"] - GROUP_SECTION_BASE
        rows = groups.setdefault(g, {})
        p0, p1 = m["p"][0], m["p"][1]
        for pid in (p0, p1):
            if pid:
                rows.setdefault(pid, {"entity_id": pid, "played": 0, "wins": 0, "draws": 0, "losses": 0,
                                      "score_for": 0, "score_against": 0, "diff": 0, "points": 0})
        if not _match_is_scored(m) or not p0 or not p1:
            continue
        s0, s1 = m["score"][0], m["score"][1]
        for pid, mine, theirs in ((p0, s0, s1), (p1, s1, s0)):
            row = rows[pid]
            row["played"] += 1
            row["score_for"] += mine
            row["score_against"] += theirs
            row["diff"] += (theirs - mine) if lower_is_better else (mine - theirs)
            if mine == theirs:
                row["draws"] += 1
                row["points"] += 1
            elif (mine < theirs) == bool(lower_is_better):
                row["wins"] += 1
                row["points"] += 3
            else:
                row["losses"] += 1

    def head_to_head(a, b):
        for m in bracket:
            if not _is_group_match(m) or not _match_is_scored(m):
                continue
            if set(m["p"][:2]) == {a, b}:
                sa = m["score"][m["p"].index(a)]
                sb = m["score"][m["p"].index(b)]
                if sa == sb:
                    return 0
                return 1 if (sa < sb) == bool(lower_is_better) else -1
        return 0

    import functools
    tables = {}
    for g, rows in groups.items():
        def cmp(x, y):
            for key in ("points", "diff", "score_for"):
                if x[key] != y[key]:
                    return -1 if x[key] > y[key] else 1
            h = head_to_head(x["entity_id"], y["entity_id"])
            if h:
                return -h
            return -1 if x["entity_id"] < y["entity_id"] else 1
        table = sorted(rows.values(), key=functools.cmp_to_key(cmp))
        for pos, row in enumerate(table, start=1):
            row["position"] = pos
        tables[g] = table
    return tables


def _groups_complete(bracket) -> bool:
    group_matches = [m for m in bracket if _is_group_match(m)]
    return bool(group_matches) and all(_match_is_scored(m) for m in group_matches)


def _knockout_seeds(tables, advancers):
    """Qualifiers ordered group winners first, then runners-up...: 1A, 1B, 2A, 2B (cross-group pairing)."""
    seeds = []
    for place in range(advancers):
        for g in sorted(tables):
            if place < len(tables[g]):
                seeds.append(tables[g][place]["entity_id"])
    return seeds


@router.post("/{tournament_id}/start")
async def start_tournament(
    tournament_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    import random
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if tournament.status != "OPEN":
        # a new draw would wipe every score: "Réinitialiser" reopens it first
        raise HTTPException(status_code=409, detail="Le tournoi a déjà été lancé. Réinitialisez-le pour refaire le tirage.")

    config = _without_conflicting_options(tournament.config or {})
    bracket_type = config.get("bracket_type", "single_elim")
    use_teams = config.get("use_teams", False)
    
    if use_teams:
        teams = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == tournament_id).all()
        teams_with_members = [t for t in teams if len(t.members) > 0]
        if len(teams_with_members) < 2:
            raise HTTPException(status_code=400, detail="Need at least 2 teams with members")
        random.shuffle(teams_with_members)
        opponents = [{"id": -t.id, "label": t.name} for t in teams_with_members]
    else:
        participants = list(tournament.participants)
        if len(participants) < 2:
            raise HTTPException(status_code=400, detail="Need at least 2 participants")
        random.shuffle(participants)
        opponents = [{"id": p.user_id, "label": None} for p in participants]
    
    num = len(opponents)

    group_stage = config.get("phases") == "double" and bracket_type in ("single_elim", "double_elim")
    if group_stage:
        # The same groups RoundRobin builds: the knockout needs 2 qualifiers
        group_size = max(2, int(config.get("group_size") or num))
        advancers = max(1, int(config.get("advancers_count", 2) or 2))
        if sum(min(advancers, s) for s in split_sizes(num, group_size)) < 2:
            raise HTTPException(status_code=400, detail=(
                f"Avec {num} inscrits et des poules de {group_size}, il n'y a qu'une poule : "
                "il faut au moins 2 qualifiés par poule pour pouvoir lancer la phase finale"))
        # Stage 1: round-robin groups; the knockout format is applied once the groups are over
        config["ko_type"] = bracket_type
        config["stage"] = "groups"
        config["bracket_type"] = "round_robin"
        bracket_type = "round_robin"
    else:
        config.pop("ko_type", None)
        config.pop("stage", None)
        config.pop("group_stage", None)

    if bracket_type == "round_robin":
        engine = RoundRobin(num, config)
    elif bracket_type == "double_elim":
        engine = Duel(num, double_elim=True, config=config)
    elif bracket_type == "ffa":
        engine = FFA(num, config)
    else:
        engine = Duel(num, double_elim=False, config=config)
    
    if bracket_type == "ffa":
        idx = 0
        for match in engine.matches:
            if match.id.r == 1:
                p_len = len(match.p)
                for i in range(p_len):
                    if idx < len(opponents):
                        match.p[i] = opponents[idx]["id"]
                        idx += 1
                    else:
                        match.p[i] = 0
    elif bracket_type in ("single_elim", "double_elim"):
        # Standard seeded placement to distribute BYEs evenly
        p_val = getattr(engine, "p", None)
        if p_val is None:
            import math
            p_val = math.ceil(math.log2(num)) if num > 0 else 0
        
        # Generate standard seed order for a bracket of size 2^p
        order = [1, 2] if p_val > 0 else [1]
        for r in range(2, p_val + 1):
            next_order = []
            for seed in order:
                next_order.extend([seed, 2**r + 1 - seed])
            order = next_order
            
        ordered_players = []
        for seed in order:
            if seed <= len(opponents):
                ordered_players.append(opponents[seed - 1]["id"])
            else:
                ordered_players.append(0)
                
        # Fill R1 matches
        idx = 0
        for match in engine.matches:
            if match.id.r == 1 and match.id.s == 1:
                match.p[0] = ordered_players[idx]
                match.p[1] = ordered_players[idx+1]
                idx += 2
    
    if bracket_type == "round_robin":
        for match in engine.matches:
            for slot in range(2):
                seed = match.p[slot]
                if 1 <= seed <= len(opponents):
                    match.p[slot] = opponents[seed - 1]["id"]
                else:
                    match.p[slot] = 0
    
    bracket_data = []
    section_shift = GROUP_SECTION_BASE if group_stage else 0
    for m in engine.matches:
        bracket_data.append({"id": {"s": m.id.s + section_shift, "r": m.id.r, "m": m.id.m}, "p": list(m.p), "score": [None] * len(m.p)})
    
    if bracket_type not in ("round_robin", "ffa"):
        _resolve_byes(bracket_data, bracket_type, config)
    
    if use_teams:
        config["_team_map"] = {str(-t.id): t.name for t in teams_with_members}
    tournament.config = config

    tournament.bracket = bracket_data
    tournament.status = "RUNNING"
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(tournament, "config")
    db.commit()
    
    await manager.broadcast({"type": "tournament_started", "id": tournament_id})

    # Push notifications for initial ready matches
    for m in bracket_data:
        try:
            await _notify_match_ready(db, tournament, m, use_teams=use_teams)
        except Exception:
            pass
    return {"status": "started", "matches_count": len(bracket_data)}

# --- TEAMS ---

class TeamCreate(BaseModel):
    name: str

class TeamMemberAdd(BaseModel):
    user_id: int

@router.get("/{tournament_id}/teams")
def get_teams(tournament_id: int, db: Session = Depends(database.get_db)):
    teams = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == tournament_id).all()
    result = []
    for t in teams:
        members = db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id == t.id).all()
        users = db.query(models.User).filter(models.User.id.in_([m.user_id for m in members])).all()
        user_map = {u.id: u.username for u in users}
        result.append({
            "id": t.id, 
            "name": t.name, 
            "created_by": t.created_by,
            "captain_id": t.captain_id or t.created_by,
            "is_locked": bool(t.is_locked),
            "members": [{"user_id": m.user_id, "username": user_map.get(m.user_id, "?")} for m in members]
        })
    return result

def _check_teams_open(db: Session, tournament_id: int, user: models.User):
    """Players change teams only while registration is open: once the bracket is drawn,
    teams are frozen (scores and points follow team membership). Admins keep control."""
    if user.is_admin:
        return
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if tournament.status != "OPEN":
        raise HTTPException(status_code=403, detail="Les équipes sont figées une fois le tournoi lancé.")


def _is_member(db: Session, team_id: int, user_id: int) -> bool:
    return db.query(models.TournamentTeamMember).filter(
        models.TournamentTeamMember.team_id == team_id, models.TournamentTeamMember.user_id == user_id
    ).first() is not None


def _manages_team(db: Session, team: models.TournamentTeam, user: models.User) -> bool:
    """Admin, captain, or the creator while still in the team (leaving ends the creator's rights)."""
    return (user.is_admin or user.id == team.captain_id
            or (user.id == team.created_by and _is_member(db, team.id, user.id)))


@router.post("/{tournament_id}/teams")
async def create_team(tournament_id: int, body: TeamCreate, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    _check_teams_open(db, tournament_id, user)
    name = (body.name or "").strip()[:50]
    if not name:
        raise HTTPException(status_code=400, detail="Team name required")
    if not user.is_admin and not db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament_id,
        models.TournamentParticipant.user_id == user.id,
    ).first():
        raise HTTPException(status_code=400, detail="You must join the tournament first")
    team = models.TournamentTeam(
        tournament_id=tournament_id, 
        name=name, 
        created_by=user.id,
        captain_id=user.id,
        is_locked=False
    )
    db.add(team)
    db.commit()
    db.refresh(team)
    await manager.broadcast({"type": "teams_updated", "tournament_id": tournament_id})
    return {"id": team.id, "name": team.name, "created_by": user.id, "captain_id": user.id, "is_locked": False, "members": []}

@router.delete("/{tournament_id}/teams/{team_id}")
async def delete_team(tournament_id: int, team_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    team = db.query(models.TournamentTeam).filter(models.TournamentTeam.id == team_id, models.TournamentTeam.tournament_id == tournament_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    _check_teams_open(db, tournament_id, user)
    # Only creator, captain or admin can delete
    if not _manages_team(db, team, user):
        raise HTTPException(status_code=403, detail="Only the team creator, captain or an admin can delete this team")
    db.delete(team)
    db.commit()
    await manager.broadcast({"type": "teams_updated", "tournament_id": tournament_id})
    return {"status": "deleted"}

@router.post("/{tournament_id}/teams/{team_id}/members")
async def add_team_member(tournament_id: int, team_id: int, body: TeamMemberAdd, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    target_team = db.query(models.TournamentTeam).filter(models.TournamentTeam.id == team_id, models.TournamentTeam.tournament_id == tournament_id).first()
    if not target_team:
        raise HTTPException(status_code=404, detail="Team not found")
    _check_teams_open(db, tournament_id, user)

    # If team is locked, non-admins cannot join
    if target_team.is_locked and not user.is_admin:
        raise HTTPException(status_code=403, detail="Cette équipe est verrouillée. Impossible de la rejoindre.")

    # Non-admin can only add themselves
    if not user.is_admin and body.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only add yourself to a team")
    # Must be a participant to join a team
    if not user.is_admin:
        is_participant = db.query(models.TournamentParticipant).filter(
            models.TournamentParticipant.tournament_id == tournament_id,
            models.TournamentParticipant.user_id == body.user_id
        ).first()
        if not is_participant:
            raise HTTPException(status_code=400, detail="You must join the tournament first")
    all_teams = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == tournament_id).all()
    for t in all_teams:
        existing = db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id == t.id, models.TournamentTeamMember.user_id == body.user_id).first()
        if existing:
            db.delete(existing)
    # AXE-05: Enforce team_size constraint
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    max_size = (tournament.config or {}).get("team_size", 99) if tournament else 99
    current_count = db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id == team_id).count()
    if current_count >= max_size:
        raise HTTPException(status_code=400, detail=f"Team is full ({max_size} max)")
    member = models.TournamentTeamMember(team_id=team_id, user_id=body.user_id)
    db.add(member)
    db.commit()
    await manager.broadcast({"type": "teams_updated", "tournament_id": tournament_id})
    return {"status": "added"}

@router.delete("/{tournament_id}/teams/{team_id}/members/{user_id}")
async def remove_team_member(tournament_id: int, team_id: int, user_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    target_team = db.query(models.TournamentTeam).filter(models.TournamentTeam.id == team_id, models.TournamentTeam.tournament_id == tournament_id).first()
    if not target_team:
        raise HTTPException(status_code=404, detail="Team not found")

    _check_teams_open(db, tournament_id, user)
    # A user can ALWAYS remove themselves even if team is locked (leaving is allowed, joining blocked)
    # Removing someone else requires admin OR being team captain/creator
    if user_id != user.id:
        if not _manages_team(db, target_team, user):
            raise HTTPException(status_code=403, detail="Seul un admin ou le référent de l'équipe peut retirer un joueur")

    member = db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id == team_id, models.TournamentTeamMember.user_id == user_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    db.delete(member)

    # If captain left, reassign captain to next member or creator
    if target_team.captain_id == user_id:
        next_member = db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id == team_id, models.TournamentTeamMember.user_id != user_id).first()
        target_team.captain_id = next_member.user_id if next_member else target_team.created_by

    db.commit()
    await manager.broadcast({"type": "teams_updated", "tournament_id": tournament_id})
    return {"status": "removed"}

class TeamLockUpdate(BaseModel):
    is_locked: bool

@router.put("/{tournament_id}/teams/{team_id}/lock")
async def toggle_team_lock(
    tournament_id: int, 
    team_id: int, 
    body: TeamLockUpdate, 
    db: Session = Depends(database.get_db), 
    user: models.User = Depends(auth.get_current_user)
):
    team = db.query(models.TournamentTeam).filter(models.TournamentTeam.id == team_id, models.TournamentTeam.tournament_id == tournament_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    lock_mode = (tournament.config or {}).get("team_lock_mode", "captain") if tournament else "captain"
    
    if lock_mode == "open" and not user.is_admin:
        raise HTTPException(status_code=403, detail="Le verrouillage d'équipe est désactivé sur ce tournoi")
    elif lock_mode == "admin" and not user.is_admin:
        raise HTTPException(status_code=403, detail="Seul un administrateur peut verrouiller les équipes")
    elif lock_mode != "admin":  # "captain" and any other value: the captain (never anyone)
        if not _manages_team(db, team, user):
            raise HTTPException(status_code=403, detail="Seul le référent de l'équipe ou un administrateur peut verrouiller cette équipe")
            
    team.is_locked = body.is_locked
    db.commit()
    await manager.broadcast({"type": "teams_updated", "tournament_id": tournament_id})
    return {"status": "ok", "is_locked": team.is_locked}

class TeamCaptainUpdate(BaseModel):
    captain_id: int

@router.put("/{tournament_id}/teams/{team_id}/captain")
async def set_team_captain(
    tournament_id: int,
    team_id: int,
    body: TeamCaptainUpdate,
    db: Session = Depends(database.get_db),
    user: models.User = Depends(auth.get_current_user)
):
    team = db.query(models.TournamentTeam).filter(models.TournamentTeam.id == team_id, models.TournamentTeam.tournament_id == tournament_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    
    if not _manages_team(db, team, user):
        raise HTTPException(status_code=403, detail="Seul le référent actuel ou un admin peut désigner un nouveau référent")
        
    is_member = db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id == team_id, models.TournamentTeamMember.user_id == body.captain_id).first()
    if not is_member:
        raise HTTPException(status_code=400, detail="Le référent doit être membre de l'équipe")
        
    team.captain_id = body.captain_id
    db.commit()
    await manager.broadcast({"type": "teams_updated", "tournament_id": tournament_id})
    return {"status": "ok", "captain_id": team.captain_id}

@router.post("/{tournament_id}/teams/randomize")
async def randomize_teams(tournament_id: int, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    import random
    teams = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == tournament_id).all()
    if not teams:
        raise HTTPException(status_code=400, detail="No teams created")
    for t in teams:
        db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id == t.id).delete()
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    max_size = (tournament.config or {}).get("team_size", 99)
    participants = db.query(models.TournamentParticipant).filter(models.TournamentParticipant.tournament_id == tournament_id).all()
    user_ids = [p.user_id for p in participants]
    random.shuffle(user_ids)
    team_counts = {t.id: 0 for t in teams}
    team_idx = 0
    for uid in user_ids:
        assigned = False
        for _ in range(len(teams)):
            team = teams[team_idx % len(teams)]
            team_idx += 1
            if team_counts[team.id] < max_size:
                db.add(models.TournamentTeamMember(team_id=team.id, user_id=uid))
                team_counts[team.id] += 1
                assigned = True
                break
        if not assigned:
            break  # All teams are full, stop assigning
    db.commit()
    await manager.broadcast({"type": "teams_updated", "tournament_id": tournament_id})
    return {"status": "randomized"}

# --- SCORE ---

class ScoreUpdate(BaseModel):
    match_s: int
    match_r: int
    match_m: int
    score: List[Optional[int]]

def _find_match(bracket, s, r, m):
    for match in bracket:
        mid = match["id"]
        if mid["s"] == s and mid["r"] == r and mid["m"] == m:
            return match
    return None

def _get_max_round(bracket, section=None):
    matches = bracket if section is None else [m for m in bracket if m["id"]["s"] == section]
    return max((m["id"]["r"] for m in matches), default=0)

def _get_feeder(bd, s, r, m, slot):
    """Get the match that feeds into the given slot."""
    if s == 1:  # WB
        # Special case: GF (last WB round) slot 1 comes from LB Final
        max_wb = _get_max_round(bd, section=1)
        max_lb = _get_max_round(bd, section=2)
        # Grand final of a double elimination: slot 1 comes from the LB final.
        # (A single elimination has no losers bracket: its final is fed by the two semi-finals.)
        if max_lb > 0 and r == max_wb and slot == 1:
            return _find_match(bd, 2, max_lb, 1)
        return _find_match(bd, 1, r - 1, 2 * m - 1 + slot)
    if s == 2:  # LB
        if r % 2 == 0:  # Even LB: slot0 from LB prev, slot1 from WB
            if slot == 0:
                return _find_match(bd, 2, r - 1, m)
            else:
                wb_r = r // 2 + 1
                return _find_match(bd, 1, wb_r, m)
        else:  # Odd LB (>1): halving from prev even
            return _find_match(bd, 2, r - 1, 2 * m - 1 + slot)
    return None

def _slot_gets_player(bd, match, slot):
    """Whether a player sits in this slot at some point of the tournament. Read from the draw alone (the first
    round, which never changes), not from where the players are now: after a result is cleared or corrected,
    slots further on are empty again although their player is still to come."""
    mid = match["id"]
    if mid["s"] == 1 and mid["r"] == 1:
        return match["p"][slot] != 0  # an empty seed is empty for good
    if mid["s"] == 2 and mid["r"] == 1:
        feeder, sends_loser = _find_match(bd, 1, 1, 2 * mid["m"] - 1 + slot), True
    else:
        feeder = _get_feeder(bd, mid["s"], mid["r"], mid["m"], slot)
        sends_loser = mid["s"] == 2 and mid["r"] % 2 == 0 and slot == 1
    if feeder is None:
        return False
    # one player is enough to send a winner on, a loser takes two
    coming = [_slot_gets_player(bd, feeder, feeder_slot) for feeder_slot in (0, 1)]
    return all(coming) if sends_loser else any(coming)

def _is_genuine_bye(bd, match):
    """Check if a [player,0] or [0,player] match is a true BYE: nobody will ever fill the empty slot."""
    return not _slot_gets_player(bd, match, 0 if match["p"][0] == 0 else 1)

def _winner_index(match, lower_is_better=False):
    """Slot (0 or 1) of the winner of a scored match, None when nobody has won it.
    A bye goes to its only player whatever the score: the server writes 1-0 for it, which would be
    a defeat when the lower score wins."""
    p, s = match["p"], match.get("score") or []
    if len(s) < 2 or s[0] is None or s[1] is None or s[0] == s[1]:
        return None
    if (p[0] == 0) != (p[1] == 0):
        return 0 if p[1] == 0 else 1
    return 0 if (s[0] < s[1]) == bool(lower_is_better) else 1


def _resolve_byes(bracket, bracket_type, config):
    """Send on every player whose opponent will never come, until nothing moves."""
    changed = True
    while changed:
        changed = False
        for match in bracket:
            # Skip matches already scored (but not unscored [None,None] or [0,0])
            if _match_is_scored(match):
                continue
            p0, p1 = match["p"][0], match["p"][1]
            if (p0 == 0) != (p1 == 0) and _is_genuine_bye(bracket, match):
                match["score"] = [1, 0] if p1 == 0 else [0, 1]
                _advance_bracket(bracket, match, bracket_type, config=config)
                changed = True


def _heal_false_byes(bracket, config) -> bool:
    """Take back the wins given against nobody by versions up to 1.57.1 when a result was cleared or corrected:
    the opponent was still to come. Returns True when the bracket changed."""
    bracket_type = config.get("bracket_type", "single_elim")
    if bracket_type not in ("single_elim", "double_elim"):
        return False
    healed = False
    for match in bracket or []:
        if _is_group_match(match) or (match["p"][0] == 0) == (match["p"][1] == 0):
            continue
        if _match_is_scored(match) and not _is_genuine_bye(bracket, match):
            _rollback_advancement(bracket, match, bracket_type, config.get("lower_score_is_better", False))
            match["score"] = [None, None]
            healed = True
    return healed


def _heal_lost_byes(bracket, config) -> bool:
    """Repair a running elimination stuck by versions up to 1.57.1: when the lower score wins, a player
    with a bye in the losers bracket was not sent to the next match. Returns True when the bracket changed."""
    bracket_type = config.get("bracket_type", "single_elim")
    if not config.get("lower_score_is_better") or bracket_type not in ("single_elim", "double_elim"):
        return False
    healed = False
    for match in bracket or []:
        if _is_group_match(match) or (match["p"][0] == 0) == (match["p"][1] == 0):
            continue
        winner_idx = _winner_index(match, True)
        if winner_idx is None:
            continue
        player = match["p"][winner_idx]
        if any(player not in nm["p"] for nm, _ in _downstream_slots(bracket, match, bracket_type, player, 0)):
            _advance_bracket(bracket, match, bracket_type, True, config)
            healed = True
    if healed:
        _resolve_byes(bracket, bracket_type, config)
    return healed


def _advance_bracket(bracket, scored_match, bracket_type="single_elim", lower_is_better=False, config=None):
    if bracket_type == "round_robin":
        return False
        
    config = config or {}
    score = scored_match.get("score", [])
    
    if bracket_type == "ffa":
        advancers = int(config.get("ffa_advancers", 0))
        if advancers <= 0:
            return False
            
        # Check if match is fully scored (no None values for valid players)
        # Players are valid if id != 0
        p_list = scored_match.get("p", [])
        valid_players = [p for p in p_list if p != 0]
        if not valid_players:
            return False
            
        # Ensure we have scores for all valid players
        if len(score) < len(p_list) or any(score[i] is None for i, p in enumerate(p_list) if p != 0):
            return False
            
        # Sort players by score
        player_scores = []
        for i, p in enumerate(p_list):
            if p != 0:
                player_scores.append({"id": p, "score": score[i]})
                
        player_scores.sort(key=lambda x: x["score"], reverse=not lower_is_better)
        top_players = [x["id"] for x in player_scores[:advancers]]
        
        mid = scored_match["id"]
        next_r = mid["r"] + 1
        
        # In FFA, we just fill the next round matches sequentially
        # First, clear these players from next round (in case of re-score)
        next_round_matches = [m for m in bracket if m["id"]["r"] == next_r and m["id"]["s"] == 1]
        next_round_matches.sort(key=lambda m: m["id"]["m"])
        
        if not next_round_matches:
            return False
            
        for p_id in top_players:
            for nm in next_round_matches:
                _clear_player(nm, p_id)
                
        # Now place them in the first available 0 slot
        for p_id in top_players:
            placed = False
            for nm in next_round_matches:
                if placed: break
                for i in range(len(nm["p"])):
                    if nm["p"][i] == 0:
                        nm["p"][i] = p_id
                        placed = True
                        break
        return True

    # Original Duel Logic
    if any(s is None for s in score):
        return False
    if score[0] == score[1]:
        return False
    # Require at least one non-zero score for real matches (not byes)
    p0_id = scored_match["p"][0]
    p1_id = scored_match["p"][1]
    is_bye = (p0_id == 0 or p1_id == 0)
    if not is_bye and score[0] == 0 and score[1] == 0:
        return False
    mid = scored_match["id"]
    winner_idx = _winner_index(scored_match, lower_is_better)
    loser_idx = 1 - winner_idx
    winner_id = scored_match["p"][winner_idx]
    loser_id = scored_match["p"][loser_idx]
    p0 = scored_match["p"][0]
    p1 = scored_match["p"][1]

    max_wb = _get_max_round(bracket, section=1)
    # In double_elim, GF is the last WB round (p+1)
    wb_final_r = max_wb - 1 if bracket_type == "double_elim" else max_wb

    if mid["s"] == 1:  # Winners Bracket match scored
        if mid["r"] < wb_final_r:
            # Winner advances in WB
            next_r = mid["r"] + 1
            next_m = (mid["m"] + 1) // 2
            slot = (mid["m"] - 1) % 2
            nm = _find_match(bracket, 1, next_r, next_m)
            if nm:
                _clear_player(nm, p0)
                _clear_player(nm, p1)
                nm["p"][slot] = winner_id
        elif mid["r"] == wb_final_r and bracket_type == "double_elim":
            # WB final winner → Grand Final slot 0
            gf = _find_match(bracket, 1, max_wb, 1)
            if gf:
                _clear_player(gf, p0)
                _clear_player(gf, p1)
                gf["p"][0] = winner_id
        
        if bracket_type == "double_elim" and loser_id and loser_id != 0:
            # Standard DE: WB R1 losers pair in LB R1, WB R(k>=2) losers drop to LB R(2*(k-1))
            if mid["r"] < wb_final_r:
                if mid["r"] == 1:
                    # WB R1 losers pair up in LB R1 (odd round)
                    lb_r = 1
                    lb_m = (mid["m"] + 1) // 2
                    slot = (mid["m"] - 1) % 2
                else:
                    # WB R(k) losers → LB R(2*(k-1)) as slot 1 (WB dropdown opponents)
                    lb_r = 2 * (mid["r"] - 1)
                    lb_m = mid["m"]  # direct 1:1 mapping
                    slot = 1  # WB dropdown always fills slot 1
                lm = _find_match(bracket, 2, lb_r, lb_m)
                if lm:
                    _clear_player(lm, p0)
                    _clear_player(lm, p1)
                    if lm["p"][slot] == 0:
                        lm["p"][slot] = loser_id
                    elif lm["p"][0] == 0:
                        lm["p"][0] = loser_id
                    elif lm["p"][1] == 0:
                        lm["p"][1] = loser_id
            elif mid["r"] == wb_final_r:
                # WB Final loser → last LB round (even) as opponent
                max_lb = _get_max_round(bracket, section=2)
                lm = _find_match(bracket, 2, max_lb, 1)
                if lm:
                    _clear_player(lm, p0)
                    _clear_player(lm, p1)
                    if lm["p"][1] == 0:
                        lm["p"][1] = loser_id
                    elif lm["p"][0] == 0:
                        lm["p"][0] = loser_id
    
    if mid["s"] == 2:  # Losers Bracket match scored
        max_lb = _get_max_round(bracket, section=2)
        if mid["r"] < max_lb:
            # LB winner advances to next LB round
            next_r = mid["r"] + 1
            if mid["r"] % 2 == 1:
                # Odd → Even: same match count, winner stays in same position
                next_m = mid["m"]
                slot = 0  # LB internal: winner goes to slot 0, WB dropdown fills slot 1
            else:
                # Even → Odd: halving (like WB)
                next_m = (mid["m"] + 1) // 2
                slot = (mid["m"] - 1) % 2
            nm = _find_match(bracket, 2, next_r, next_m)
            if nm:
                _clear_player(nm, p0)
                _clear_player(nm, p1)
                if nm["p"][slot] == 0:
                    nm["p"][slot] = winner_id
                elif nm["p"][0] == 0:
                    nm["p"][0] = winner_id
                elif nm["p"][1] == 0:
                    nm["p"][1] = winner_id
        elif mid["r"] == max_lb and bracket_type == "double_elim":
            # LB Final winner → Grand Final slot 1
            gf = _find_match(bracket, 1, max_wb, 1)
            if gf:
                _clear_player(gf, p0)
                _clear_player(gf, p1)
                gf["p"][1] = winner_id
    return True


def _clear_player(match, player_id):
    """Remove a player from a match's slots (for score correction)."""
    if not player_id or player_id == 0:
        return
    for i in range(len(match["p"])):
        if match["p"][i] == player_id:
            match["p"][i] = 0
            # Also reset score if clearing
            match["score"] = [None] * len(match["score"])


def _downstream_slots(bracket, match, bracket_type, old_winner, old_loser):
    """Matches a scored elimination match sent its players to: list of (downstream_match, player_id)."""
    mid = match["id"]
    max_wb = _get_max_round(bracket, section=1)
    wb_final_r = max_wb - 1 if bracket_type == "double_elim" else max_wb

    downstream = []  # list of (downstream_match, player_to_clear)

    if mid["s"] == 1:  # WB match
        # Winner went to next WB round
        if mid["r"] < wb_final_r:
            next_r = mid["r"] + 1
            next_m = (mid["m"] + 1) // 2
            nm = _find_match(bracket, 1, next_r, next_m)
            if nm:
                downstream.append((nm, old_winner))
        elif mid["r"] == wb_final_r and bracket_type == "double_elim":
            gf = _find_match(bracket, 1, max_wb, 1)
            if gf:
                downstream.append((gf, old_winner))

        # In DE, loser was sent to LB
        if bracket_type == "double_elim" and old_loser and old_loser != 0:
            if mid["r"] < wb_final_r:
                if mid["r"] == 1:
                    lb_r = 1
                    lb_m = (mid["m"] + 1) // 2
                else:
                    lb_r = 2 * (mid["r"] - 1)
                    lb_m = mid["m"]
                lm = _find_match(bracket, 2, lb_r, lb_m)
                if lm:
                    downstream.append((lm, old_loser))
            elif mid["r"] == wb_final_r:
                max_lb = _get_max_round(bracket, section=2)
                lm = _find_match(bracket, 2, max_lb, 1)
                if lm:
                    downstream.append((lm, old_loser))

    elif mid["s"] == 2:  # LB match
        max_lb = _get_max_round(bracket, section=2)
        if mid["r"] < max_lb:
            next_r = mid["r"] + 1
            if mid["r"] % 2 == 1:
                next_m = mid["m"]
            else:
                next_m = (mid["m"] + 1) // 2
            nm = _find_match(bracket, 2, next_r, next_m)
            if nm:
                downstream.append((nm, old_winner))
        elif mid["r"] == max_lb and bracket_type == "double_elim":
            gf = _find_match(bracket, 1, max_wb, 1)
            if gf:
                downstream.append((gf, old_winner))

    return downstream


def _player_can_correct(bracket, match, bracket_type) -> bool:
    """A player may correct a finished match while the bracket has not moved on from it: in every match
    its players were sent to, the opponent is not known yet and nothing is scored.
    Round robin and group matches have no downstream match; FFA rounds lock once a later round exists."""
    if bracket_type == "ffa":
        r = match["id"].get("r", 1)
        return not any(m["id"].get("s") == match["id"].get("s") and m["id"].get("r", 1) > r for m in bracket)
    if bracket_type == "round_robin" or _is_group_match(match):
        return True
    p = match.get("p") or []
    if len(p) != 2 or 0 in p:
        return False
    for nm, pid in _downstream_slots(bracket, match, bracket_type, p[0], p[1]) + _downstream_slots(bracket, match, bracket_type, p[1], p[0]):
        if pid not in (nm.get("p") or []):
            continue
        others = [x for x in nm["p"] if x != pid]
        if any(x != 0 for x in others) or _match_is_scored(nm):
            return False
    return True


def _rollback_advancement(bracket, match, bracket_type, lower_is_better=False):
    """Recursively undo all downstream effects of a previously scored match."""
    old_score = match.get("score", [0, 0])
    if any(s is None for s in old_score):
        return  # Partial score, no advancement happened
    if old_score[0] == 0 and old_score[1] == 0:
        return  # Never scored, nothing to rollback
    if old_score[0] == old_score[1]:
        return  # Tie, no advancement happened
    # If not a bye and both scores are 0, no advancement happened
    is_bye = (match["p"][0] == 0 or match["p"][1] == 0)
    if not is_bye and old_score[0] == 0 and old_score[1] == 0:
        return

    old_winner_idx = _winner_index(match, lower_is_better)
    old_winner = match["p"][old_winner_idx]
    old_loser = match["p"][1 - old_winner_idx]
    downstream = _downstream_slots(bracket, match, bracket_type, old_winner, old_loser)

    # Recursively rollback each downstream match, then clear the player
    for nm, player_id in downstream:
        if player_id and player_id != 0 and player_id in nm["p"]:
            # First rollback any advancement FROM the downstream match
            _rollback_advancement(bracket, nm, bracket_type, lower_is_better)
            # Then clear the player and reset the match score
            _clear_player(nm, player_id)
            nm["score"] = [None] * len(nm["score"])

@router.get("/{tournament_id}/matches/{s}/{r}/{m}/can-correct")
def can_correct_match(tournament_id: int, s: int, r: int, m: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Whether the player may still unlock and correct this finished match (asked before opening the form)."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament or not tournament.bracket:
        raise HTTPException(status_code=404, detail="Tournament or bracket not found")
    match = _find_match(tournament.bracket, s, r, m)
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    config = tournament.config or {}
    if user.is_admin:
        return {"can_correct": True}
    if tournament.status != "RUNNING" or (_is_group_match(match) and config.get("stage") == "knockout"):
        return {"can_correct": False}
    return {"can_correct": _player_can_correct(tournament.bracket, match, config.get("bracket_type", "single_elim"))}


@router.put("/{tournament_id}/score")
async def update_match_score(
    tournament_id: int,
    body: ScoreUpdate,
    db: Session = Depends(database.get_db),
    user: models.User = Depends(auth.get_current_user)
):
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament or not tournament.bracket:
        raise HTTPException(status_code=404, detail="Tournament or bracket not found")
    # Allow admin or match participant in this tournament
    if not user.is_admin:
        participant = db.query(models.TournamentParticipant).filter(
            models.TournamentParticipant.tournament_id == tournament_id,
            models.TournamentParticipant.user_id == user.id
        ).first()
        if not participant:
            raise HTTPException(status_code=403, detail="Only participants or admins can update scores")
    
    config = tournament.config or {}
    bracket_type = config.get("bracket_type", "single_elim")
    bracket = list(tournament.bracket)
    scored_match = _find_match(bracket, body.match_s, body.match_r, body.match_m)
    if not scored_match:
        raise HTTPException(status_code=404, detail="Match not found")
    if _is_group_match(scored_match) and config.get("stage") == "knockout":
        raise HTTPException(status_code=409, detail="La phase de poules est terminée. Revenez aux poules pour corriger un score.")

    # Non-admin: verify player is in this specific match
    if not user.is_admin:
        user_in_match = user.id in scored_match["p"]
        # Team mode: check if user is a member of a team in this match
        if not user_in_match and config.get("use_teams"):
            for pid in scored_match["p"]:
                if pid < 0:
                    # pid is -team_id, so team_id = abs(pid)
                    team_id = abs(pid)
                    member = db.query(models.TournamentTeamMember).filter(
                        models.TournamentTeamMember.team_id == team_id,
                        models.TournamentTeamMember.user_id == user.id
                    ).first()
                    if member:
                        user_in_match = True
                        break
        if not user_in_match:
            raise HTTPException(status_code=403, detail="You can only update scores for matches you are playing in")
        # Block score entry if the match has a TBD opponent (player ID 0)
        if any(pid == 0 for pid in scored_match["p"]):
            raise HTTPException(status_code=403, detail="Ce match n'est pas encore prêt (adversaire TBD). Vous ne pouvez pas saisir de score.")
        # AXE-15: a player may correct a finished match (theirs and their direct opponent's) while the bracket
        # has not moved on from it; past that point only an admin can change it
        existing_scores = scored_match.get("score", [])
        if bracket_type in ("single_elim", "double_elim", "round_robin"):
            if _match_is_scored(scored_match) and not _player_can_correct(bracket, scored_match, bracket_type):
                raise HTTPException(status_code=403, detail="Le tournoi a déjà avancé après ce match (l'adversaire suivant est connu). Seul un admin peut modifier le score.")
        elif bracket_type == "ffa":
            if existing_scores and all(s is not None for s in existing_scores) and not _player_can_correct(bracket, scored_match, bracket_type):
                raise HTTPException(status_code=403, detail="La manche suivante a déjà commencé. Seul un admin peut modifier les classements.")
            # Enforce that non-admins can only change their own slot in FFA
            if not user.is_admin:
                for i, new_val in enumerate(body.score):
                    old_val = existing_scores[i] if i < len(existing_scores) else None
                    if new_val != old_val:
                        pid = scored_match["p"][i] if i < len(scored_match["p"]) else 0
                        is_my_slot = (pid == user.id)
                        if config.get("use_teams") and not is_my_slot and pid < 0:
                            team_id = abs(pid)
                            is_my_slot = db.query(models.TournamentTeamMember).filter(
                                models.TournamentTeamMember.team_id == team_id,
                                models.TournamentTeamMember.user_id == user.id
                            ).first() is not None
                        if not is_my_slot:
                            # Graceful merge: ignore changes to slots they don't own to prevent race conditions
                            body.score[i] = old_val
    check_score(scored_match, body.score, config, bracket_type, tournament.status)
    # Snapshot matches that already had both opponents determined before this score update
    previously_ready = set()
    for m in bracket:
        p = m.get("p") or []
        if len(p) >= 2 and p[0] != 0 and p[1] != 0:
            previously_ready.add((str(m.get("id")), p[0], p[1]))

    # Rollback previous advancement if match was already scored (score correction)
    lower_is_better = config.get("lower_score_is_better", False)
    if bracket_type not in ("round_robin", "ffa"):
        _rollback_advancement(bracket, scored_match, bracket_type, lower_is_better)
    
    # Merge new scores with existing scores to prevent race conditions (e.g. slow typing or multi-client)
    scored_match["score"] = merge_scores(scored_match.get("score"), body.score)
    if bracket_type != "round_robin":
        _advance_bracket(bracket, scored_match, bracket_type, lower_is_better, config)
        if bracket_type != "ffa":
            # Post-advance BYE resolution: auto-advance any newly created BYE matches
            _resolve_byes(bracket, bracket_type, config)
    
    tournament_done = False
    if bracket_type == "round_robin":
        all_scored = all((m["score"][0] is not None and m["score"][1] is not None and (m["score"][0] != 0 or m["score"][1] != 0)) for m in bracket)
        # With a knockout to come, finishing the groups does not finish the tournament
        if all_scored and config.get("phases") != "double":
            tournament_done = True
    elif bracket_type == "ffa":
        # FFA: never auto-done from scoring — admin explicitly ends or advances
        pass
    else:
        # Both single_elim and double_elim: GF is the last WB round
        max_round = _get_max_round(bracket, section=1)
        final = _find_match(bracket, 1, max_round, 1)
        if final and final.get("score") and len(final["score"]) >= 2:
            s0, s1 = final["score"][0], final["score"][1]
            if s0 is not None and s1 is not None and s0 != s1:
                tournament_done = True
    
    if tournament_done:
        tournament.status = "DONE"
    elif tournament.status == "DONE" and bracket_type != "ffa" and all(v is None for v in body.score):
        tournament.status = "RUNNING"  # a result was cleared: the tournament is no longer finished
    
    tournament.bracket = bracket
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(tournament, "bracket")
    db.commit()
    
    await manager.broadcast({"type": "score_updated", "tournament_id": tournament_id, "done": tournament_done, "match": {"r": body.match_r, "m": body.match_m, "p1": scored_match["p"][0] if scored_match["p"] else 0, "p2": scored_match["p"][1] if len(scored_match["p"]) > 1 else 0, "score": body.score}})

    # Check for newly ready matches in the bracket following score advancement
    if not tournament_done and bracket_type not in ("ffa", "round_robin"):
        use_teams = config.get("use_teams", False)
        for m in bracket:
            p = m.get("p") or []
            s = m.get("score") or []
            if len(p) >= 2 and p[0] != 0 and p[1] != 0:
                if (str(m.get("id")), p[0], p[1]) not in previously_ready:
                    if not (len(s) >= 2 and (s[0] or s[1])):
                        try:
                            await _notify_match_ready(db, tournament, m, use_teams=use_teams)
                        except Exception:
                            pass
    return {"status": "updated", "advanced": True, "done": tournament_done}


class FFAAdvance(BaseModel):
    per_match: bool = False  # keep_count counts per match (lobby) instead of the whole round
    keep_count: int  # Number of top players to advance

@router.get("/{tournament_id}/group-stage")
def get_group_stage(tournament_id: int, db: Session = Depends(database.get_db)):
    """Tables of the group stage plus whether the knockout can start."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    config = tournament.config or {}
    bracket = tournament.bracket or []
    tables = _group_tables(bracket, config.get("lower_score_is_better", False))
    advancers = int(config.get("advancers_count", 2) or 2)
    return {
        "enabled": config.get("phases") == "double",
        "stage": config.get("stage"),
        "ko_type": config.get("ko_type"),
        "advancers": advancers,
        "complete": _groups_complete(bracket),
        "groups": [{"group": g, "table": rows} for g, rows in sorted(tables.items())],
    }


@router.post("/{tournament_id}/start-knockout")
async def start_knockout(
    tournament_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    """Seed the qualifiers of every group into the knockout bracket."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament or not tournament.bracket:
        raise HTTPException(status_code=404, detail="Tournament not found")
    config = dict(tournament.config or {})
    if config.get("stage") != "groups":
        raise HTTPException(status_code=400, detail="Ce tournoi n'est pas en phase de poules")
    bracket = list(tournament.bracket)
    if not _groups_complete(bracket):
        raise HTTPException(status_code=400, detail="Tous les matchs de poule doivent être joués avant de lancer la phase finale")

    tables = _group_tables(bracket, config.get("lower_score_is_better", False))
    advancers = max(1, int(config.get("advancers_count", 2) or 2))
    seeds = _knockout_seeds(tables, advancers)
    if len(seeds) < 2:
        raise HTTPException(status_code=400, detail=(
            "Il faut au moins 2 qualifiés pour lancer la phase finale : "
            "augmentez le nombre de qualifiés par poule avec « Éditer »"))

    ko_type = config.get("ko_type", "single_elim")
    ko_bracket = _build_elimination_bracket(seeds, ko_type, config)

    config["bracket_type"] = ko_type
    config["stage"] = "knockout"
    config["group_stage"] = {
        "advancers": advancers,
        "qualifiers": seeds,
        "tables": {str(g): rows for g, rows in tables.items()},
    }
    tournament.config = config
    tournament.bracket = bracket + ko_bracket
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(tournament, "config")
    flag_modified(tournament, "bracket")
    db.commit()

    await manager.broadcast({"type": "knockout_started", "tournament_id": tournament_id})
    await manager.broadcast({"type": "tournament_updated", "tournament_id": tournament_id})
    for m in ko_bracket:
        try:
            await _notify_match_ready(db, tournament, m, use_teams=config.get("use_teams", False))
        except Exception:
            pass
    return {"status": "knockout", "qualifiers": seeds, "matches": len(ko_bracket)}


@router.post("/{tournament_id}/groups-rollback")
async def groups_rollback(
    tournament_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    """Drop the knockout bracket and go back to the group stage (only while no knockout match was played)."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament or not tournament.bracket:
        raise HTTPException(status_code=404, detail="Tournament not found")
    config = dict(tournament.config or {})
    if config.get("stage") != "knockout":
        raise HTTPException(status_code=400, detail="Aucune phase finale à annuler")
    bracket = list(tournament.bracket)
    ko = [m for m in bracket if not _is_group_match(m)]
    # BYE walkovers are auto-scored at creation: only a real result blocks the rollback
    if any(_match_is_scored(m) and 0 not in m["p"] for m in ko):
        raise HTTPException(status_code=409, detail="Des matchs de la phase finale ont déjà été joués")
    config["bracket_type"] = "round_robin"
    config["stage"] = "groups"
    config.pop("group_stage", None)
    tournament.config = config
    tournament.bracket = [m for m in bracket if _is_group_match(m)]
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(tournament, "config")
    flag_modified(tournament, "bracket")
    db.commit()
    await manager.broadcast({"type": "tournament_updated", "tournament_id": tournament_id})
    return {"status": "groups"}


@router.post("/{tournament_id}/ffa-advance")
async def ffa_advance_round(
    tournament_id: int,
    body: FFAAdvance,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    """Create the next FFA round with the top N players from the current round."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament or not tournament.bracket:
        raise HTTPException(status_code=404, detail="Tournament not found")
    
    config = tournament.config or {}
    if config.get("bracket_type") != "ffa":
        raise HTTPException(status_code=400, detail="Not an FFA tournament")
    
    bracket = list(tournament.bracket)
    # Find latest round matches
    max_r = max(m["id"]["r"] for m in bracket)
    current_matches = [m for m in bracket if m["id"]["r"] == max_r and m["id"]["s"] == 1]
    
    if not current_matches:
        raise HTTPException(status_code=404, detail="Current round not found")
        
    lower_is_better = config.get("lower_score_is_better", False)
    all_player_scores = []
    
    for m in current_matches:
        scores = m.get("score", [])
        p_list = m.get("p", [])
        
        valid_players = [p for p in p_list if p != 0]
        if not valid_players:
            continue
            
        if not scores or len(scores) < len(p_list) or any(scores[i] is None for i, p in enumerate(p_list) if p != 0):
            raise HTTPException(status_code=400, detail="Tous les scores doivent être renseignés avant d'avancer")
            
        for i, p in enumerate(p_list):
            if p != 0:
                all_player_scores.append((p, scores[i]))
                
    if not all_player_scores:
        raise HTTPException(status_code=400, detail="Aucun joueur à avancer")
    if body.keep_count < 1:
        raise HTTPException(status_code=400, detail="Il faut garder au moins 2 joueurs pour la manche suivante")

    if body.per_match:
        # Top N of every match (lobby), in match order then rank order
        advancing_players = []
        for m in sorted(current_matches, key=lambda x: x["id"]["m"]):
            ranked = [(p, m["score"][i]) for i, p in enumerate(m.get("p", [])) if p != 0]
            ranked.sort(key=lambda x: x[1], reverse=not lower_is_better)
            advancing_players.extend(p for p, _ in ranked[:body.keep_count])
    else:
        all_player_scores.sort(key=lambda x: x[1], reverse=not lower_is_better)
        advancing_players = [p for p, s in all_player_scores[:body.keep_count]]
    if len(advancing_players) < 2:
        # one player left is the winner: "Terminer" ends the free-for-all instead
        raise HTTPException(status_code=400, detail="Il faut garder au moins 2 joueurs pour la manche suivante")
    if len(advancing_players) >= len(all_player_scores):
        raise HTTPException(status_code=400, detail="La manche suivante doit éliminer au moins un joueur")

    # Create next round matches
    group_size = int(config.get("ffa_group_size", len(advancing_players))) or len(advancing_players)
    if group_size < 2:
        group_size = 2
        
    next_r = max_r + 1
    start_i = 0
    for m_idx, size in enumerate(split_sizes(len(advancing_players), group_size), start=1):
        players = advancing_players[start_i:start_i + size]
        start_i += size
        # For FFA, we pad with 0s if they want to retain the visual slots, but we can just use the actual list.
        bracket.append({
            "id": {"s": 1, "r": next_r, "m": m_idx},
            "p": players,
            "score": []
        })
        
    tournament.bracket = bracket
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(tournament, "bracket")
    db.commit()
    
    await manager.broadcast({"type": "ffa_advanced", "tournament_id": tournament_id, "round": next_r})
    return {"status": "advanced", "round": next_r, "players": len(advancing_players)}


@router.post("/{tournament_id}/ffa-rollback")
async def ffa_rollback_round(
    tournament_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    """Delete the latest FFA round and rollback to the previous round."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament or not tournament.bracket:
        raise HTTPException(status_code=404, detail="Tournament not found")
    
    config = tournament.config or {}
    if config.get("bracket_type") != "ffa":
        raise HTTPException(status_code=400, detail="Not an FFA tournament")
        
    bracket = list(tournament.bracket)
    if not bracket:
        raise HTTPException(status_code=400, detail="Empty bracket")
        
    max_r = max(m["id"]["r"] for m in bracket)
    if max_r <= 1:
        raise HTTPException(status_code=400, detail="Cannot rollback the first round")
        
    new_bracket = [m for m in bracket if m["id"]["r"] < max_r]
    
    tournament.bracket = new_bracket
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(tournament, "bracket")
    db.commit()
    
    await manager.broadcast({"type": "ffa_rolled_back", "tournament_id": tournament_id, "round": max_r - 1})
    return {"status": "rolled_back", "round": max_r - 1}


@router.post("/{tournament_id}/ffa-finish")
async def ffa_finish(
    tournament_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(auth.get_current_admin)
):
    """Mark an FFA tournament as DONE (admin declares final results)."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    tournament.status = "DONE"
    db.commit()
    await manager.broadcast({"type": "score_updated", "tournament_id": tournament_id, "done": True})
    return {"status": "done"}


@router.post("/{tournament_id}/retry-notifications")
async def retry_notifications(tournament_id: int, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Admin-only: Re-trigger AI notification generation for a closed tournament."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(404, "Tournament not found")
    if tournament.status != "CLOSED":
        raise HTTPException(400, "Tournament must be CLOSED")
    if not tournament.results:
        raise HTTPException(400, "No results to generate notifications from")

    config = tournament.config or {}
    use_teams = config.get("use_teams", False)
    _game_name = tournament.game.name if tournament.game else tournament.name

    # Get participant UIDs
    participants = db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament_id
    ).all()
    participant_uids = [p.user_id for p in participants]

    asyncio.create_task(_generate_tournament_notifications(
        tournament_id, tournament.name, _game_name, tournament.results, participant_uids, use_teams,
        bracket=tournament.bracket or [], config=config
    ))
    return {"status": "retrying"}


@router.get("/{tournament_id}/ai-prompt-preview")
async def ai_prompt_preview(tournament_id: int, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """Admin-only: Preview the full prompt that would be sent to Ollama for closing notifications."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(404, "Tournament not found")
    if not tournament.results:
        raise HTTPException(400, "No results available")

    config = tournament.config or {}
    use_teams = config.get("use_teams", False)
    _game_name = tournament.game.name if tournament.game else tournament.name
    bracket = tournament.bracket or []

    participants = db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament_id
    ).all()
    participant_uids = [p.user_id for p in participants]

    prompt = _build_closing_prompt(
        tournament.name, _game_name, tournament.results, participant_uids,
        use_teams, bracket, config, db
    )
    estimated_tokens = len(prompt.split()) * 1.3
    return {"prompt": prompt, "estimated_tokens": int(estimated_tokens)}

def _compute_standings(bracket, bracket_type, lower_is_better=False):
    """Return list of (rank, player_id) from the bracket data."""
    standings = []
    
    if bracket_type == "ffa":
        # FFA multi-round: rank by survival depth, then by placement within each round.
        # Players in the LAST round get the best ranks (1st, 2nd, 3rd...).
        # Players eliminated in earlier rounds are ranked after, ordered by:
        #   1) Elimination round descending (eliminated later = better)
        #   2) Their placement/score within that round (lower placement = better)
        max_r = max((m["id"]["r"] for m in bracket), default=0)

        # Collect all players per round across all matches
        round_matches = {}
        for m in bracket:
            r = m["id"]["r"]
            round_matches.setdefault(r, []).append(m)

        # Build: who is in each round, and who was eliminated after each round
        players_in_round = {}  # round -> set of player ids
        for r in sorted(round_matches.keys()):
            players = set()
            for m in round_matches[r]:
                for pid in m["p"]:
                    if pid and pid != 0:
                        players.add(pid)
            players_in_round[r] = players

        # For each round except the last, eliminated = in this round but NOT in next round
        eliminated_per_round = {}  # round -> [(pid, score)]
        for r in sorted(round_matches.keys()):
            if r == max_r:
                continue  # Last round players are survivors, not eliminated
            next_r = r + 1
            next_players = players_in_round.get(next_r, set())
            for m in round_matches[r]:
                scores = m.get("score", [])
                for i, pid in enumerate(m["p"]):
                    if pid and pid != 0 and pid not in next_players:
                        score = scores[i] if i < len(scores) else 0
                        eliminated_per_round.setdefault(r, []).append((pid, score))

        # Rank last-round players first
        current_rank = 0
        if max_r in round_matches:
            valid = []
            for m in round_matches[max_r]:
                paired = list(zip(m["p"], m.get("score", [])))
                valid.extend([(pid, s) for pid, s in paired if pid and pid != 0 and s and s > 0])
            # Same direction as ffa-advance and the interface: "lower score wins" decides it
            valid.sort(key=lambda x: x[1], reverse=not lower_is_better)
            prev_score = None
            for pid, score in valid:
                if score != prev_score:
                    current_rank += 1
                    prev_score = score
                standings.append((current_rank, pid))

        # Then rank eliminated players, latest elimination round first
        for r in sorted(eliminated_per_round.keys(), reverse=True):
            elim = eliminated_per_round[r]
            # Eliminated players: the better score before being cut ranks first
            elim.sort(key=lambda x: x[1], reverse=not lower_is_better)
            base_rank = current_rank + 1
            prev_score = None
            local_rank = base_rank - 1
            for pid, score in elim:
                if score != prev_score:
                    local_rank += 1
                    prev_score = score
                standings.append((local_rank, pid))
                current_rank = max(current_rank, local_rank)

        return standings

    
    if bracket_type == "round_robin":
        # Round robin: compute win totals
        win_counts = {}
        played_matches = {}  # Track which players have actually played a scored match
        for m in bracket:
            p0, p1 = m["p"][0], m["p"][1]
            s0, s1 = m.get("score", [0, 0])[0], m.get("score", [0, 0])[1]
            if p0: win_counts.setdefault(p0, 0)
            if p1: win_counts.setdefault(p1, 0)
            if s0 is None or s1 is None:
                continue
            # Check if this match has been scored (at least one non-zero score or a draw)
            match_scored = (s0 != 0 or s1 != 0) or (s0 == s1 and s0 != 0)
            if match_scored:
                if p0: played_matches[p0] = played_matches.get(p0, 0) + 1
                if p1: played_matches[p1] = played_matches.get(p1, 0) + 1
            w_idx = _winner_index(m, lower_is_better)
            if w_idx is not None and m["p"][w_idx]:
                win_counts[m["p"][w_idx]] += 1
        # Only rank players who have played at least one scored match
        active_players = {pid: w for pid, w in win_counts.items() if played_matches.get(pid, 0) > 0}
        sorted_players = sorted(active_players.items(), key=lambda x: x[1], reverse=True)
        prev_wins = None
        current_rank = 0
        for i, (pid, wins) in enumerate(sorted_players):
            if wins != prev_wins:
                current_rank += 1
                prev_wins = wins
            standings.append((current_rank, pid))
        return standings
    
    # Single/Double elim: rank ALL players based on elimination round
    max_wb = max((m["id"]["r"] for m in bracket if m["id"]["s"] == 1), default=0)
    has_lb = any(m["id"]["s"] == 2 for m in bracket)
    max_lb = max((m["id"]["r"] for m in bracket if m["id"]["s"] == 2), default=0) if has_lb else 0
    
    # In double_elim, the Grand Final is the last WB round (max_wb)
    # The "real" WB final is max_wb - 1
    wb_final_r = max_wb - 1 if bracket_type == "double_elim" else max_wb
    
    placed_ids = set()
    
    # --- Grand Final / Final ---
    final_r = max_wb  # For both single and double elim, the last WB match
    final = next((m for m in bracket if m["id"]["s"] == 1 and m["id"]["r"] == final_r and m["id"]["m"] == 1), None)
    
    if final:
        w_idx = _winner_index(final, lower_is_better)
        if w_idx is not None:
            l_idx = 1 - w_idx
            if final["p"][w_idx] and final["p"][w_idx] != 0:
                standings.append((1, final["p"][w_idx]))
                placed_ids.add(final["p"][w_idx])
            if final["p"][l_idx] and final["p"][l_idx] != 0:
                standings.append((2, final["p"][l_idx]))
                placed_ids.add(final["p"][l_idx])
    
    # --- 3rd place ---
    if bracket_type == "double_elim" and max_lb > 0:
        # LB final loser = 3rd
        lb_final = next((m for m in bracket if m["id"]["s"] == 2 and m["id"]["r"] == max_lb and m["id"]["m"] == 1), None)
        if lb_final:
            w_idx = _winner_index(lb_final, lower_is_better)
            if w_idx is not None:
                l_idx = 1 - w_idx
                loser_id = lb_final["p"][l_idx]
                if loser_id and loser_id != 0 and loser_id not in placed_ids:
                    standings.append((3, loser_id))
                    placed_ids.add(loser_id)
    elif bracket_type == "single_elim" and max_wb >= 2:
        # Semi-final losers = 3rd (ex-aequo)
        semis = [m for m in bracket if m["id"]["s"] == 1 and m["id"]["r"] == max_wb - 1]
        for semi in semis:
            w_idx = _winner_index(semi, lower_is_better)
            if w_idx is not None:
                l_idx = 1 - w_idx
                loser_id = semi["p"][l_idx]
                if loser_id and loser_id != 0 and loser_id not in placed_ids:
                    standings.append((3, loser_id))
                    placed_ids.add(loser_id)
    
    # --- Ranks 4+ : losers from earlier rounds ---
    if bracket_type == "single_elim":
        # Single elim: losers of round R get rank 2^(max_wb - R) + 1
        # E.g. 8-player bracket (max_wb=3): R1 losers→rank 5, R2 losers→rank 3 (already placed above)
        for r in range(max_wb - 2, 0, -1):  # From quarter-finals down to R1
            rank = 2 ** (max_wb - r) + 1  # R1 of 8-bracket: 2^(3-1)+1 = 5
            round_matches = [m for m in bracket if m["id"]["s"] == 1 and m["id"]["r"] == r]
            for match in round_matches:
                w_idx = _winner_index(match, lower_is_better)
                if w_idx is not None:
                    l_idx = 1 - w_idx
                    loser_id = match["p"][l_idx]
                    if loser_id and loser_id != 0 and loser_id not in placed_ids:
                        standings.append((rank, loser_id))
                        placed_ids.add(loser_id)
    
    elif bracket_type == "double_elim" and max_lb > 0:
        # Double elim: rank by LB elimination round (later = better rank)
        # LB losers from later rounds get better ranks
        # Walk LB rounds from max_lb-1 down to 1
        current_rank = max(r for r, _ in standings) + 1 if standings else 4
        
        for lb_r in range(max_lb - 1, 0, -1):
            lb_matches = [m for m in bracket if m["id"]["s"] == 2 and m["id"]["r"] == lb_r]
            round_losers = []
            for match in lb_matches:
                w_idx = _winner_index(match, lower_is_better)
                if w_idx is not None:
                    l_idx = 1 - w_idx
                    loser_id = match["p"][l_idx]
                    if loser_id and loser_id != 0 and loser_id not in placed_ids:
                        round_losers.append(loser_id)
            if round_losers:
                for lid in round_losers:
                    standings.append((current_rank, lid))
                    placed_ids.add(lid)
                current_rank += len(round_losers)
    
    return standings


def _compute_projected_standings(tournament, db):
    """Single source of truth: compute projected points for all participants."""
    config = tournament.config or {}
    bracket = tournament.bracket or []
    bracket_type = config.get("bracket_type", "single_elim")
    use_teams = config.get("use_teams", False)
    lower_is_better = config.get("lower_score_is_better", False)
    pts_winner = config.get("pts_winner", 1.5)
    pts_second = config.get("pts_second", 1.3)
    pts_third = config.get("pts_third", 1.0)
    pts_participation = config.get("pts_participation", 1.0)
    pts_per_match = config.get("pts_per_match", config.get("pts_per_goal", 0.5))
    ppw = tournament.points_per_win or 3

    if not bracket:
        participants = db.query(models.TournamentParticipant).filter(
            models.TournamentParticipant.tournament_id == tournament.id
        ).all()
        users = db.query(models.User).filter(models.User.id.in_([p.user_id for p in participants])).all()
        user_map = {u.id: u.username for u in users}
        return [{"rank": None, "entity_id": p.user_id, "name": user_map.get(p.user_id, f"#{p.user_id}"),
                 "placement_pts": 0, "participation_pts": 0, "score_pts": 0,
                 "total": 0, "per_member": 0, "member_count": 1, "team_name": None, "wins": 0
                 } for p in participants]

    # Step 1: Compute wins + cumulated scores from bracket
    wins = {}
    cumulated_scores = {}  # entity_id -> total raw score
    matches_played = {}  # match count per entity
    for m in bracket:
        p = m.get("p", [])
        s = m.get("score", [])
        if 0 in p:
            continue
        has_scores = any(v is not None and v > 0 for v in s)
        for i, pid in enumerate(p):
            if pid and pid != 0:
                wins.setdefault(pid, 0)
                cumulated_scores.setdefault(pid, 0)
                matches_played.setdefault(pid, 0)
                if has_scores and i < len(s):
                    val = s[i] if s[i] is not None else 0
                    cumulated_scores[pid] += max(0, val)
                    matches_played[pid] += 1
        if bracket_type != "ffa" and len(s) >= 2 and s[0] is not None and s[1] is not None and s[0] != s[1]:
            w_idx = (0 if s[0] < s[1] else 1) if lower_is_better else (0 if s[0] > s[1] else 1)
            w_id = p[w_idx] if w_idx < len(p) else None
            if w_id and w_id != 0:
                wins[w_id] = wins.get(w_id, 0) + 1

    # Normalize cumulated scores → score bonus
    score_bonus = {}
    if bracket_type == "ffa":
        # FFA: normalize per-match separately, then sum
        # Wait, the normalization should be per-match because each match in a round is separate!
        # Actually, if we do it per-round it's fine, but per-match is more accurate for FFA groups.
        # Let's just normalize per match.
        for m in bracket:
            if m["id"]["s"] != 1: continue
            rp = m.get("p", [])
            rs = m.get("score", [])
            if not any(v is not None and v > 0 for v in rs):
                continue
            round_data = [(pid, rs[i]) for i, pid in enumerate(rp)
                          if pid and pid != 0 and i < len(rs) and rs[i] is not None and rs[i] > 0]
            if not round_data:
                continue
            round_scores = [s for _, s in round_data]
            min_rs = min(round_scores)
            max_rs = max(round_scores)
            rng = max_rs - min_rs
            for pid, sc in round_data:
                if rng > 0:
                    normalized = (max_rs - sc) / rng
                else:
                    normalized = 1.0
                score_bonus[pid] = round(score_bonus.get(pid, 0) + pts_per_match * (1 + normalized), 1)
    else:
        # Non-FFA: single-pool normalization
        # A total of 0 is the best one when the lower score wins (once a match is played), the worst otherwise
        def counts(eid, cs):
            return matches_played.get(eid, 0) > 0 if lower_is_better else cs > 0
        all_cs = [cs for eid, cs in cumulated_scores.items() if counts(eid, cs)] or [0]
        min_cs = min(all_cs)
        max_cs = max(all_cs)
        score_range = max_cs - min_cs
        for eid, cs in cumulated_scores.items():
            if not counts(eid, cs):
                score_bonus[eid] = 0
            elif score_range > 0:
                if lower_is_better:
                    normalized = (max_cs - cs) / score_range
                else:
                    normalized = (cs - min_cs) / score_range
                score_bonus[eid] = round(pts_per_match * (1 + normalized), 1)
            else:
                score_bonus[eid] = pts_per_match * 2  # everyone equal → full bonus

    # Step 2: Bracket-based placement for elimination formats
    bracket_standings = _compute_standings(bracket, bracket_type, lower_is_better)
    bracket_rank_map = {eid: rank for rank, eid in bracket_standings}

    # Step 3: Rank all entities by competitive score
    all_entities = set(list(wins.keys()) + list(score_bonus.keys()))
    ranked = []
    for eid in all_entities:
        w = wins.get(eid, 0)
        sb = score_bonus.get(eid, 0)
        rank_score = w * ppw + sb  # Keep full precision to avoid artificial ties
        ranked.append({"entity_id": eid, "wins": w, "score_bonus": sb, "rank_score": rank_score,
                       "matches_played": matches_played.get(eid, 0),
                       "cumulated_score": cumulated_scores.get(eid, 0)})
    ranked.sort(key=lambda x: x["rank_score"], reverse=True)

    placement_map = {1: pts_winner, 2: pts_second, 3: pts_third}
    team_map = config.get("_team_map", {})

    # Team member counts — optimized to query all counts in 2 SQL queries instead of N
    team_member_counts = {}
    if use_teams:
        from sqlalchemy import func
        teams_db = db.query(models.TournamentTeam).filter(
            models.TournamentTeam.tournament_id == tournament.id).all()
        for t in teams_db:
            team_member_counts[-t.id] = 1
            
        counts = db.query(
            models.TournamentTeamMember.team_id, 
            func.count(models.TournamentTeamMember.user_id)
        ).join(
            models.TournamentTeam, 
            models.TournamentTeam.id == models.TournamentTeamMember.team_id
        ).filter(
            models.TournamentTeam.tournament_id == tournament.id
        ).group_by(models.TournamentTeamMember.team_id).all()
        
        for team_id, count in counts:
            team_member_counts[-team_id] = max(count, 1)

    # Collect all user IDs to pre-fetch usernames in a single query
    participants = db.query(models.TournamentParticipant).filter(
        models.TournamentParticipant.tournament_id == tournament.id).all()
    user_ids = [entry["entity_id"] for entry in ranked if not (use_teams and entry["entity_id"] < 0)]
    if not use_teams:
        for p in participants:
            user_ids.append(p.user_id)
            
    users_cache = {}
    if user_ids:
        users_db = db.query(models.User).filter(models.User.id.in_(user_ids)).all()
        users_cache = {u.id: u.username for u in users_db}

    # Step 4: Build results with ex-aequo support
    # Compute dense competition ranks (1,1,2,2,3...) based on rank_score
    exaequo_ranks = []
    prev_score = None
    current_rank = 0
    for i, entry in enumerate(ranked):
        if entry["rank_score"] != prev_score:
            current_rank += 1
            prev_score = entry["rank_score"]
        exaequo_ranks.append(current_rank)

    # Groups + knockout: players who did not qualify rank behind everybody placed in the knockout
    ko_rank_offset = 0
    if config.get("stage") == "knockout" and bracket_rank_map:
        ko_rank_offset = max(bracket_rank_map.values())
        outside = [e for e in ranked if e["entity_id"] not in bracket_rank_map]
        dense, prev, current = {}, None, 0
        for e in outside:
            if e["rank_score"] != prev:
                current += 1
                prev = e["rank_score"]
            dense[e["entity_id"]] = current
        exaequo_ranks = [dense.get(e["entity_id"], 0) for e in ranked]

    results = []
    for i, entry in enumerate(ranked):
        eid = entry["entity_id"]
        mp = entry["matches_played"]
        has_explicit_rank = eid in bracket_rank_map
        
        # Rank and placement points
        if mp > 0 or has_explicit_rank:
            rank = bracket_rank_map.get(eid, exaequo_ranks[i] + ko_rank_offset)
            placement_pts = placement_map.get(rank, 0)
        else:
            rank = None
            placement_pts = 0
            
        score_pts = round(entry["score_bonus"], 1) if mp > 0 else 0
        participation = round(pts_participation * mp, 1)  # Strictly matches played
        total = round(placement_pts + participation + score_pts, 1)
        
        if use_teams and eid < 0:
            name = team_map.get(str(eid), f"Team #{abs(eid)}")
        else:
            name = users_cache.get(eid, f"#{eid}")
            
        member_count = team_member_counts.get(eid, 1) if use_teams else 1
        per_member = total  # No division — each member gets full team points
        results.append({
            "rank": rank, "entity_id": eid, "name": name, "wins": entry["wins"],
            "placement_pts": placement_pts, "participation_pts": participation,
            "score_pts": score_pts, "total": total, "per_member": per_member,
            "member_count": member_count, "team_name": name if (use_teams and eid < 0) else None,
            "matches_played": mp, "pts_per_match": pts_per_match,
            "cumulated_score": entry["cumulated_score"]
        })

    results.sort(key=lambda x: (x["rank"] if x["rank"] else 999, -x["total"]))

    # Include participants not in bracket
    placed_eids = {r["entity_id"] for r in results}
    if not use_teams:
        for p in participants:
            if p.user_id not in placed_eids:
                name = users_cache.get(p.user_id, f"#{p.user_id}")
                results.append({
                    "rank": None, "entity_id": p.user_id,
                    "name": name,
                    "wins": 0, "placement_pts": 0, "participation_pts": 0,
                    "score_pts": 0, "total": 0, "per_member": 0,
                    "member_count": 1, "team_name": None,
                    "matches_played": 0, "pts_per_match": pts_per_match, "cumulated_score": 0
                })
    return results


@router.get("/{tournament_id}/standings")
def get_tournament_standings(tournament_id: int, db: Session = Depends(database.get_db)):
    """Single source of truth for projected standings. Public endpoint."""
    tournament = db.query(models.Tournament).filter(models.Tournament.id == tournament_id).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if tournament.status == "CLOSED" and tournament.results:
        # Augment stored results with per_member/member_count for frontend
        config = tournament.config or {}
        use_teams = config.get("use_teams", False)
        results = []
        team_member_counts = {}
        if use_teams:
            from sqlalchemy import func
            teams_db = db.query(models.TournamentTeam).filter(
                models.TournamentTeam.tournament_id == tournament_id).all()
            for t in teams_db:
                team_member_counts[-t.id] = 1
                
            counts = db.query(
                models.TournamentTeamMember.team_id, 
                func.count(models.TournamentTeamMember.user_id)
            ).join(
                models.TournamentTeam, 
                models.TournamentTeam.id == models.TournamentTeamMember.team_id
            ).filter(
                models.TournamentTeam.tournament_id == tournament_id
            ).group_by(models.TournamentTeamMember.team_id).all()
            
            for team_id, count in counts:
                team_member_counts[-team_id] = max(count, 1)
        for r in tournament.results:
            entry = dict(r)
            eid = entry.get("entity_id")
            # Sanitize floating-point artifacts from legacy data
            for k in ("total", "placement_pts", "participation_pts", "score_pts"):
                if k in entry:
                    entry[k] = round(entry[k], 1)
            mc = team_member_counts.get(eid, 1) if use_teams else 1
            entry.setdefault("member_count", mc)
            entry.setdefault("per_member", round(entry.get("total", 0) / mc, 1))
            entry.setdefault("wins", 0)
            results.append(entry)
        return {"status": "closed", "standings": results}
    if tournament.status in ("RUNNING", "DONE"):
        standings = _compute_projected_standings(tournament, db)
        return {"status": "live", "standings": standings}
    return {"status": "open", "standings": []}
