"""Web Push subscriptions of the browsers (see app/web_push.py)."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .. import models, auth, database, web_push

router = APIRouter(prefix="/web-push", tags=["Notifications"])


class SubscriptionKeys(BaseModel):
    p256dh: str
    auth: str


class SubscribeIn(BaseModel):
    endpoint: str
    keys: SubscriptionKeys
    prefs: Optional[dict] = None
    tz_offset: int = 0


class UnsubscribeIn(BaseModel):
    endpoint: str


@router.get("/key")
def get_public_key(user: models.User = Depends(auth.get_current_user)):
    """The server's public VAPID key, to subscribe a browser."""
    return {"public_key": web_push.public_key()}


@router.post("/subscribe")
def subscribe(data: SubscribeIn, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    """Saves this browser's subscription for the signed-in player, or updates its settings.
    A browser belongs to whoever signed in last on it."""
    try:
        web_push.check_subscription(data.endpoint, data.keys.p256dh, data.keys.auth)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    row = db.query(models.PushSubscription).filter(models.PushSubscription.endpoint == data.endpoint).first()
    if not row:
        row = models.PushSubscription(endpoint=data.endpoint)
        db.add(row)
    row.user_id, row.p256dh, row.auth = user.id, data.keys.p256dh, data.keys.auth
    row.prefs, row.tz_offset, row.failures = data.prefs, max(-900, min(900, data.tz_offset)), 0
    db.commit()
    return {"status": "subscribed"}


@router.post("/unsubscribe")
def unsubscribe(data: UnsubscribeIn, db: Session = Depends(database.get_db), user: models.User = Depends(auth.get_current_user)):
    row = db.query(models.PushSubscription).filter(models.PushSubscription.endpoint == data.endpoint,
                                                   models.PushSubscription.user_id == user.id).first()
    if row:
        db.delete(row)
        db.commit()
    return {"status": "unsubscribed"}
