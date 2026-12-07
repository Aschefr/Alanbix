from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session
from .. import models, auth, database
from ..websockets import manager as ws_manager
from ..web_push import push_to_user
from ..clock import utcnow

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def localized_text(db: Session, title_key: str, body_key: Optional[str] = None, params: Optional[dict] = None,
                   icon: str = "", body: str = "") -> tuple:
    """Title, body and metadata of a notification. Stored in the LAN's language; the metadata
    lets the app show it in each reader's language (lib/notifText.js). Without body_key the body
    is the given text as is (a message someone wrote)."""
    from .awards import get_i18n_dict
    lang = db.query(models.SystemConfig).filter(models.SystemConfig.key == "lan_default_language").first()
    i18n, fr = get_i18n_dict(lang.value if lang and lang.value else "fr"), get_i18n_dict("fr")
    params = {k: str(v) for k, v in (params or {}).items()}

    def fill(key: str) -> str:
        text = i18n.get(key) or fr.get(key) or key
        for k, v in params.items():
            text = text.replace("{" + k + "}", v)
        return text

    meta = {"title": title_key, "params": params}
    if icon:
        meta["icon"] = icon
    if body_key:
        meta["body"] = body_key
    title = f"{icon} {fill(title_key)}" if icon else fill(title_key)
    return title, fill(body_key) if body_key else body, {"i18n": meta}


