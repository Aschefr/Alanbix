import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from app.websockets import ConnectionManager
from app.auth import create_access_token, get_user_id_from_token
from app import models


@pytest.mark.asyncio
async def test_websocket_presence_single_tab():
    """Verify registering a user on websocket broadcasts online presence and disconnect broadcasts offline."""
    mgr = ConnectionManager()

    mock_ws = AsyncMock()
    mock_ws.send_json = AsyncMock()

    await mgr.connect(mock_ws)
    assert len(mgr.active_connections) == 1
    assert mgr.is_user_online(99) is False

    # Register user (tab 1 opened)
    await mgr.register_user(mock_ws, 99)
    assert mgr.is_user_online(99) is True

    # Check broadcast was sent to active connections
    mock_ws.send_json.assert_called_with({
        "type": "user_presence",
        "user_id": 99,
        "is_online": True
    })

    # Disconnect socket (tab 1 closed)
    mock_ws.send_json.reset_mock()
    await mgr.disconnect(mock_ws)
    assert mgr.is_user_online(99) is False
    assert len(mgr.active_connections) == 0


@pytest.mark.asyncio
async def test_websocket_presence_multi_tab():
    """Verify multi-tab presence: user stays online until all tabs are closed."""
    mgr = ConnectionManager()

    ws1 = AsyncMock()
    ws2 = AsyncMock()

    await mgr.connect(ws1)
    await mgr.connect(ws2)

    # Open Tab 1
    await mgr.register_user(ws1, 100)
    assert mgr.is_user_online(100) is True

    # Open Tab 2 for same user
    ws1.send_json.reset_mock()
    ws2.send_json.reset_mock()
    await mgr.register_user(ws2, 100)
    assert mgr.is_user_online(100) is True
    # Should not re-broadcast online event if already online
    ws1.send_json.assert_not_called()

    # Close Tab 1
    await mgr.disconnect(ws1)
    assert mgr.is_user_online(100) is True  # Tab 2 still alive!
    ws2.send_json.assert_not_called()

    # Close Tab 2 (last tab)
    await mgr.disconnect(ws2)
    assert mgr.is_user_online(100) is False


def test_get_user_id_from_token(db_session):
    """Verify get_user_id_from_token validates tokens properly."""
    # Invalid tokens
    assert get_user_id_from_token("invalid_token") is None
    assert get_user_id_from_token("") is None

    # Valid token with non-existent user
    token_ghost = create_access_token({"sub": "ghost_player_does_not_exist"})
    assert get_user_id_from_token(token_ghost) is None

    # Valid user in db
    user = models.User(username="presence_test_user", hashed_password="dummy")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    from app.auth import session_token
    assert get_user_id_from_token(session_token(user), db=db_session) == user.id
    # A token naming the account without its id and session value (made before 1.57.4) no longer opens it
    assert get_user_id_from_token(create_access_token({"sub": "presence_test_user"}), db=db_session) is None


@pytest.mark.asyncio
async def test_user_is_online_property(db_session):
    """Verify User.is_online reflects websocket presence state."""
    from app.websockets import manager as global_mgr

    user = models.User(username="online_prop_test", hashed_password="dummy")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    # Initially offline
    assert user.is_online is False

    # Simulate active websocket
    mock_ws = AsyncMock()
    await global_mgr.register_user(mock_ws, user.id)
    try:
        assert user.is_online is True
    finally:
        await global_mgr.disconnect(mock_ws)

    assert user.is_online is False


@pytest.mark.asyncio
async def test_websocket_broadcast_cleans_dead_connections():
    """Verify that failed/dead connections during broadcast are immediately disconnected and cleaned up."""
    mgr = ConnectionManager()

    alive_ws = AsyncMock()
    dead_ws = AsyncMock()

    await mgr.connect(alive_ws)
    await mgr.connect(dead_ws)
    await mgr.register_user(dead_ws, 200)

    assert len(mgr.active_connections) == 2
    assert mgr.is_user_online(200) is True

    # Now simulate dead socket (connection dropped/broken pipe)
    dead_ws.send_json.side_effect = RuntimeError("Broken pipe / Connection reset")

    # Broadcast message: dead_ws fails on send_json and is purged
    await mgr.broadcast({"type": "test_message"})

    # Dead socket should have been purged from active_connections and user_connections
    assert len(mgr.active_connections) == 1
    assert alive_ws in mgr.active_connections
    assert dead_ws not in mgr.active_connections
    assert mgr.is_user_online(200) is False


