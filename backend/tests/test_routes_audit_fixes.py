"""Cheater tests for the flaws found by the 2026-12-22 audit of the server routes (fixed in 1.57.4).

Each test has one player try to reach what belongs to another, and fails on the code before the fix."""
import asyncio
import io
import time
from datetime import timedelta

import pytest
from fastapi import HTTPException
from PIL import Image

from app import auth, models
from app.auth import get_current_user
from app.clock import utcnow
from app.link_preview import _public_ip, extract_link_preview


@pytest.fixture(autouse=True)
def _forget_presence():
    """get_current_user marks accounts online; later tests expect nobody online."""
    yield
    from app.database import ACTIVE_USERS
    ACTIVE_USERS.clear()
from app.main import app


@pytest.fixture
def as_user(client, db_session):
    """as_user("Player1") makes the following requests come from that account."""
    def switch(name):
        u = db_session.query(models.User).filter_by(username=name).first()
        app.dependency_overrides[get_current_user] = lambda: u
        return u
    return switch


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "blue").save(buf, "PNG")
    return buf.getvalue()


# --- Private and team messages -------------------------------------------------

def test_reply_cannot_quote_another_conversation(client, db_session, as_user):
    p1, p2 = as_user("Player1"), as_user("Player2")
    as_user("Player1")
    secret = client.post(f"/players/messages/{p2.id}", json={"content": "PRIVATE-1-2"}).json()["id"]

    p3 = as_user("Player3")
    r = client.post(f"/players/messages/{p1.id}", json={"content": "hi", "reply_to_id": secret})
    assert r.status_code == 404
    assert "PRIVATE-1-2" not in r.text

    # A row stored before the fix never shows the quoted text
    old = models.PrivateMessage(sender_id=p3.id, receiver_id=p1.id, content="x", reply_to_id=secret)
    db_session.add(old)
    db_session.commit()
    assert "PRIVATE-1-2" not in client.get(f"/players/messages/{p1.id}").text

    # Replying inside one's own conversation still works
    as_user("Player2")
    r = client.post(f"/players/messages/{p1.id}", json={"content": "answer", "reply_to_id": secret})
    assert r.status_code == 200 and r.json()["message"]["reply_to_data"]["id"] == secret


def test_new_team_member_does_not_read_older_team_messages(client, db_session, as_user):
    for name in ("Player1", "Player2"):
        as_user(name)
        assert client.put("/me/profile", json={"team_name": "Red"}).status_code == 200
    as_user("Player1")
    first = client.post("/players/group/send", json={"content": "OLD-PLAN", "channel_type": "team", "team_names": ["Red"]}).json()["id"]

    time.sleep(0.01)
    as_user("Player3")
    assert client.get("/players/group/channel/team:Red").status_code == 403
    client.put("/me/profile", json={"team_name": "Red"})
    r = client.get("/players/group/channel/team:Red")
    assert r.status_code == 200 and "OLD-PLAN" not in r.text
    assert "OLD-PLAN" not in client.get("/players/group/channels").text
    r = client.post("/players/group/send", json={"content": "hi", "channel_type": "team", "team_names": ["Red"], "reply_to_id": first})
    assert r.status_code == 404

    # Older members still see the history, and the new member sees what follows
    as_user("Player2")
    client.post("/players/group/send", json={"content": "NEW-PLAN", "channel_type": "team", "team_names": ["Red"]})
    assert "OLD-PLAN" in client.get("/players/group/channel/team:Red").text
    as_user("Player3")
    assert "NEW-PLAN" in client.get("/players/group/channel/team:Red").text


def test_profile_rejects_bad_values(client, as_user):
    as_user("Player1")
    assert client.put("/me/profile", json={"team_name": {"a": 1}}).status_code == 400
    assert client.put("/me/profile", json={"avatar_shape": "x" * 5000}).status_code == 400
    assert client.put("/me/profile", json={"team_name": "T" * 500}).json()["team_name"] == "T" * 50


# --- Avatars --------------------------------------------------------------------

def test_avatar_page_is_refused_and_extension_comes_from_the_image(client, as_user, tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "alanbix.db"))
    as_user("Player1")
    page = b"<html><script>alert(1)</script></html>"
    r = client.post("/me/avatar", files={"file": ("x.html", page, "image/png")})
    assert r.status_code == 400

    r = client.post("/me/avatar", files={"file": ("x.html", _png(), "image/png")})
    assert r.status_code == 200
    assert r.json()["avatar_url"].split("?")[0].endswith("_avatar.png")
    assert not list((tmp_path / "avatars").glob("*.html"))


def test_uploaded_files_are_never_run_as_pages(client):
    r = client.get("/data/avatars/1_avatar.html")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert "sandbox" in r.headers.get("content-security-policy", "")


# --- Link previews --------------------------------------------------------------

@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "::ffff:127.0.0.1", "fd00::1"])
def test_link_preview_refuses_internal_addresses(address):
    assert not _public_ip(address)
    host = f"[{address}]" if ":" in address else address
    assert asyncio.run(extract_link_preview(f"http://{host}:8/admin")) is None


def test_link_preview_accepts_public_addresses():
    assert _public_ip("93.184.215.14") and _public_ip("2606:4700::1111")


# --- Tournament teams -----------------------------------------------------------

