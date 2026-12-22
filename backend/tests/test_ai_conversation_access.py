"""AI conversations belong to their player (and the organisers), and a message only shows the model its own pictures.

Up to 1.57.2 any signed-in player could read, write or delete another player's conversation through its id, and
a crafted picture path sent any server file (database, secret key) to the AI server."""
import base64
import os
from unittest.mock import AsyncMock, patch

import pytest

from app import models
from app.auth import get_current_user
from app.main import app
from app.routers import ia as ia_router

IMG = "0123456789abcdef0123456789abcdef.png"


class Sent(Exception):
    """Raised by the patched queue once the request for the model is built."""


@pytest.fixture
def as_user(client, db_session):
    """as_user("Player1") makes the following requests come from that account."""
    def switch(name):
        u = db_session.query(models.User).filter_by(username=name).first()
        app.dependency_overrides[get_current_user] = lambda: u
        return u
    return switch


@pytest.fixture
def images(tmp_path, monkeypatch):
    folder = tmp_path / "data" / "chat_images"
    folder.mkdir(parents=True)
    monkeypatch.setattr(ia_router, "CHAT_IMAGES_DIR", str(folder))
    return folder


@pytest.fixture
def model_input(monkeypatch):
    """Messages the AI server would get from /ia/stream."""
    seen = []
    instance = {"url": "http://ai.test:11434", "model": "m", "label": "test"}
    monkeypatch.setattr(ia_router, "pick_instance", AsyncMock(return_value=instance))
    monkeypatch.setattr(ia_router, "get_effective_config", lambda db: {"model": "m", "rag_enabled": False})

    async def enqueue(entry):
        seen.extend(entry.payload["req_data"]["messages"])
        raise Sent

    monkeypatch.setattr("app.ia_queue.queue_manager.enqueue", enqueue)
    return seen


def _conversation(db, owner, text="SECRET"):
    conv = models.Conversation(title="t", user_id=owner.id)
    db.add(conv)
    db.commit()
    msg = models.ChatMessage(conversation_id=conv.id, role="user", content=text)
    db.add(msg)
    db.commit()
    return conv, msg


def _picture(images, conv_id, name=IMG, data=b"PICTURE"):
    folder = images / str(conv_id)
    folder.mkdir(exist_ok=True)
    (folder / name).write_bytes(data)
    return f"chat_images/{conv_id}/{name}"


def _ask(client, conv_id, image_path=None):
    with pytest.raises(Sent):
        client.post("/ia/stream", json={"prompt": "q", "conversation_id": conv_id, "image_path": image_path})


def _pictures(messages):
    return [base64.b64decode(i) for m in messages for i in m.get("images", [])]


def test_another_player_cannot_touch_a_conversation(client, db_session, as_user, images):
    victim = as_user("Player1")
    conv, msg = _conversation(db_session, victim)
    as_user("Player2")
    c, m = conv.id, msg.id
    calls = [
        ("get", f"/ia/conversations/{c}/messages", None),
        ("post", "/ia/stream", {"prompt": "x", "conversation_id": c}),
        ("post", f"/ia/compress/{c}", {"mode": "truncate"}),
        ("delete", f"/ia/compress/{c}", None),
        ("put", f"/ia/compress/{c}/edit", {"context": "FAKE"}),
        ("post", f"/ia/regenerate/{c}", None),
        ("put", f"/ia/message/{m}", {"content": "CHANGED"}),
        ("delete", f"/ia/message/{m}", None),
    ]
    for method, url, body in calls:
        res = getattr(client, method)(url, **({"json": body} if body is not None else {}))
        assert res.status_code == 404, (method, url, res.status_code)
        assert "SECRET" not in res.text
    res = client.post("/ia/upload-image", data={"conversation_id": str(c)}, files={"file": ("a.png", b"x", "image/png")})
    assert res.status_code == 404
    assert not (images / str(c)).exists()

    db_session.expire_all()
    kept = db_session.get(models.ChatMessage, m)
    assert kept is not None and kept.content == "SECRET"
    assert db_session.get(models.Conversation, c).compressed_context is None
    assert db_session.query(models.ChatMessage).filter_by(conversation_id=c).count() == 1


def test_the_owner_and_the_organisers_still_can(client, db_session, as_user, images):
    owner = as_user("Player1")
    conv, msg = _conversation(db_session, owner)
    assert "SECRET" in client.get(f"/ia/conversations/{conv.id}/messages").text
    assert client.put(f"/ia/message/{msg.id}", json={"content": "EDITED"}).status_code == 200
    res = client.post("/ia/upload-image", data={"conversation_id": str(conv.id)}, files={"file": ("a.png", b"x", "image/png")})
    assert res.status_code == 200 and res.json()["image_path"].startswith(f"chat_images/{conv.id}/")
    assert client.put(f"/ia/compress/{conv.id}/edit", json={"context": "mine"}).status_code == 200

    as_user("admin")
    assert "EDITED" in client.get(f"/ia/conversations/{conv.id}/messages").text
    res = client.post("/ia/upload-image", data={"conversation_id": str(conv.id)}, files={"file": ("a.png", b"x", "image/png")})
    assert res.status_code == 200