@pytest.mark.asyncio
async def test_websocket_targeted_send_to_user():
    """Verify that send_to_user sends only to the specified user's sockets."""
    mgr = ConnectionManager()
    ws_user1 = AsyncMock()
    ws_user2 = AsyncMock()

    await mgr.connect(ws_user1)
    await mgr.connect(ws_user2)
    await mgr.register_user(ws_user1, 101)
    await mgr.register_user(ws_user2, 102)

    ws_user1.send_json.reset_mock()
    ws_user2.send_json.reset_mock()

    msg = {"type": "private_message_new", "content": "secret"}
    count = await mgr.send_to_user(101, msg)
    assert count == 1
    ws_user1.send_json.assert_called_once_with(msg)
    ws_user2.send_json.assert_not_called()


@pytest.mark.asyncio
async def test_websocket_targeted_send_to_users():
    """Verify that send_to_users sends to all specified users and avoids others."""
    mgr = ConnectionManager()
    ws_u1 = AsyncMock()
    ws_u2 = AsyncMock()
    ws_u3 = AsyncMock()

    await mgr.connect(ws_u1)
    await mgr.connect(ws_u2)
    await mgr.connect(ws_u3)
    await mgr.register_user(ws_u1, 1)
    await mgr.register_user(ws_u2, 2)
    await mgr.register_user(ws_u3, 3)

    ws_u1.send_json.reset_mock()
    ws_u2.send_json.reset_mock()
    ws_u3.send_json.reset_mock()

    msg = {"type": "team_update", "team": "Alpha"}
    count = await mgr.send_to_users([1, 2], msg)
    assert count == 2
    ws_u1.send_json.assert_called_once_with(msg)
    ws_u2.send_json.assert_called_once_with(msg)
    ws_u3.send_json.assert_not_called()


@pytest.mark.asyncio
async def test_websocket_push_client_presence_isolation():
    """Verify that background push sockets do not broadcast online presence or mark user online."""
    mgr = ConnectionManager()
    ws_observer = AsyncMock()
    ws_push = AsyncMock()

    await mgr.connect(ws_observer)
    await mgr.register_user(ws_observer, 100, client_type="web")
    ws_observer.send_json.reset_mock()

    await mgr.connect(ws_push)
    # Register as background push client
    await mgr.register_user(ws_push, 300, client_type="push")

    # Should NOT have broadcast user_presence is_online: True to anyone
    ws_push.send_json.assert_not_called()
    ws_observer.send_json.assert_not_called()
    # User is NOT considered online for active browsing
    assert mgr.is_user_online(300) is False
    assert mgr.is_user_connected(300) is True

    # But targeted send_to_user DOES reach push clients!
    push_msg = {"type": "push", "title": "Match ready"}
    sent = await mgr.send_to_user(300, push_msg)
    assert sent == 1
    ws_push.send_json.assert_called_once_with(push_msg)

    # Disconnecting push socket should NOT broadcast user_presence is_online: False to observer
    ws_push.send_json.reset_mock()
    ws_observer.send_json.reset_mock()
    await mgr.disconnect(ws_push)
    ws_push.send_json.assert_not_called()
    ws_observer.send_json.assert_not_called()
    assert mgr.is_user_connected(300) is False




@pytest.mark.asyncio
async def test_a_client_that_stops_reading_does_not_hold_broadcasts(monkeypatch):
    """A socket whose send never returns (phone asleep) froze every broadcast, each request keeping its
    database connection, until the pool ran out (prod, 2026-11-11). It is now dropped after the timeout."""
    import time
    from app import websockets as ws_mod
    monkeypatch.setattr(ws_mod, "SEND_TIMEOUT", 0.2)
    mgr = ConnectionManager()

    async def never(_msg):
        await asyncio.sleep(3600)
    stuck, ok = AsyncMock(), AsyncMock()
    stuck.send_json = AsyncMock(side_effect=never)
    ok.send_json = AsyncMock()
    for ws in (stuck, ok):
        await mgr.connect(ws)
    await mgr.register_user(ok, 7)

    started = time.monotonic()
    await mgr.broadcast({"type": "score_updated"})
    assert time.monotonic() - started < 1.0
    ok.send_json.assert_any_call({"type": "score_updated"})
    assert stuck not in mgr.active_connections and ok in mgr.active_connections

    # Later broadcasts no longer wait for it at all
    started = time.monotonic()
    await mgr.broadcast({"type": "tournament_updated"})
    assert time.monotonic() - started < 0.1
    assert await mgr.send_to_user(7, {"type": "push"}) == 1


