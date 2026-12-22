import os
from datetime import datetime, timedelta
from typing import Optional
import bcrypt
import jwt
from jwt import PyJWTError as JWTError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from . import models, database
from .clock import utcnow

# Config
def _load_or_create_secret_key() -> str:
    """Use SECRET_KEY from env, otherwise a random key persisted next to the database."""
    env_key = os.getenv("SECRET_KEY", "").strip()
    if env_key:
        return env_key
    import secrets
    data_dir = os.path.dirname(os.getenv("DATABASE_PATH", "/app/data/alanbix.db"))
    key_path = os.path.join(data_dir, ".secret_key")
    try:
        with open(key_path, "r", encoding="utf-8") as f:
            stored = f.read().strip()
        if stored:
            return stored
    except FileNotFoundError:
        pass
    new_key = secrets.token_hex(32)
    os.makedirs(data_dir, exist_ok=True)
    with open(key_path, "w", encoding="utf-8") as f:
        f.write(new_key)
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    print(f"[Auth] Generated new secret key at {key_path}")
    return new_key

SECRET_KEY = _load_or_create_secret_key()
ALGORITHM = "HS256"
# A session lasts 3 days and the app renews it while it is used (POST /token/refresh),
# so only 3 days without opening the app log a player out
ACCESS_TOKEN_EXPIRE_MINUTES = 3 * 24 * 60
DEVICE_LAST_SEEN_INTERVAL = timedelta(minutes=5)
# A companion device token unused for this long stops working (it is deleted)
DEVICE_MAX_IDLE = timedelta(days=30)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def _touch_device_last_seen(db: Session, device: models.Device) -> None:
    """Persist device.last_seen at most once per DEVICE_LAST_SEEN_INTERVAL to avoid a SQLite write on every request."""
    now = utcnow()
    last = device.last_seen.replace(tzinfo=None) if device.last_seen and device.last_seen.tzinfo else device.last_seen
    if last is None or (now - last) >= DEVICE_LAST_SEEN_INTERVAL:
        device.last_seen = now
        db.commit()

def _live_device(db: Session, token: str):
    """The device of a dev_ token, or None when unknown or idle too long."""
    device = db.query(models.Device).filter(models.Device.token == token).first()
    if not device:
        return None
    last = device.last_seen or device.created_at
    if last is not None:
        last = last.replace(tzinfo=None) if last.tzinfo else last
        if utcnow() - last > DEVICE_MAX_IDLE:
            db.delete(device)
            db.commit()
            return None
    _touch_device_last_seen(db, device)
    return device


def _token_current(payload: dict, user) -> bool:
    """The session belongs to this very account (uid: a deleted or renamed account's
    name can be taken again), and was opened after the last password reset (tv)."""
    return payload.get("uid") == user.id and payload.get("tv", 0) == (user.token_version or 0)


def session_token(user) -> str:
    """A player session (JWT) bound to the account's current token_version."""
    return create_access_token(
        {"sub": user.username, "uid": user.id, "tv": user.token_version or 0},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def _bcrypt_input(password: str) -> bytes:
    # bcrypt only uses the first 72 bytes; passlib truncated silently, bcrypt>=5 raises instead.
    # Truncating keeps hashes created by passlib valid.
    return password.encode("utf-8")[:72]

def verify_password(plain_password, hashed_password):
    try:
        return bcrypt.checkpw(_bcrypt_input(plain_password), hashed_password.encode("utf-8"))
    except (ValueError, TypeError):
        return False

def get_password_hash(password):
    return bcrypt.hashpw(_bcrypt_input(password), bcrypt.gensalt()).decode("utf-8")

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = utcnow() + expires_delta
    else:
        expire = utcnow() + timedelta(minutes=15)
    # iat lets the app renew a session at most once an hour
    to_encode.update({"exp": expire, "iat": utcnow()})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(db: Session = Depends(database.get_db), token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if token and token.startswith("dev_"):
        device = _live_device(db, token)
        if not device:
            raise credentials_exception
        user = db.query(models.User).filter(models.User.id == device.user_id).first()
        if user is None:
            raise credentials_exception
        return user

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None or not _token_current(payload, user):
        raise credentials_exception
    
    # Track online presence in memory (zero SQLite write lock latency)
    from .database import ACTIVE_USERS
    ACTIVE_USERS[user.id] = utcnow()
            
    return user

oauth2_optional = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)

async def get_optional_user(db: Session = Depends(database.get_db), token: str = Depends(oauth2_optional)):
    """The signed-in user, or None for anonymous callers (spectator screen) and invalid tokens."""
    if not token:
        return None
    try:
        return await get_current_user(db, token)
    except HTTPException:
        return None

async def get_current_admin(current_user: models.User = Depends(get_current_user)):
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    return current_user


def get_user_id_from_token(token: str, db: Optional[Session] = None) -> Optional[int]:
    """Validate a JWT token or persistent device token and extract the corresponding user_id (for WebSocket/push auth)."""
    if not token or not isinstance(token, str):
        return None

    # Check for long-lived device token
    if token.startswith("dev_"):
        try:
            if db is not None:
                device = _live_device(db, token)
                return device.user_id if device else None
            from .database import SessionLocal
            with SessionLocal() as session:
                device = _live_device(session, token)
                return device.user_id if device else None
        except Exception:
            return None

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if not username:
            return None
        if db is not None:
            user = db.query(models.User).filter(models.User.username == username).first()
            return user.id if user and _token_current(payload, user) else None
        from .database import SessionLocal
        with SessionLocal() as session:
            user = session.query(models.User).filter(models.User.username == username).first()
            return user.id if user and _token_current(payload, user) else None
    except Exception:
        return None
