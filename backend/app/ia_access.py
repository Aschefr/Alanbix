"""Who may touch an AI conversation, and which picture a chat message may point at.

Up to 1.57.2 the conversation routes trusted the id sent by the client, and the picture path was joined as is:
any signed-in player could read, write or delete another player's conversation, or have a server file
(database, secret key) sent to the AI server. Everything goes through these checks now."""
import os
import re

from fastapi import HTTPException

from . import models

# The names /ia/upload-image gives: a random hex name with an image extension, in the conversation's folder
_IMAGE_NAME = re.compile(r"^[0-9a-f]{32}\.(?:jpg|jpeg|png|gif|webp)$")


def conversation_for(db, conv_id, user) -> "models.Conversation":
    """The conversation, if this user owns it or is an organiser; 404 otherwise (an id that exists is not revealed)."""
    conv = db.query(models.Conversation).filter(models.Conversation.id == conv_id).first()
    if not conv or (conv.user_id != user.id and not user.is_admin):
        raise HTTPException(404)
    return conv


def message_for(db, msg_id, user) -> "models.ChatMessage":
    """The AI chat message, if its conversation is one this user may touch; 404 otherwise."""
    msg = db.query(models.ChatMessage).filter(models.ChatMessage.id == msg_id).first()
    if not msg:
        raise HTTPException(404)
    conversation_for(db, msg.conversation_id, user)
    return msg


def chat_image_file(path, conv_id, images_dir: str):
    """Full path of the picture a message of this conversation points at, or None when the stored value is not
    a picture uploaded to this very conversation (old rows may hold anything the client sent)."""
    if not path or not isinstance(path, str):
        return None
    name = path.rsplit("/", 1)[-1]
    if path != f"chat_images/{int(conv_id)}/{name}" or not _IMAGE_NAME.match(name):
        return None
    folder = os.path.realpath(os.path.join(images_dir, str(int(conv_id))))
    full = os.path.realpath(os.path.join(folder, name))
    if os.path.dirname(full) != folder or not os.path.isfile(full):
        return None
    return full


def checked_image_path(path, conv_id, images_dir: str):
    """The picture path to store with a new message: None when there is none, 400 when it is not a picture
    uploaded to this conversation."""
    if not path:
        return None
    if not chat_image_file(path, conv_id, images_dir):
        raise HTTPException(400, detail="Image introuvable dans cette conversation.")
    return path


async def send_to_owner_and_admins(db, ws_manager, owner_id, message: dict):
    """Live event about a conversation: only its owner and the organisers get it, never every connected player."""
    admins = [u.id for u in db.query(models.User.id).filter(models.User.is_admin == True)]  # noqa: E712
    await ws_manager.send_to_users([owner_id, *admins] if owner_id else admins, message)