async def notify_user(
    db: Session,
    user_id: int,
    category: str,
    title: str,
    body: str,
    link: Optional[str] = None,
    data: Optional[dict] = None
) -> models.Notification:
    """Create a persistent Notification record and emit targeted push & notification_new events."""
    notif = models.Notification(
        user_id=user_id,
        type=category,
        category=category,
        title=title,
        content=body,
        link=link,
        metadata_json=data or {},
        created_at=utcnow()
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    # 1. Unified push event for background service / notifications engine
    push_event = {
        "type": "push",
        "id": f"notif_{notif.id}",
        "notification_id": notif.id,
        "category": category,
        "title": title,
        "body": body,
        "link": link or "/dashboard/notifications",
        "data": data or {},
        "created_at": notif.created_at.isoformat() if notif.created_at else utcnow().isoformat()
    }
    await push_to_user(db, user_id, push_event)

    # 2. Real-time badge update for web clients
    await ws_manager.send_to_user(user_id, {
        "type": "notification_new",
        "user_id": user_id,
        "notification_id": notif.id
    })

    return notif


def _archived(flag: bool):
    """Filter on the archive state; rows created before the column existed count as not archived."""
    col = models.Notification.is_archived
    return col == True if flag else or_(col == False, col.is_(None))


@router.get("")
def get_notifications(archived: bool = False, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """List the current user's notifications (newest first): the inbox, or the archive with ?archived=true."""
    notifs = db.query(models.Notification).filter(
        models.Notification.user_id == user.id, _archived(archived)
    ).order_by(models.Notification.created_at.desc()).all()
    return [{
        "id": n.id, "type": n.type, "category": n.category or n.type,
        "title": n.title, "content": n.content, "link": n.link,
        "is_read": n.is_read, "created_at": n.created_at.isoformat() if n.created_at else None,
        "metadata": n.metadata_json
    } for n in notifs]


@router.get("/unread-count")
def get_unread_count(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Return the number of unread notifications."""
    count = db.query(models.Notification).filter(
        models.Notification.user_id == user.id,
        models.Notification.is_read == False,
        _archived(False)
    ).count()
    return {"count": count}


@router.get("/archived-count")
def get_archived_count(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Number of archived notifications (shown on the archive tab)."""
    return {"count": db.query(models.Notification).filter(models.Notification.user_id == user.id, _archived(True)).count()}


@router.get("/missed")
async def get_missed_events(
    since: Optional[str] = None,
    db: Session = Depends(database.get_db),
    user: models.User = Depends(auth.get_current_user)
):
    """Retrieve notifications, PMs, and mentions missed since a given ISO timestamp."""
    since_dt = None
    if since:
        try:
            cleaned = since.replace("Z", "+00:00")
            since_dt = datetime.fromisoformat(cleaned).replace(tzinfo=None)
        except Exception:
            since_dt = None

    if not since_dt:
        # Default: last 24 hours
        since_dt = utcnow() - timedelta(hours=24)

    # 1. System notifications
    notifs = db.query(models.Notification).filter(
        models.Notification.user_id == user.id,
        models.Notification.created_at >= since_dt
    ).order_by(models.Notification.created_at.asc()).all()

    events = []
    for n in notifs:
        events.append({
            "id": f"notif_{n.id}",
            "notification_id": n.id,
            "category": n.category or n.type or "system",
            "title": n.title,
            "body": n.content,
            "link": n.link or "/dashboard/notifications",
            "data": n.metadata_json or {},
            "created_at": n.created_at.isoformat() if n.created_at else None
        })

    # 2. Unread private messages
    pms = db.query(models.PrivateMessage).filter(
        models.PrivateMessage.receiver_id == user.id,
        models.PrivateMessage.is_read == False,
        models.PrivateMessage.created_at >= since_dt
    ).order_by(models.PrivateMessage.created_at.asc()).all()

    for pm in pms:
        sender_name = pm.sender.username if pm.sender else "Quelqu'un"
        events.append({
            "id": f"pm_{pm.id}",
            "category": "private_message",
            "title": f"💬 {sender_name}",
            "body": (pm.content or ("📷 Image" if pm.image_path else ""))[:100],
            "link": f"/dashboard/players?chat={pm.sender_id}",
            "data": {"sender_id": pm.sender_id, "message_id": pm.id},
            "created_at": pm.created_at.isoformat() if pm.created_at else None
        })

    # Sort all events chronologically
    events.sort(key=lambda e: e.get("created_at") or "")
    return {"since": since_dt.isoformat(), "count": len(events), "events": events}


@router.post("/test")
async def send_test_notification(
    db: Session = Depends(database.get_db),
    user: models.User = Depends(auth.get_current_user)
):
    """Trigger an immediate test push notification for current user to verify mobile settings."""
    title, body, meta = localized_text(db, "notif_test_title", "notif_test_body", icon="🔔")
    notif = await notify_user(
        db=db,
        user_id=user.id,
        category="system",
        title=title,
        body=body,
        link="/dashboard/settings",
        data={"is_test": True, **meta}
    )
    return {"status": "sent", "notification_id": notif.id}


@router.put("/{notif_id}/read")
async def mark_read(notif_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Mark a single notification as read."""
    notif = db.query(models.Notification).filter(
        models.Notification.id == notif_id,
        models.Notification.user_id == user.id
    ).first()
    if not notif:
        raise HTTPException(404, "Notification not found")
    notif.is_read = True
    db.commit()
    return {"status": "ok"}


@router.put("/read-all")
async def mark_all_read(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Mark all notifications as read."""
    db.query(models.Notification).filter(
        models.Notification.user_id == user.id,
        models.Notification.is_read == False
    ).update({"is_read": True})
    db.commit()
    return {"status": "ok"}


@router.put("/archive-all")
async def archive_all(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Move every notification of the inbox to the archive (they also count as read)."""
    n = db.query(models.Notification).filter(
        models.Notification.user_id == user.id, _archived(False)
    ).update({"is_archived": True, "is_read": True}, synchronize_session=False)
    db.commit()
    return {"status": "ok", "archived": n}


@router.put("/{notif_id}/archive")
async def archive_notification(notif_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Archive one notification (it also counts as read)."""
    notif = db.query(models.Notification).filter(models.Notification.id == notif_id, models.Notification.user_id == user.id).first()
    if not notif:
        raise HTTPException(404, "Notification not found")
    notif.is_archived = True
    notif.is_read = True
    db.commit()
    return {"status": "ok"}


@router.put("/{notif_id}/unarchive")
async def unarchive_notification(notif_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Move one notification back from the archive to the inbox."""
    notif = db.query(models.Notification).filter(models.Notification.id == notif_id, models.Notification.user_id == user.id).first()
    if not notif:
        raise HTTPException(404, "Notification not found")
    notif.is_archived = False
    db.commit()
    return {"status": "ok"}


# Declared before /{notif_id}: "archived" is not a notification id
@router.delete("/archived")
async def delete_archived(db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Permanently delete every archived notification."""
    n = db.query(models.Notification).filter(
        models.Notification.user_id == user.id, _archived(True)
    ).delete(synchronize_session=False)
    db.commit()
    return {"status": "ok", "deleted": n}


@router.delete("/{notif_id}")
async def delete_notification(notif_id: int, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Delete a single notification."""
    notif = db.query(models.Notification).filter(
        models.Notification.id == notif_id,
        models.Notification.user_id == user.id
    ).first()
    if not notif:
        raise HTTPException(404, "Notification not found")
    db.delete(notif)
    db.commit()
    return {"status": "ok"}
