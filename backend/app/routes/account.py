from datetime import timedelta
import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user, require_admin
from app.errors import AppError
from app.mail import send_email
from app.models import Invitation, Notification, User, UserSettings
from app.schemas import InviteIn, SettingsIn
from app.security import hash_token, new_token, utcnow

router = APIRouter(tags=["account"])


@router.get("/notifications")
def list_notifications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(50).all()
    unread = db.query(Notification).filter(Notification.user_id == user.id, Notification.read_at.is_(None)).count()
    return {
        "unread": unread,
        "items": [
            {
                "id": row.id,
                "type": row.type,
                "title": row.title,
                "body": row.body,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "read_at": row.read_at,
                "email_status": row.email_status,
                "created_at": row.created_at,
            }
            for row in rows
        ],
    }


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.get(Notification, notification_id)
    if row is None or row.user_id != user.id:
        raise AppError(404, "not_found", "Notification not found.")
    if row.read_at is None:
        row.read_at = utcnow()
        db.commit()
    return {"ok": True}


@router.post("/notifications/read-all")
def read_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.query(Notification).filter(Notification.user_id == user.id, Notification.read_at.is_(None)).update({Notification.read_at: utcnow()})
    db.commit()
    return {"ok": True}


@router.get("/settings")
def get_settings_route(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    settings = db.get(UserSettings, user.id)
    from app.ai.service import usage_summary

    payload = {
        "name": user.name,
        "email": user.email,
        "timezone": user.timezone,
        "theme": settings.theme if settings else "system",
        "exclude_notes_from_ai": settings.exclude_notes_from_ai if settings else False,
        "notification_email": settings.notification_email if settings else True,
        "smtp_configured": get_settings().smtp_configured,
    }
    if user.role != "client":
        payload["ai"] = usage_summary(db, user)
    return payload


@router.patch("/settings")
def update_settings(payload: SettingsIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if payload.timezone is not None:
        from zoneinfo import ZoneInfo

        try:
            ZoneInfo(payload.timezone)
        except Exception as exc:
            raise AppError(422, "validation_error", "Check the highlighted fields.", {"timezone": "Use an IANA timezone such as Africa/Harare."}) from exc
        user.timezone = payload.timezone
    if payload.name is not None:
        user.name = payload.name.strip()
    user.updated_at = utcnow()
    settings = db.get(UserSettings, user.id)
    if settings is None:
        settings = UserSettings(user_id=user.id)
        db.add(settings)
    if payload.theme is not None:
        settings.theme = payload.theme
    if payload.exclude_notes_from_ai is not None:
        settings.exclude_notes_from_ai = payload.exclude_notes_from_ai
    if payload.notification_email is not None:
        settings.notification_email = payload.notification_email
    db.commit()
    return get_settings_route(db, user)


@router.get("/users")
def list_users(db: Session = Depends(get_db), user: User = Depends(require_admin)):
    rows = db.query(User).filter(User.organisation_id == user.organisation_id).order_by(User.name.asc()).all()
    return {"items": [{"id": row.id, "email": row.email, "name": row.name, "role": row.role, "is_owner": row.is_owner, "is_active": row.is_active} for row in rows]}


@router.get("/users/invitations")
def list_invitations(db: Session = Depends(get_db), user: User = Depends(require_admin)):
    rows = (
        db.query(Invitation)
        .filter(Invitation.organisation_id == user.organisation_id, Invitation.accepted_at.is_(None), Invitation.expires_at > utcnow())
        .order_by(Invitation.created_at.desc())
        .all()
    )
    return {"items": [{"id": row.id, "email": row.email, "name": row.name, "role": row.role, "expires_at": row.expires_at} for row in rows]}


@router.post("/users/invitations", status_code=201)
def invite(payload: InviteIn, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    email = payload.email.lower()
    if db.query(User).filter(User.email == email).one_or_none():
        raise AppError(409, "conflict", "That email already has an account.", {"email": "That email already has an account."})
    token = new_token()
    existing = (
        db.query(Invitation)
        .filter(Invitation.email == email, Invitation.organisation_id == user.organisation_id, Invitation.accepted_at.is_(None))
        .all()
    )
    for row in existing:
        row.accepted_at = utcnow()
    invite_row = Invitation(
        organisation_id=user.organisation_id,
        email=email,
        name=payload.name.strip(),
        role=payload.role,
        token_hash=hash_token(token),
        invited_by=user.id,
        expires_at=utcnow() + timedelta(days=7),
        created_at=utcnow(),
    )
    db.add(invite_row)
    db.flush()
    link = f"{get_settings().app_base_url.rstrip('/')}/invite/{token}"
    email_status = "disabled"
    if get_settings().smtp_configured:
        email_status = send_email(email, "[All-In-One] You're invited", f"{user.name} invited you to All-In-One as {payload.role}.\n\nOpen this link to set your password:\n\n{link}\n")
    db.commit()
    return {
        "id": invite_row.id,
        "email": email,
        "role": payload.role,
        "expires_at": invite_row.expires_at,
        "invite_url": link,
        "email_status": email_status,
    }


@router.delete("/users/invitations/{invitation_id}", status_code=204)
def revoke_invitation(invitation_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    row = db.get(Invitation, invitation_id)
    if row is None or row.organisation_id != user.organisation_id:
        raise AppError(404, "not_found", "Invitation not found.")
    row.accepted_at = utcnow()
    db.commit()
    return Response(status_code=204)