@pytest.mark.asyncio
async def test_several_silent_clients_are_dropped_together(monkeypatch):
    """Several phones asleep at once: dropping each one announced it offline to the others, which were
    still listed and so waited for in turn (5 silent clients held a broadcast 5 timeouts, not 1).
    They are all set aside first, then disconnected: one timeout in all, and the live client still
    hears that they went offline."""
    import time
    from app import websockets as ws_mod
    monkeypatch.setattr(ws_mod, "SEND_TIMEOUT", 0.2)
    mgr = ConnectionManager()

    async def never(_msg):
        await asyncio.sleep(3600)
    silent = []
    for uid in range(1, 6):
        ws = AsyncMock()
        ws.send_json = AsyncMock(side_effect=never)
        await mgr.connect(ws)
        silent.append((ws, uid))
    ok = AsyncMock()
    ok.send_json = AsyncMock()
    await mgr.connect(ok)
    # Everyone signs in with working sends, then the phones go to sleep
    for ws, uid in silent:
        ws.send_json.side_effect = None
        await mgr.register_user(ws, uid)
    await mgr.register_user(ok, 99)
    for ws, _uid in silent:
        ws.send_json.side_effect = never
    ok.send_json.reset_mock()

    started = time.monotonic()
    await mgr.broadcast({"type": "score_updated"})
    elapsed = time.monotonic() - started
    assert elapsed < 0.2 * 2, f"broadcast held {elapsed:.2f} s for 5 silent clients"
    assert mgr.active_connections == [ok]
    assert all(not mgr.is_user_connected(uid) for _ws, uid in silent)
    offline = [c.args[0]["user_id"] for c in ok.send_json.call_args_list
               if c.args[0].get("type") == "user_presence" and c.args[0].get("is_online") is False]
    assert sorted(offline) == [1, 2, 3, 4, 5]


@pytest.mark.asyncio
async def test_anonymous_socket_only_receives_public_spectator_events():
    """Unauthenticated sockets (/spectator) must never receive chat, presence, notifications, or private events."""
    mgr = ConnectionManager()
    anon_ws = AsyncMock()
    auth_ws = AsyncMock()

    await mgr.connect(anon_ws)
    await mgr.connect(auth_ws)
    await mgr.register_user(auth_ws, 42)

    # Presence event from register_user must not reach anonymous socket
    anon_ws.send_json.assert_not_called()
    auth_ws.send_json.assert_called_once_with({
        "type": "user_presence",
        "user_id": 42,
        "is_online": True,
    })

    anon_ws.send_json.reset_mock()
    auth_ws.send_json.reset_mock()

    # Non-public broadcasts must stay restricted to authenticated sockets
    for private_msg in (
        {"type": "public_chat_message", "message": {"content": "hello LAN"}},
        {"type": "notification_new", "user_id": 42},
        {"type": "admin_calls_updated"},
        {"type": "unknown_future_event"},
    ):
        await mgr.broadcast(private_msg)
        anon_ws.send_json.assert_not_called()
        auth_ws.send_json.assert_called_with(private_msg)

    anon_ws.send_json.reset_mock()
    auth_ws.send_json.reset_mock()

    # Public spectator invalidation signals reach both anonymous and authenticated sockets
    for public_msg in (
        {"type": "score_updated", "tournament_id": 1},
        {"type": "tournament_updated", "tournament_id": 1},
        {"type": "room_updated"},
    ):
        await mgr.broadcast(public_msg)
        anon_ws.send_json.assert_called_with(public_msg)
        auth_ws.send_json.assert_called_with(public_msg)
