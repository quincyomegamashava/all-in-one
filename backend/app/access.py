import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Project, ProjectMember, Task, User


def is_admin(user: User) -> bool:
    return user.role == "admin"


def member_access(db: Session, project_id: uuid.UUID, user_id: uuid.UUID) -> str | None:
    row = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
        .one_or_none()
    )
    return row.access if row else None


def visible_projects(db: Session, user: User):
    query = db.query(Project).filter(
        Project.organisation_id == user.organisation_id,
        Project.deleted_at.is_(None),
    )
    if is_admin(user):
        return query
    return query.join(ProjectMember, ProjectMember.project_id == Project.id).filter(ProjectMember.user_id == user.id)


def get_project(db: Session, user: User, project_id: uuid.UUID) -> Project:
    project = visible_projects(db, user).filter(Project.id == project_id).one_or_none()
    if project is None:
        raise AppError(404, "not_found", "Project not found.")
    return project


def can_edit_project(db: Session, user: User, project: Project) -> bool:
    if is_admin(user):
        return True
    return user.role == "staff" and member_access(db, project.id, user.id) == "staff"


def can_comment(db: Session, user: User, project: Project | None, task: Task | None = None) -> bool:
    if is_admin(user):
        return True
    if project is not None and member_access(db, project.id, user.id) in {"staff", "client"}:
        return True
    if task is not None and task.project_id is None and user.role == "staff":
        return task.owner_id == user.id or task.assignee_id == user.id
    return False


def can_view_internal(user: User) -> bool:
    return user.role in {"admin", "staff"}


def require_ai(user: User) -> None:
    if user.role == "client":
        raise AppError(403, "forbidden", "The assistant is available to the team, not client logins.")


def visible_tasks(db: Session, user: User):
    deleted_projects = select(Project.id).where(Project.deleted_at.isnot(None))
    query = db.query(Task).filter(
        Task.organisation_id == user.organisation_id,
        Task.deleted_at.is_(None),
        or_(Task.project_id.is_(None), Task.project_id.notin_(deleted_projects)),
    )
    if is_admin(user):
        return query
    project_ids = [row[0] for row in db.query(ProjectMember.project_id).filter(ProjectMember.user_id == user.id).all()]
    if user.role == "client":
        if not project_ids:
            return query.filter(Task.id.is_(None))
        return query.filter(Task.project_id.in_(project_ids))
    standalone = (Task.project_id.is_(None)) & ((Task.owner_id == user.id) | (Task.assignee_id == user.id))
    if project_ids:
        return query.filter(or_(Task.project_id.in_(project_ids), standalone))
    return query.filter(standalone)


def get_task(db: Session, user: User, task_id: uuid.UUID) -> Task:
    task = visible_tasks(db, user).filter(Task.id == task_id).one_or_none()
    if task is None:
        raise AppError(404, "not_found", "Task not found.")
    return task


def can_edit_task(db: Session, user: User, task: Task) -> bool:
    if user.role == "client":
        return False
    if is_admin(user):
        return True
    if task.project_id is None:
        return task.owner_id == user.id or task.assignee_id == user.id
    return member_access(db, task.project_id, user.id) == "staff"


def require_edit_project(db: Session, user: User, project: Project) -> None:
    if not can_edit_project(db, user, project):
        raise AppError(403, "forbidden", "You cannot change this project.")


def require_edit_task(db: Session, user: User, task: Task) -> None:
    if not can_edit_task(db, user, task):
        raise AppError(403, "forbidden", "You cannot change this task.")
