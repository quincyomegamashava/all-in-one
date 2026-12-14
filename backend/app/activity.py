import uuid

from sqlalchemy.orm import Session

from app.models import ActivityLog, User
from app.security import utcnow


def log_activity(
    db: Session,
    *,
    user: User | None,
    organisation_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    changes: dict | None = None,
    project_id: uuid.UUID | None = None,
    source: str = "user",
) -> None:
    db.add(
        ActivityLog(
            organisation_id=organisation_id,
            actor_id=user.id if user else None,
            project_id=project_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            changes=changes or {},
            source=source,
            created_at=utcnow(),
        )
    )


def snapshot_changes(before: dict, after: dict) -> dict:
    changed = {}
    for key, value in after.items():
        if before.get(key) != value:
            text = value if not isinstance(value, str) else value[:500]
            previous = before.get(key)
            if isinstance(previous, str):
                previous = previous[:500]
            changed[key] = {"from": previous, "to": text}
    return changed
