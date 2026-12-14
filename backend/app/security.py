import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerifyMismatchError

from app.config import get_settings

_hasher = PasswordHasher()
DUMMY_HASH = _hasher.hash("not-a-real-password")

SESSION_COOKIE = "aio_session"
CSRF_COOKIE = "aio_csrf"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHash):
        return False


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def session_expiry() -> datetime:
    settings = get_settings()
    return utcnow() + timedelta(days=settings.session_days)


def idle_deadline(last_seen: datetime) -> datetime:
    settings = get_settings()
    return last_seen + timedelta(minutes=settings.session_idle_minutes)
