from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from .. import models, database, auth
import os
from .tournaments import _compute_projected_standings
from ..visibility import visible_tournaments

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

DATA_DIR = os.path.dirname(os.getenv("DATABASE_PATH", "/app/data/alanbix.db"))
INFO_FILES_DIR = os.path.join(DATA_DIR, "info_files")

@router.get("/stats")
def get_stats(db: Session = Depends(database.get_db)):
    """Public endpoint — no auth required (for spectator mode)."""
    tournaments_count = visible_tournaments(db).count()
    users_count = db.query(models.User).count()
    games_count = db.query(models.Game).count()
    active_tournaments = visible_tournaments(db).filter(models.Tournament.status == "RUNNING").count()
    
    # Leaderboard: DB points + live projected points from RUNNING tournaments
    all_users = db.query(models.User).all()
    user_pts = {u.id: {"username": u.username, "points": u.points or 0, "team_name": u.team_name, "avatar_url": u.avatar_url, "avatar_shape": u.avatar_shape} for u in all_users}
    
    # Add live points from running tournaments
    running = visible_tournaments(db).filter(models.Tournament.status.in_(["RUNNING", "DONE"])).all()
    for t in running:
        config = t.config or {}
        use_teams = config.get("use_teams", False)
        standings = _compute_projected_standings(t, db)
        if use_teams:
            teams_db = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == t.id).all()
            if teams_db:
                team_ids = [team.id for team in teams_db]
                all_members = db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id.in_(team_ids)).all()
                members_by_team = {}
                for mem in all_members:
                    members_by_team.setdefault(mem.team_id, []).append(mem.user_id)
                for team in teams_db:
                    entity_id = -team.id
                    entry = next((item for item in standings if item["entity_id"] == entity_id), None)
                    if entry and entry["total"] > 0:
                        for uid in members_by_team.get(team.id, []):
                            if uid in user_pts:
                                user_pts[uid]["points"] += entry["total"]
        else:
            for entry in standings:
                eid = entry["entity_id"]
                if eid > 0 and eid in user_pts and entry["total"] > 0:
                    user_pts[eid]["points"] += entry["total"]
    
    leaderboard = [{"username": v["username"], "points": round(v["points"], 1), "team_name": v["team_name"], "avatar_url": v.get("avatar_url"), "avatar_shape": v.get("avatar_shape")} 
                   for v in user_pts.values() if v["points"] > 0]
    leaderboard.sort(key=lambda x: x["points"], reverse=True)
    
    # Compute competition ranks for leaderboard (1, 1, 3...)
    prev_pts = None
    for i, entry in enumerate(leaderboard):
        if entry["points"] != prev_pts:
            current_rank = i + 1
            prev_pts = entry["points"]
        entry["rank"] = current_rank
    
    leaderboard = leaderboard[:10]
    
    # Participation counts (optimized using group by and in_ query)
    top_usernames = [entry["username"] for entry in leaderboard]
    user_id_map = {u.username: u.id for u in all_users if u.username in top_usernames}
    
    from sqlalchemy import func
    participation_counts = {}
    if user_id_map:
        counts = db.query(
            models.TournamentParticipant.user_id,
            func.count(models.TournamentParticipant.id)
        ).filter(
            models.TournamentParticipant.user_id.in_(user_id_map.values())
        ).group_by(models.TournamentParticipant.user_id).all()
        for uid, cnt in counts:
            participation_counts[uid] = cnt
            
    for entry in leaderboard:
        uid = user_id_map.get(entry["username"])
        entry["participations"] = participation_counts.get(uid, 0)
    
    # Get event name from system config
    event_config = db.query(models.SystemConfig).filter(models.SystemConfig.key == "event_name").first()
    event_name = event_config.value if event_config else "Alanbix LAN"

    # Team scoring mode
    team_mode_config = db.query(models.SystemConfig).filter(models.SystemConfig.key == "team_scoring_mode").first()
    team_scoring_mode = team_mode_config.value if team_mode_config else "weighted"

    # Lan multilingual i18n configs
    multilang_config = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_multilingual").first()
    lan_multilingual = multilang_config.value if multilang_config is not None else False
    if isinstance(lan_multilingual, str):
        lan_multilingual = lan_multilingual.lower() == "true"

    default_lang_config = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_default_language").first()
    lan_default_language = default_lang_config.value if default_lang_config else "fr"

    ssids_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_wifi_ssids").first()
    lan_wifi_ssids = []
    if ssids_cfg and ssids_cfg.value:
        val = ssids_cfg.value
        lan_wifi_ssids = val if isinstance(val, list) else [s.strip() for s in str(val).split(",") if s.strip()]

    return {
        "tournaments": tournaments_count,
        "players": users_count,
        "games": games_count,
        "active": active_tournaments,
        "leaderboard": leaderboard,
        "event_name": event_name,
        "team_scoring_mode": team_scoring_mode,
        "lan_multilingual": lan_multilingual,
        "lan_default_language": lan_default_language,
        "lan_wifi_ssids": lan_wifi_ssids
    }


