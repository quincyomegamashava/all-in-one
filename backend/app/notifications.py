import uuid

from sqlalchemy.orm import Session

from app.mail import send_email
from app.models import Notification, ProjectMember, Task, User, UserSettings
from app.security import utcnow
from app.timeutil import today_local


def notify(
    db: Session,
    *,
    user: User,
    type_: str,
    title: str,
    body: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
) -> Notification | None:
    existing = (
        db.query(Notification)
        .filter(
            Notification.user_id == user.id,
            Notification.type == type_,
            Notification.entity_id == entity_id,
            Notification.read_at.is_(None),
        )
        .one_or_none()
    )
    if existing:
        return existing
    settings = db.get(UserSettings, user.id)
    wants_email = settings.notification_email if settings else True
    row = Notification(
        organisation_id=user.organisation_id,
        user_id=user.id,
        type=type_,
        title=title,
        body=body,
        entity_type=entity_type,
        entity_id=entity_id,
        email_status="disabled",
        created_at=utcnow(),
    )
    db.add(row)
    db.flush()
    if wants_email:
        row.email_status = send_email(user.email, f"[All-In-One] {title}", body or title)
    return row


def task_recipients(db: Session, task: Task) -> list[User]:
    ids: set[uuid.UUID] = set()
    if task.assignee_id:
        ids.add(task.assignee_id)
    elif task.project_id:
        for member in db.query(ProjectMember).filter(ProjectMember.project_id == task.project_id).all():
            ids.add(member.user_id)
        ids.add(task.owner_id)
    else:
        ids.add(task.owner_id)
    if not ids:
        return []
    return db.query(User).filter(User.id.in_(ids), User.is_active.is_(True), User.role != "client").all()


def sync_task_notifications(db: Session, task: Task, actor_tz: str) -> None:
    if task.deleted_at is not None or task.status == "Completed" or task.due_date is None:
        return
    today = today_local(actor_tz)
    delta = (task.due_date - today).days
    if delta < 0:
        kind = "task_overdue"
        title = f"Overdue: {task.title}"
        body = f"{task.title} was due on {task.due_date.isoformat()}."
    elif delta <= 7:
        kind = "task_due_soon"
        title = f"Due soon: {task.title}"
        body = f"{task.title} is due on {task.due_date.isoformat()}."
    else:
        return
    for user in task_recipients(db, task):
        notify(db, user=user, type_=kind, title=title, body=body, entity_type="task", entity_id=task.id)