def _team_tournament(db, status):
    t = models.Tournament(name="Cup", status=status, config={"use_teams": True})
    db.add(t)
    db.commit()
    for name in ("Player1", "Player2"):
        u = db.query(models.User).filter_by(username=name).first()
        db.add(models.TournamentParticipant(tournament_id=t.id, user_id=u.id))
    team = models.TournamentTeam(tournament_id=t.id, name="Winners", created_by=1, captain_id=1)
    db.add(team)
    db.commit()
    return t, team


def test_players_cannot_switch_teams_once_the_tournament_runs(client, db_session, as_user):
    t, team = _team_tournament(db_session, "RUNNING")
    p2 = as_user("Player2")
    r = client.post(f"/tournaments/{t.id}/teams/{team.id}/members", json={"user_id": p2.id})
    assert r.status_code == 403
    assert client.post(f"/tournaments/{t.id}/teams", json={"name": "Late"}).status_code == 403
    assert client.delete(f"/tournaments/{t.id}/teams/{team.id}").status_code == 403

    t2, team2 = _team_tournament(db_session, "OPEN")
    assert client.post(f"/tournaments/{t2.id}/teams/{team2.id}/members", json={"user_id": p2.id}).status_code == 200


def test_non_participant_cannot_create_team(client, db_session, as_user):
    t, _ = _team_tournament(db_session, "OPEN")
    as_user("Player9")
    assert client.post(f"/tournaments/{t.id}/teams", json={"name": "Ghosts"}).status_code == 400


def test_creator_loses_team_rights_after_leaving(client, db_session, as_user):
    t, _ = _team_tournament(db_session, "OPEN")
    p1 = as_user("Player1")
    team = client.post(f"/tournaments/{t.id}/teams", json={"name": "Mine"}).json()
    client.post(f"/tournaments/{t.id}/teams/{team['id']}/members", json={"user_id": p1.id})
    p2 = as_user("Player2")
    client.post(f"/tournaments/{t.id}/teams/{team['id']}/members", json={"user_id": p2.id})
    as_user("Player1")
    client.delete(f"/tournaments/{t.id}/teams/{team['id']}/members/{p1.id}")  # leaves; Player2 becomes captain
    assert client.delete(f"/tournaments/{t.id}/teams/{team['id']}/members/{p2.id}").status_code == 403
    assert client.delete(f"/tournaments/{t.id}/teams/{team['id']}").status_code == 403


# --- Sessions -------------------------------------------------------------------

def test_password_reset_ends_sessions_and_devices(client, db_session):
    p1 = db_session.query(models.User).filter_by(username="Player1").first()
    token = auth.session_token(p1)
    db_session.add(models.Device(user_id=p1.id, token="dev_old", platform="web"))
    db_session.commit()
    assert asyncio.run(auth.get_current_user(db_session, token)).id == p1.id

    assert client.post(f"/admin/users/{p1.id}/reset-password", json={"password": "new"}).status_code == 200
    with pytest.raises(HTTPException):
        asyncio.run(auth.get_current_user(db_session, token))
    with pytest.raises(HTTPException):
        asyncio.run(auth.get_current_user(db_session, "dev_old"))
    assert auth.get_user_id_from_token(token, db_session) is None
    assert asyncio.run(auth.get_current_user(db_session, auth.session_token(p1))).id == p1.id


def test_idle_device_token_expires(db_session):
    p1 = db_session.query(models.User).filter_by(username="Player1").first()
    db_session.add(models.Device(user_id=p1.id, token="dev_idle", platform="android",
                                 last_seen=utcnow() - timedelta(days=31)))
    db_session.commit()
    with pytest.raises(HTTPException):
        asyncio.run(auth.get_current_user(db_session, "dev_idle"))
    assert db_session.query(models.Device).filter_by(token="dev_idle").first() is None


def test_device_count_is_capped(client, db_session, as_user):
    p1 = as_user("Player1")
    for _ in range(13):
        assert client.post("/devices", json={"platform": "web"}).status_code == 201
    assert db_session.query(models.Device).filter_by(user_id=p1.id).count() == 10


# --- AI queue -------------------------------------------------------------------

def _conv_with_message(db, owner):
    conv = models.Conversation(title="t", user_id=owner.id)
    db.add(conv)
    db.commit()
    db.add(models.ChatMessage(conversation_id=conv.id, role="user", content="hello"))
    db.commit()
    return conv


def test_title_suggestion_jobs_are_limited(client, db_session, as_user, monkeypatch):
    from unittest.mock import AsyncMock
    from app.ia_queue import QueueEntry, queue_manager
    from app.routers import ia as ia_router
    monkeypatch.setattr(ia_router, "pick_instance", AsyncMock(return_value={"url": "http://ai.test", "model": "m"}))
    monkeypatch.setattr(ia_router, "get_effective_config", lambda db: {"model": "m"})
    enqueued = []
    monkeypatch.setattr(queue_manager, "enqueue", AsyncMock(side_effect=lambda e: enqueued.append(e)))

    p1 = as_user("Player1")
    conv = _conv_with_message(db_session, p1)
    waiting = QueueEntry(priority=5, created_at=0, user_id=0, task_type="title_suggestion", payload={"user_id": p1.id})
    monkeypatch.setitem(queue_manager._pending, waiting.id, waiting)
    assert client.post(f"/ia/conversations/{conv.id}/suggest-title").status_code == 200
    assert enqueued == []

    p1.ia_blocked = True
    db_session.commit()
    assert client.post(f"/ia/conversations/{conv.id}/suggest-title").status_code == 403
    assert client.post(f"/ia/compress/{conv.id}", json={"mode": "summary"}).status_code == 403