@router.get("/team-leaderboard")
def get_team_leaderboard(db: Session = Depends(database.get_db)):
    """Public endpoint — team leaderboard grouped by User.team_name."""
    from sqlalchemy import func
    
    # Get team scoring mode preference
    mode_config = db.query(models.SystemConfig).filter(models.SystemConfig.key == "team_scoring_mode").first()
    mode = mode_config.value if mode_config else "weighted"
    
    # Build live points per user (DB + running tournaments)
    all_users_q = db.query(models.User).filter(
        models.User.team_name.isnot(None),
        models.User.team_name != ""
    ).all()
    
    # Compute live pts per user_id
    live_pts = {}
    running = visible_tournaments(db).filter(models.Tournament.status.in_(["RUNNING", "DONE"])).all()
    for t in running:
        config = t.config or {}
        use_teams_t = config.get("use_teams", False)
        standings = _compute_projected_standings(t, db)
        if use_teams_t:
            teams_db = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == t.id).all()
            if teams_db:
                team_ids = [team.id for team in teams_db]
                all_members = db.query(models.TournamentTeamMember).filter(models.TournamentTeamMember.team_id.in_(team_ids)).all()
                members_by_team = {}
                for mem in all_members:
                    members_by_team.setdefault(mem.team_id, []).append(mem.user_id)
                for team_t in teams_db:
                    entity_id = -team_t.id
                    entry = next((item for item in standings if item["entity_id"] == entity_id), None)
                    if entry and entry["total"] > 0:
                        for uid in members_by_team.get(team_t.id, []):
                            live_pts[uid] = live_pts.get(uid, 0) + entry["total"]
        else:
            for entry in standings:
                eid = entry["entity_id"]
                if eid > 0 and entry["total"] > 0:
                    live_pts[eid] = live_pts.get(eid, 0) + entry["total"]
    
    # Group by team_name with combined pts
    teams = {}
    for u in all_users_q:
        tn = u.team_name.strip()
        if not tn:
            continue
        if tn not in teams:
            teams[tn] = {"members": [], "total_points": 0}
        total_u = round((u.points or 0) + live_pts.get(u.id, 0), 1)
        teams[tn]["members"].append({"username": u.username, "points": total_u})
        teams[tn]["total_points"] += total_u
    
    # Build result
    result = []
    for team_name, data in teams.items():
        count = len(data["members"])
        total = round(data["total_points"], 1)
        avg = round(total / count, 1) if count > 0 else 0
        score = round(avg if mode == "weighted" else total, 1)
        result.append({
            "team_name": team_name,
            "total_points": total,
            "avg_points": avg,
            "score": score,
            "member_count": count,
            "members": data["members"]
        })
    result.sort(key=lambda x: x["score"], reverse=True)
    
    # Compute competition ranks
    prev_score = None
    for i, entry in enumerate(result):
        if entry["score"] != prev_score:
            current_rank = i + 1
            prev_score = entry["score"]
        entry["rank"] = current_rank
        
    return result


@router.get("/info")
def get_info_page(db: Session = Depends(database.get_db)):
    """Public endpoint — serves info page content (markdown)."""
    content_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "info_page_content").first()
    spectator_cfg = db.query(models.SystemConfig).filter(models.SystemConfig.key == "info_spectator_content").first()
    return {
        "content": content_cfg.value if content_cfg else "",
        "spectator_content": spectator_cfg.value if spectator_cfg else ""
    }


# --- Info Page File Manager (AXE-13) ---

def _sanitize_filename(name: str) -> str:
    """Sanitize filename: keep alphanums, dots, hyphens, underscores."""
    import re
    name = name.strip().replace(" ", "_")
    name = re.sub(r'[^\w.\-]', '', name)
    return name or "file"


