from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.access import can_comment, can_edit_project, can_edit_task, can_view_internal, member_access
from app.models import Project, Tag, Task, TaskTag, User
from app.progress import progress_percent


def num(value):
    if value is None:
        return None
    return float(value)


def task_counts(db: Session, project_ids: list) -> dict:
    counts: dict = {project_id: {"total": 0, "completed": 0} for project_id in project_ids}
    if not project_ids:
        return counts
    rows = (
        db.query(Task.project_id, Task.status, func.count(Task.id))
        .filter(Task.project_id.in_(project_ids), Task.deleted_at.is_(None))
        .group_by(Task.project_id, Task.status)
        .all()
    )
    for project_id, status, count in rows:
        bucket = counts.setdefault(project_id, {"total": 0, "completed": 0})
        bucket["total"] += count
        if status == "Completed":
            bucket["completed"] += count
    return counts


def project_permissions(db: Session, user: User, project: Project) -> dict:
    internal = can_view_internal(user)
    return {
        "can_edit": can_edit_project(db, user, project),
        "can_delete": user.role == "admin",
        "can_comment": can_comment(db, user, project),
        "can_manage_members": user.role == "admin",
        "can_use_ai": user.role != "client",
        "can_view_notes": internal,
        "can_view_financials": internal,
    }


def project_out(db: Session, user: User, project: Project, counts: dict | None = None, category_name: str | None = None) -> dict:
    stats = (counts or task_counts(db, [project.id])).get(project.id, {"total": 0, "completed": 0})
    financials = can_view_internal(user)
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "category_id": project.category_id,
        "category_name": category_name,
        "objectives": project.objectives if financials or user.role != "client" else "",
        "expected_outcomes": project.expected_outcomes if user.role != "client" else "",
        "start_date": project.start_date,
        "target_date": project.target_date,
        "status": project.status,
        "priority": project.priority,
        "budget": num(project.budget) if financials else None,
        "currency": project.currency if financials else "USD",
        "tax_rate": num(project.tax_rate) if financials else None,
        "progress_override": num(project.progress_override) if financials else None,
        "progress": progress_percent(project.progress_override if financials else None, stats["total"], stats["completed"]),
        "task_count": stats["total"],
        "completed_task_count": stats["completed"],
        "archived_at": project.archived_at,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
        "permissions": project_permissions(db, user, project),
    }


def tags_for(db: Session, task_ids: list) -> dict:
    mapping: dict = {task_id: [] for task_id in task_ids}
    if not task_ids:
        return mapping
    rows = (
        db.query(TaskTag.task_id, Tag.name)
        .join(Tag, Tag.id == TaskTag.tag_id)
        .filter(TaskTag.task_id.in_(task_ids))
        .all()
    )
    for task_id, name in rows:
        mapping.setdefault(task_id, []).append(name)
    return mapping


def task_out(db: Session, user: User, task: Task, project_name: str | None = None, tags: list | None = None) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "notes": task.notes if can_view_internal(user) else "",
        "project_id": task.project_id,
        "project_name": project_name,
        "milestone_id": task.milestone_id,
        "assignee_id": task.assignee_id,
        "priority": task.priority,
        "status": task.status,
        "start_date": task.start_date,
        "due_date": task.due_date,
        "estimate_minutes": task.estimate_minutes,
        "position": task.position,
        "completed_at": task.completed_at,
        "tags": tags if tags is not None else tags_for(db, [task.id]).get(task.id, []),
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "can_edit": can_edit_task(db, user, task),
        "can_comment": True if user.role == "admin" else can_edit_task(db, user, task) or _client_can_comment_task(db, user, task),
    }


def _client_can_comment_task(db: Session, user: User, task: Task) -> bool:
    if task.project_id is None:
        return False
    return member_access(db, task.project_id, user.id) is not None


def as_decimal(value):
    if value is None:
        return None
    return Decimal(str(value))
