from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user
from app.errors import AppError
from app.mail import send_email
from app.models import Invitation, LoginAttempt, Organisation, PasswordResetToken, ResetAttempt
from app.models import Session as AuthSession
from app.models import User, UserSettings
from app.schemas import AcceptInviteIn, ChangePasswordIn, LoginIn, PasswordResetConfirmIn, PasswordResetRequestIn
from app.security import (
    CSRF_COOKIE,
    DUMMY_HASH,
    SESSION_COOKIE,
    hash_password,
    hash_token,
    new_token,
    session_expiry,
    utcnow,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookies(response: Response, token: str, csrf: str) -> None:
    settings = get_settings()
    max_age = settings.session_days * 86400
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", secure=settings.cookie_secure, max_age=max_age, path="/")
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, samesite="lax", secure=settings.cookie_secure, max_age=max_age, path="/")


def _clear_cookies(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")


def _start_session(db: Session, response: Response, user: User, user_agent: str) -> dict:
    token = new_token()
    csrf = new_token()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=session_expiry(),
            last_seen_at=utcnow(),
            user_agent=user_agent[:400],
            created_at=utcnow(),
        )
    )
    db.commit()
    _set_cookies(response, token, csrf)
    return user_payload(db, user)


def user_payload(db: Session, user: User) -> dict:
    org = db.get(Organisation, user.organisation_id)
    settings = db.get(UserSettings, user.id)
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "is_owner": user.is_owner,
        "timezone": user.timezone,
        "organisation_id": user.organisation_id,
        "organisation_name": org.name if org else "",
        "settings": {
            "theme": settings.theme if settings else "system",
            "exclude_notes_from_ai": settings.exclude_notes_from_ai if settings else False,
            "notification_email": settings.notification_email if settings else True,
        },
    }


@router.post("/login")
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = payload.email.lower()
    cutoff = utcnow() - timedelta(minutes=15)
    failures = (
        db.query(LoginAttempt)
        .filter(LoginAttempt.email == email, LoginAttempt.success.is_(False), LoginAttempt.created_at >= cutoff)
        .count()
    )
    if failures >= 5:
        raise AppError(429, "rate_limited", "Too many sign-in attempts. Try again in 15 minutes.")
    user = db.query(User).filter(User.email == email).one_or_none()
    password_hash = user.password_hash if user else DUMMY_HASH
    valid = verify_password(password_hash, payload.password)
    if user is None or not valid or not user.is_active:
        db.add(LoginAttempt(email=email, success=False, created_at=utcnow()))
        db.commit()
        raise AppError(401, "invalid_credentials", "Email or password is incorrect.")
    db.query(LoginAttempt).filter(LoginAttempt.email == email).delete()
    db.commit()
    return _start_session(db, response, user, request.headers.get("user-agent", ""))


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    raw = request.cookies.get(SESSION_COOKIE)
    if raw:
        auth = db.query(AuthSession).filter(AuthSession.token_hash == hash_token(raw)).one_or_none()
        if auth and auth.revoked_at is None:
            auth.revoked_at = utcnow()
            db.commit()
    _clear_cookies(response)
    return {"ok": True}


@router.post("/logout-all")
def logout_all(response: Response, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)).update({AuthSession.revoked_at: utcnow()})
    db.commit()
    _clear_cookies(response)
    return {"ok": True}


@router.get("/me")
def me(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return user_payload(db, user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not verify_password(user.password_hash, payload.current_password):
        raise AppError(400, "invalid_credentials", "The current password is incorrect.", {"current_password": "The current password is incorrect."})
    user.password_hash = hash_password(payload.new_password)
    user.updated_at = utcnow()
    raw = request.cookies.get(SESSION_COOKIE)
    current_hash = hash_token(raw) if raw else ""
    db.query(AuthSession).filter(
        AuthSession.user_id == user.id,
        AuthSession.revoked_at.is_(None),
        AuthSession.token_hash != current_hash,
    ).update({AuthSession.revoked_at: utcnow()})
    db.commit()
    return {"ok": True}


@router.post("/password-reset/request")
def request_reset(payload: PasswordResetRequestIn, db: Session = Depends(get_db)):
    email = payload.email.lower()
    cutoff = utcnow() - timedelta(hours=1)
    recent = db.query(ResetAttempt).filter(ResetAttempt.email == email, ResetAttempt.created_at >= cutoff).count()
    if recent >= 5:
        raise AppError(429, "rate_limited", "Too many reset requests. Try again later.")
    db.add(ResetAttempt(email=email, created_at=utcnow()))
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).one_or_none()
    settings = get_settings()
    if user and settings.smtp_configured:
        token = new_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=utcnow() + timedelta(hours=1),
                created_at=utcnow(),
            )
        )
        link = f"{settings.app_base_url.rstrip('/')}/reset-password?token={token}"
        send_email(user.email, "[All-In-One] Reset your password", f"Open this link within one hour to choose a new password:\n\n{link}\n")
    db.commit()
    if settings.smtp_configured:
        message = "If that account exists, a reset link is on its way."
    else:
        message = "Email is not configured. An administrator can reset the password with the server command."
    return {"ok": True, "message": message}


@router.post("/password-reset/confirm")
def confirm_reset(payload: PasswordResetConfirmIn, db: Session = Depends(get_db)):
    row = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == hash_token(payload.token)).one_or_none()
    if row is None or row.used_at is not None or row.expires_at <= utcnow():
        raise AppError(400, "invalid_token", "This reset link is invalid or has expired.")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise AppError(400, "invalid_token", "This reset link is invalid or has expired.")
    user.password_hash = hash_password(payload.password)
    user.updated_at = utcnow()
    row.used_at = utcnow()
    db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)).update({AuthSession.revoked_at: utcnow()})
    db.commit()
    return {"ok": True}


@router.post("/accept-invite")
def accept_invite(payload: AcceptInviteIn, request: Request, response: Response, db: Session = Depends(get_db)):
    invite = db.query(Invitation).filter(Invitation.token_hash == hash_token(payload.token)).one_or_none()
    if invite is None or invite.accepted_at is not None or invite.expires_at <= utcnow():
        raise AppError(400, "invalid_token", "This invitation is invalid or has expired.")
    if db.query(User).filter(User.email == invite.email).one_or_none():
        raise AppError(409, "conflict", "An account with this email already exists.")
    user = User(
        organisation_id=invite.organisation_id,
        email=invite.email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        timezone="Africa/Harare",
        role=invite.role,
        is_owner=False,
        is_active=True,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(user)
    db.flush()
    db.add(UserSettings(user_id=user.id, theme="system"))
    invite.accepted_at = utcnow()
    db.commit()
    return _start_session(db, response, user, request.headers.get("user-agent", ""))
