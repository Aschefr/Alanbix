"""The frontal before LANCommander (see app/lancommander_frontal.py): its setting, the question the frontal asks
before each game download, and the word of a PC that sent a copy to a launcher the frontal sent to it."""
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session

from .. import auth, database, models
from .. import lancommander as lc
from .. import lancommander_frontal as frontal
from ..websockets import manager as ws_manager
from .lancommander_share import _pilote

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/lancommander/frontal", tags=["LANCommander"])
# Called by Alanbix Pilote's relay, beside its other calls
share_router = APIRouter(prefix="/lancommander/share", tags=["LANCommander"])


def _view(config: dict) -> dict:
    return {"url": config["frontal_url"], "lancommander_url": config["url"]}


@router.get("")
def get_frontal(db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    return _view(lc.get_config(db))


@router.put("")
async def set_frontal(data: dict, db: Session = Depends(database.get_db),
                      admin: models.User = Depends(auth.get_current_admin)):
    """The frontal's address, as the launchers reach it; empty turns it off (the launchers go to LANCommander)."""
    url = lc.clean_url(data.get("url", ""))
    if data.get("url") and not url:
        raise HTTPException(status_code=400, detail={"code": "lancommander_bad_url", "message": "http(s)://host:port expected"})
    config = lc.get_config(db)
    config["frontal_url"] = url
    lc.save_config(db, config)
    await ws_manager.broadcast({"type": "config_updated"})
    return _view(config)


@router.get("/caddyfile")
def get_caddyfile(alanbix: str, db: Session = Depends(database.get_db), admin: models.User = Depends(auth.get_current_admin)):
    """The lines to put in Caddy. alanbix: the address Caddy reaches Alanbix on (the page's own, as a start)."""
    config = lc.get_config(db)
    return {"caddyfile": frontal.caddyfile(config["url"] or "http://127.0.0.1:1337", lc.clean_url(alanbix) or "http://127.0.0.1:41481")}


@router.get("/check")
async def check(request: Request, background: BackgroundTasks, db: Session = Depends(database.get_db)):
    """Asked by the frontal (Caddy forward_auth) before a request it matched: 2xx = on to LANCommander,
    302 = to a PC of the LAN. Anything unexpected sends the download to LANCommander, as without the frontal."""
    headers = request.headers
    client = (headers.get("x-forwarded-for") or "").split(",")[0].strip() or (request.client.host if request.client else "")
    try:
        target = await frontal.where_from(db, lc.get_config(db), headers.get("x-forwarded-method") or "",
                                          headers.get("x-forwarded-uri") or "", client,
                                          headers.get("authorization") or "", background)
    except Exception:   # never stop a download because of this
        logger.exception("Frontal check failed")
        target = None
    if not target:
        return Response(status_code=204)
    return RedirectResponse(target, status_code=302)


@share_router.post("/sent")
async def sent(data: dict, db: Session = Depends(database.get_db)):
    """A PC's relay finished sending a copy to a launcher the frontal sent to it."""
    user_id = _pilote(data)
    if not frontal.sent(db, user_id, str(data.get("ticket") or ""), bool(data.get("ok"))):
        raise HTTPException(status_code=404, detail={"code": "share_transfer_unknown"})
    return {"ok": True}