def test_the_players_own_picture_reaches_the_model(client, db_session, as_user, images, model_input):
    owner = as_user("Player1")
    conv, _ = _conversation(db_session, owner)
    path = _picture(images, conv.id)
    _ask(client, conv.id, path)
    assert _pictures(model_input) == [b"PICTURE"]
    stored = db_session.query(models.ChatMessage).filter_by(conversation_id=conv.id, image_path=path).count()
    assert stored == 1


def test_a_crafted_picture_path_is_refused(client, db_session, as_user, images, tmp_path):
    owner = as_user("Player1")
    conv, _ = _conversation(db_session, owner)
    secret = tmp_path / "data" / ".secret_key"
    secret.write_bytes(b"KEY")
    other_conv, _ = _conversation(db_session, db_session.query(models.User).filter_by(username="Player2").first())
    other_picture = _picture(images, other_conv.id)
    _picture(images, conv.id, name="notes.txt")
    for bad in [str(secret), "/etc/passwd", "chat_images/../.secret_key", f"chat_images/{conv.id}/../../.secret_key",
                other_picture, f"chat_images/{conv.id}/notes.txt", f"chat_images/{conv.id}/{IMG}",
                f"chat_images/{conv.id}/sub/{IMG}", f"/data/chat_images/{conv.id}/{IMG}"]:
        res = client.post("/ia/stream", json={"prompt": "q", "conversation_id": conv.id, "image_path": bad})
        assert res.status_code == 400, bad
    assert db_session.query(models.ChatMessage).filter(models.ChatMessage.image_path != None).count() == 0  # noqa: E711


def test_a_link_to_another_file_is_refused(client, db_session, as_user, images, tmp_path):
    owner = as_user("Player1")
    conv, _ = _conversation(db_session, owner)
    secret = tmp_path / "data" / ".secret_key"
    secret.write_bytes(b"KEY")
    (images / str(conv.id)).mkdir()
    try:
        os.symlink(secret, images / str(conv.id) / IMG)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links are not allowed here")
    res = client.post("/ia/stream", json={"prompt": "q", "conversation_id": conv.id, "image_path": f"chat_images/{conv.id}/{IMG}"})
    assert res.status_code == 400


def test_old_messages_with_a_crafted_path_show_nothing(client, db_session, as_user, images, tmp_path, model_input):
    owner = as_user("Player1")
    conv, _ = _conversation(db_session, owner)
    (tmp_path / "data" / ".secret_key").write_bytes(b"KEY")
    other_conv, _ = _conversation(db_session, db_session.query(models.User).filter_by(username="Player2").first())
    good = _picture(images, conv.id)
    for path in ["chat_images/../.secret_key", _picture(images, other_conv.id, data=b"OTHER"), good]:
        db_session.add(models.ChatMessage(conversation_id=conv.id, role="user", content="old", image_path=path))
    db_session.commit()
    _ask(client, conv.id)
    assert _pictures(model_input) == [b"PICTURE"]


def test_live_events_go_to_the_owner_and_organisers_only(client, db_session, as_user, images):
    owner = as_user("Player1")
    conv, _ = _conversation(db_session, owner)
    conv.admin_override = True
    db_session.commit()
    admin_id = db_session.query(models.User).filter_by(username="admin").first().id
    with patch("app.routers.ia.ws_manager.send_to_users", new_callable=AsyncMock) as targeted, \
         patch("app.routers.ia.ws_manager.broadcast", new_callable=AsyncMock) as everyone:
        assert client.post("/ia/stream", json={"prompt": "PRIVATE", "conversation_id": conv.id}).status_code == 200
        as_user("admin")
        assert client.post(f"/ia/admin/conversations/{conv.id}/intervene", json={"content": "ANSWER"}).status_code == 200
    assert not [c for c in everyone.call_args_list if c.args[0].get("content")]
    sent = {c.args[1]["type"]: set(c.args[0]) for c in targeted.call_args_list}
    assert sent["user_message_during_override"] == {owner.id, admin_id}
    assert sent["admin_message"] == {owner.id, admin_id}


def test_an_organiser_reply_only_carries_a_picture_of_that_conversation(client, db_session, as_user, images):
    owner = as_user("Player1")
    conv, _ = _conversation(db_session, owner)
    as_user("admin")
    url = f"/ia/admin/conversations/{conv.id}/intervene"
    assert client.post(url, json={"content": "x", "image_path": "chat_images/../alanbix.db"}).status_code == 400
    assert client.post(url, json={"content": "x", "image_path": _picture(images, conv.id)}).status_code == 200


@pytest.mark.asyncio
async def test_title_events_go_to_the_owner_only():
    from app.ia_queue import IAQueueManager
    q = IAQueueManager()
    with patch.object(q, "_request_title", AsyncMock(return_value=("Mon titre", 200))), \
         patch("app.ia_queue.ws_manager.send_to_user", new_callable=AsyncMock) as targeted, \
         patch("app.ia_queue.ws_manager.broadcast", new_callable=AsyncMock) as everyone:
        await q._process_title_suggestion(None, {"ollama_host": "h", "model": "m", "excerpt": "e",
                                                 "conversation_id": 3, "user_id": 7})
    everyone.assert_not_called()
    assert targeted.call_args.args[0] == 7
