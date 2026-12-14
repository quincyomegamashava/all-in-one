from datetime import timedelta

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.errors import AppError
from app.models import Session as AuthSession
from app.models import User
from app.security import hash_token, utcnow

SESSION_COOKIE = "aio_session"


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    raw = request.cookies.get(SESSION_COOKIE)
    if not raw:
        raise AppError(401, "unauthorized", "Sign in required.")
    auth = db.query(AuthSession).filter(AuthSession.token_hash == hash_token(raw)).one_or_none()
    now = utcnow()
    if auth is None or auth.revoked_at is not None or auth.expires_at <= now:
        raise AppError(401, "unauthorized", "Sign in required.")
    last = auth.last_seen_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=now.tzinfo)
    idle = timedelta(minutes=get_settings().session_idle_minutes)
    if now - last > idle:
        auth.revoked_at = now
        db.commit()
        raise AppError(401, "unauthorized", "Your session expired. Sign in again.")
    if now - last > timedelta(seconds=60):
        auth.last_seen_at = now
        db.commit()
    user = db.get(User, auth.user_id)
    if user is None or not user.is_active:
        raise AppError(401, "unauthorized", "Sign in required.")
    request.state.session_id = auth.id
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise AppError(403, "forbidden", "Only an admin can do that.")
    return user