@router.get("/info/files")
def list_info_files():
    """Public — list uploaded files with name, size, date."""
    os.makedirs(INFO_FILES_DIR, exist_ok=True)
    files = []
    for fname in sorted(os.listdir(INFO_FILES_DIR)):
        fpath = os.path.join(INFO_FILES_DIR, fname)
        if os.path.isfile(fpath):
            stat = os.stat(fpath)
            files.append({
                "name": fname,
                "size": stat.st_size,
                "modified": stat.st_mtime,
                "url": f"/data/info_files/{fname}"
            })
    return files


@router.post("/info/files/upload")
async def upload_info_file(
    file: UploadFile = File(...),
    admin: models.User = Depends(auth.get_current_admin)
):
    """Admin — upload a file (max 100MB)."""
    os.makedirs(INFO_FILES_DIR, exist_ok=True)
    
    content = await file.read()
    if len(content) > 100 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 100 MB)")
    
    safe_name = _sanitize_filename(file.filename or "upload")
    filepath = os.path.join(INFO_FILES_DIR, safe_name)
    
    # Avoid overwriting: append counter if exists
    if os.path.exists(filepath):
        base, ext = os.path.splitext(safe_name)
        counter = 1
        while os.path.exists(filepath):
            safe_name = f"{base}_{counter}{ext}"
            filepath = os.path.join(INFO_FILES_DIR, safe_name)
            counter += 1
    
    with open(filepath, "wb") as f:
        f.write(content)
    
    return {
        "name": safe_name,
        "size": len(content),
        "url": f"/data/info_files/{safe_name}"
    }


@router.delete("/info/files/{filename}")
def delete_info_file(
    filename: str,
    admin: models.User = Depends(auth.get_current_admin)
):
    """Admin — delete a file."""
    safe_name = _sanitize_filename(filename)
    filepath = os.path.join(INFO_FILES_DIR, safe_name)
    if not os.path.isfile(filepath):
        raise HTTPException(404, "File not found")
    os.remove(filepath)
    return {"status": "deleted", "name": safe_name}


@router.delete("/info/files")
def nuke_info_files(
    admin: models.User = Depends(auth.get_current_admin)
):
    """Admin — delete ALL info files."""
    os.makedirs(INFO_FILES_DIR, exist_ok=True)
    count = 0
    for fname in os.listdir(INFO_FILES_DIR):
        fpath = os.path.join(INFO_FILES_DIR, fname)
        if os.path.isfile(fpath):
            os.remove(fpath)
            count += 1
    return {"status": "nuked", "deleted": count}



@router.get("/matches-to-play")
def matches_to_play(db: Session = Depends(database.get_db)):
    """For the projector: the matches the players are called to now, and the server each is played on when
    it has one. Public, like the brackets it is read from. One match per player: in a championship, where
    every match is known from the start, only each player's next one is listed."""
    from .. import lancommander as lc
    from .. import lancommander_servers as servers

    rows = {}
    if lc.is_enabled(lc.get_config(db)):
        rows = {(row.tournament_id, row.section, row.round, row.number): row
                for row in db.query(models.LanCommanderMatchServer).all()}
    matches = []
    tournaments = visible_tournaments(db).filter(models.Tournament.status == "RUNNING").order_by(models.Tournament.id).all()
    for tournament in tournaments:
        bracket = tournament.bracket if isinstance(tournament.bracket, list) else []
        ready = [m for m in bracket if isinstance(m, dict) and servers.is_ready(m, bracket)]

        def order(match):
            section, round_number, number = servers.match_key(match)
            # A match that already has its server is being played: it comes first
            return ((tournament.id, section, round_number, number) not in rows, round_number, section, number)

        called = set()
        for match in sorted(ready, key=order):
            facts = servers.match_facts(db, tournament, match)
            players = set(facts["user_ids"])
            if players & called:
                continue
            called |= players
            section, round_number, number = servers.match_key(match)
            row = rows.get((tournament.id, section, round_number, number))
            server = None
            if row and row.status == "running":
                server = {"name": row.name or "", "address": f"{row.host}:{row.port}" if row.port else row.host}
            matches.append({
                "tournament_id": tournament.id, "tournament": tournament.name or "",
                "game": tournament.game.name if tournament.game else "",
                "s": section, "r": round_number, "m": number, "label": facts["match"], "server": server,
            })
    return {"matches": matches[:60]}
