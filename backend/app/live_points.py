"""Points a player would get from tournaments that are running or finished but not closed yet.

The leaderboard, the team leaderboard and the players list add them to the points stored at close,
so every page shows the same total while tournaments are still going."""
from . import models
from .visibility import visible_tournaments


def projected_points_by_user(db) -> dict:
    """user_id -> projected points from RUNNING and DONE tournaments (closed ones are already in User.points)."""
    from .routers.tournaments import _compute_projected_standings

    live = {}
    for t in visible_tournaments(db).filter(models.Tournament.status.in_(["RUNNING", "DONE"])).all():
        standings = _compute_projected_standings(t, db)
        if (t.config or {}).get("use_teams", False):
            teams = db.query(models.TournamentTeam).filter(models.TournamentTeam.tournament_id == t.id).all()
            if not teams:
                continue
            members = db.query(models.TournamentTeamMember).filter(
                models.TournamentTeamMember.team_id.in_([team.id for team in teams])).all()
            by_team = {}
            for m in members:
                by_team.setdefault(m.team_id, []).append(m.user_id)
            for team in teams:
                entry = next((s for s in standings if s["entity_id"] == -team.id), None)
                if entry and entry["total"] > 0:
                    for uid in by_team.get(team.id, []):
                        live[uid] = live.get(uid, 0) + entry["total"]
        else:
            for entry in standings:
                eid = entry["entity_id"]
                if eid > 0 and entry["total"] > 0:
                    live[eid] = live.get(eid, 0) + entry["total"]
    return live
