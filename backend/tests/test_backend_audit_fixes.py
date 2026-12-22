"""Cheater tests for the flaws found by the 2026-12-22 audit of the server modules (fixed in 1.57.4)."""
import asyncio
import time
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException

from app import auth, models
from app.ia_tools import execute_tool
from app.link_preview import _parse


@pytest.fixture(autouse=True)
def _forget_presence():
    """get_current_user marks accounts online; later tests expect nobody online."""
    yield
    from app.database import ACTIVE_USERS
    ACTIVE_USERS.clear()


def test_session_of_a_deleted_account_does_not_open_a_new_one_with_its_name(db_session):
    old = models.User(username="Reused", hashed_password="x")
    db_session.add(old)
    db_session.commit()
    token = auth.session_token(old)
    db_session.delete(old)
    db_session.commit()

    new = models.User(username="Reused", hashed_password="x")
    db_session.add(new)
    db_session.commit()
    with pytest.raises(HTTPException):
        asyncio.run(auth.get_current_user(db_session, token))
    assert auth.get_user_id_from_token(token, db_session) is None
    assert asyncio.run(auth.get_current_user(db_session, auth.session_token(new))).id == new.id


def test_crafted_page_does_not_freeze_link_preview():
    start = time.time()
    _parse("https://x.test/", "<meta property='og:title' " * 2600)  # 64 KB: minutes with the old regular expressions
    assert time.time() - start < 1


def _notify(db_session, caller_id, content):
    with patch("app.database.SessionLocal", return_value=db_session), patch.object(db_session, "close"), \
         patch("app.websockets.manager.send_to_user", new_callable=AsyncMock), patch("app.websockets.manager.broadcast", new_callable=AsyncMock):
        asyncio.run(execute_tool("send_notification_to_player", {"username": "Player2", "content": content}, user_id=caller_id))
    return db_session.query(models.Notification).filter_by(content=content).first()


def test_player_notification_never_reads_as_the_organisers(db_session):
    player = db_session.query(models.User).filter_by(username="Player1").first()
    admin = db_session.query(models.User).filter_by(username="admin").first()
    fake = _notify(db_session, player.id, "Fake")
    assert "organisateur" not in fake.title and "Player1" in fake.title
    assert (fake.metadata_json or {})["i18n"]["title"] == "notif_player_message_title"
    assert "organisateur" in _notify(db_session, admin.id, "Real").title


def test_password_reset_closes_sockets_and_push_subscriptions(client, db_session):
    p1 = db_session.query(models.User).filter_by(username="Player1").first()
    db_session.add(models.PushSubscription(user_id=p1.id, endpoint="https://push.test/x", p256dh="k", auth="a"))
    db_session.commit()
    with patch("app.routers.users.ws_manager.close_user", new_callable=AsyncMock) as close_user:
        assert client.post(f"/admin/users/{p1.id}/reset-password", json={"password": "new"}).status_code == 200
    close_user.assert_awaited_once_with(p1.id)
    assert db_session.query(models.PushSubscription).filter_by(user_id=p1.id).count() == 0


# --- Cross-unit pass ------------------------------------------------------------

def test_password_reset_ends_pilote_links(client, db_session):
    from app.routers import lancommander as lc
    p1 = db_session.query(models.User).filter_by(username="Player1").first()
    db_session.add(models.LanCommanderPcLink(user_id=p1.id, token_hash="h"))
    db_session.commit()
    lc._pilote_tokens["report-x"] = p1.id
    assert client.post(f"/admin/users/{p1.id}/reset-password", json={"password": "new"}).status_code == 200
    assert db_session.query(models.LanCommanderPcLink).filter_by(user_id=p1.id).count() == 0
    assert "report-x" not in lc._pilote_tokens


def test_revoking_a_device_closes_its_sockets(client, db_session):
    p1 = db_session.query(models.User).filter_by(username="admin").first()
    db_session.add(models.Device(user_id=p1.id, token="dev_gone", platform="android"))
    db_session.commit()
    with patch("app.websockets.manager.close_user", new_callable=AsyncMock) as close_user:
        assert client.post("/devices/revoke-token", json={"token": "dev_gone"}).status_code == 200
    close_user.assert_awaited_once_with(p1.id)


def test_unknown_team_lock_mode_needs_the_captain(client, db_session):
    from app.main import app
    t = models.Tournament(name="Cup", status="OPEN", config={"use_teams": True, "team_lock_mode": "captain_only"})
    db_session.add(t)
    db_session.commit()
    team = models.TournamentTeam(tournament_id=t.id, name="T", created_by=1, captain_id=1)
    db_session.add(team)
    db_session.commit()
    p5 = db_session.query(models.User).filter_by(username="Player5").first()
    app.dependency_overrides[auth.get_current_user] = lambda: p5
    assert client.put(f"/tournaments/{t.id}/teams/{team.id}/lock", json={"is_locked": True}).status_code == 403
