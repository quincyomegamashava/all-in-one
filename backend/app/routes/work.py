import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import case
from sqlalchemy.orm import Session

from app.access import can_comment, can_edit_task, get_project, get_task, require_edit_project, require_edit_task, visible_projects, visible_tasks
from app.activity import log_activity, snapshot_changes
from app.database import get_db
from app.deps import get_current_user
from app.errors import AppError
from app.models import Comment, Project, ProjectCategory, ProjectMember, ProjectMilestone, ProjectNote, Tag, Task, TaskTag, User
from app.notifications import notify, sync_task_notifications
from app.schemas import CategoryIn, CommentIn, MemberIn, MilestoneIn, NoteIn, ProjectIn, ProjectPatch, StatusIn, TaskIn, TaskPatch
from app.security import utcnow
from app.serialize import as_decimal, project_out, tags_for, task_counts, task_out

router = APIRouter(tags=["work"])

PROJECT_FIELDS = (
    "name",
    "description",
    "category_id",
    "objectives",
    "expected_outcomes",
    "start_date",
    "target_date",
    "status",
    "priority",
    "budget",
    "currency",
    "tax_rate",
    "progress_override",
)


def _required_text(value: str, field: str, label: str) -> str:
    text = value.strip()
    if not text:
        raise AppError(422, "validation_error", "Check the highlighted fields.", {field: f"Enter a {label}."})
    return text


def _check_dates(start, target) -> None:
    if start and target and target < start:
        raise AppError(422, "validation_error", "Check the highlighted fields.", {"target_date": "Target date must be on or after the start date."})


def _category(db: Session, user: User, category_id: uuid.UUID | None) -> None:
    if category_id is None:
        return
    row = (
        db.query(ProjectCategory)
        .filter(
            ProjectCategory.id == category_id,
            ProjectCategory.organisation_id == user.organisation_id,
            ProjectCategory.deleted_at.is_(None),
        )
        .one_or_none()
    )
    if row is None:
        raise AppError(422, "validation_error", "Check the highlighted fields.", {"category_id": "Choose a category from the list."})


def _apply_tags(db: Session, user: User, task: Task, names: list[str]) -> list[str]:
    db.query(TaskTag).filter(TaskTag.task_id == task.id).delete(synchronize_session=False)
    clean: list[str] = []
    for name in names:
        tag_name = " ".join(name.strip().lower().split())
        if not tag_name or tag_name in clean or len(tag_name) > 60:
            continue
        clean.append(tag_name)
        tag = db.query(Tag).filter(Tag.organisation_id == user.organisation_id, Tag.name == tag_name).one_or_none()
        if tag is None:
            tag = Tag(organisation_id=user.organisation_id, owner_id=user.id, name=tag_name, created_at=utcnow())
            db.add(tag)
            db.flush()
        db.add(TaskTag(task_id=task.id, tag_id=tag.id))
    return clean


def _apply_status(task: Task, status: str) -> None:
    task.status = status
    if status == "Completed":
        task.completed_at = task.completed_at or utcnow()
    else:
        task.completed_at = None


def _project_name_map(db: Session, tasks: list[Task]) -> dict:
    ids = {task.project_id for task in tasks if task.project_id}
    if not ids:
        return {}
    return {row.id: row.name for row in db.query(Project).filter(Project.id.in_(ids)).all()}


@router.get("/project-categories")
def list_categories(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(ProjectCategory)
        .filter(ProjectCategory.organisation_id == user.organisation_id, ProjectCategory.deleted_at.is_(None))
        .order_by(ProjectCategory.name.asc())
        .all()
    )
    return {"items": [{"id": row.id, "name": row.name, "colour": row.colour} for row in rows]}


@router.post("/project-categories", status_code=201)
def create_category(payload: CategoryIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == "client":
        raise AppError(403, "forbidden", "You cannot add categories.")
    row = ProjectCategory(
        organisation_id=user.organisation_id,
        owner_id=user.id,
        name=payload.name.strip(),
        colour=payload.colour,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name, "colour": row.colour}


@router.patch("/project-categories/{category_id}")
def update_category(category_id: uuid.UUID, payload: CategoryIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "admin":
        raise AppError(403, "forbidden", "Only an admin can edit categories.")
    row = db.get(ProjectCategory, category_id)
    if row is None or row.organisation_id != user.organisation_id or row.deleted_at is not None:
        raise AppError(404, "not_found", "Category not found.")
    row.name = payload.name.strip()
    row.colour = payload.colour
    row.updated_at = utcnow()
    db.commit()
    return {"id": row.id, "name": row.name, "colour": row.colour}


@router.delete("/project-categories/{category_id}", status_code=204)
def delete_category(category_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "admin":
        raise AppError(403, "forbidden", "Only an admin can delete categories.")
    row = db.get(ProjectCategory, category_id)
    if row is None or row.organisation_id != user.organisation_id or row.deleted_at is not None:
        raise AppError(404, "not_found", "Category not found.")
    row.deleted_at = utcnow()
    db.commit()
    return Response(status_code=204)


@router.get("/projects")
def list_projects(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    q: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    archived: str = "false",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort: str = "-updated_at",
):
    query = visible_projects(db, user)
    if archived == "true":
        query = query.filter(Project.archived_at.isnot(None))
    elif archived != "all":
        query = query.filter(Project.archived_at.is_(None))
    if status:
        query = query.filter(Project.status == status)
    if priority:
        query = query.filter(Project.priority == priority)
    if q:
        query = query.filter(Project.name.ilike(f"%{q.replace('%', '')}%"))
    sort_map = {
        "name": Project.name.asc(),
        "-name": Project.name.desc(),
        "updated_at": Project.updated_at.asc(),
        "-updated_at": Project.updated_at.desc(),
        "target_date": Project.target_date.asc().nullslast(),
        "-target_date": Project.target_date.desc().nullsfirst(),
    }
    total = query.count()
    rows = query.order_by(sort_map.get(sort, Project.updated_at.desc())).offset((page - 1) * page_size).limit(page_size).all()
    counts = task_counts(db, [row.id for row in rows])
    categories = {
        item.id: item.name
        for item in db.query(ProjectCategory).filter(ProjectCategory.id.in_([row.category_id for row in rows if row.category_id])).all()
    }
    return {
        "items": [project_out(db, user, row, counts, categories.get(row.category_id)) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.post("/projects", status_code=201)
def create_project(payload: ProjectIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == "client":
        raise AppError(403, "forbidden", "You cannot create projects.")
    _check_dates(payload.start_date, payload.target_date)
    _category(db, user, payload.category_id)
    project = Project(
        organisation_id=user.organisation_id,
        owner_id=user.id,
        name=_required_text(payload.name, "name", "name"),
        description=payload.description,
        category_id=payload.category_id,
        objectives=payload.objectives,
        expected_outcomes=payload.expected_outcomes,
        start_date=payload.start_date,
        target_date=payload.target_date,
        status=payload.status,
        priority=payload.priority,
        budget=as_decimal(payload.budget),
        currency=payload.currency,
        tax_rate=as_decimal(payload.tax_rate),
        progress_override=as_decimal(payload.progress_override),
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(project)
    db.flush()
    if user.role == "staff":
        db.add(ProjectMember(project_id=project.id, user_id=user.id, access="staff", created_at=utcnow()))
    log_activity(
        db,
        user=user,
        organisation_id=user.organisation_id,
        action="created",
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        changes={"name": project.name},
    )
    db.commit()
    db.refresh(project)
    return project_out(db, user, project)


@router.get("/projects/{project_id}")
def read_project(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    category_name = None
    if project.category_id:
        category = db.get(ProjectCategory, project.category_id)
        category_name = category.name if category else None
    return project_out(db, user, project, category_name=category_name)


@router.patch("/projects/{project_id}")
def update_project(project_id: uuid.UUID, payload: ProjectPatch, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    require_edit_project(db, user, project)
    data = payload.model_dump(exclude_unset=True)
    for flag in ("clear_progress_override", "clear_category", "clear_budget", "clear_tax_rate"):
        data.pop(flag, None)
    if payload.clear_progress_override:
        data["progress_override"] = None
    if payload.clear_category:
        data["category_id"] = None
    if payload.clear_budget:
        data["budget"] = None
    if payload.clear_tax_rate:
        data["tax_rate"] = None
    start = data.get("start_date", project.start_date)
    target = data.get("target_date", project.target_date)
    _check_dates(start, target)
    if "category_id" in data:
        _category(db, user, data["category_id"])
    before = {field: getattr(project, field) for field in PROJECT_FIELDS}
    for key, value in data.items():
        if key in {"budget", "tax_rate", "progress_override"}:
            value = as_decimal(value)
        if key == "name" and isinstance(value, str):
            value = value.strip()
        setattr(project, key, value)
    project.updated_at = utcnow()
    after = {field: getattr(project, field) for field in PROJECT_FIELDS}
    changes = snapshot_changes({k: _plain(v) for k, v in before.items()}, {k: _plain(v) for k, v in after.items()})
    if changes:
        action = "status_changed" if "status" in changes and len(changes) == 1 else "updated"
        log_activity(db, user=user, organisation_id=user.organisation_id, action=action, entity_type="project", entity_id=project.id, project_id=project.id, changes=changes)
    db.commit()
    db.refresh(project)
    return project_out(db, user, project)


def _plain(value):
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    if user.role != "admin":
        raise AppError(403, "forbidden", "Only an admin can delete a project.")
    project.deleted_at = utcnow()
    project.updated_at = utcnow()
    log_activity(db, user=user, organisation_id=user.organisation_id, action="deleted", entity_type="project", entity_id=project.id, project_id=project.id)
    db.commit()
    return Response(status_code=204)


@router.post("/projects/{project_id}/archive")
def archive_project(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    require_edit_project(db, user, project)
    project.archived_at = utcnow()
    project.updated_at = utcnow()
    log_activity(db, user=user, organisation_id=user.organisation_id, action="archived", entity_type="project", entity_id=project.id, project_id=project.id)
    db.commit()
    return project_out(db, user, project)


@router.post("/projects/{project_id}/restore")
def restore_project(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    require_edit_project(db, user, project)
    project.archived_at = None
    project.updated_at = utcnow()
    log_activity(db, user=user, organisation_id=user.organisation_id, action="restored", entity_type="project", entity_id=project.id, project_id=project.id)
    db.commit()
    return project_out(db, user, project)


@router.get("/projects/{project_id}/members")
def list_members(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    if user.role == "client":
        raise AppError(403, "forbidden", "You cannot view the member list.")
    rows = db.query(ProjectMember, User).join(User, User.id == ProjectMember.user_id).filter(ProjectMember.project_id == project.id).all()
    return {"items": [{"user_id": member.user_id, "name": person.name, "email": person.email, "role": person.role, "access": member.access} for member, person in rows]}


@router.post("/projects/{project_id}/members", status_code=201)
def add_member(project_id: uuid.UUID, payload: MemberIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "admin":
        raise AppError(403, "forbidden", "Only an admin can share a project.")
    project = get_project(db, user, project_id)
    person = db.get(User, payload.user_id)
    if person is None or person.organisation_id != user.organisation_id or not person.is_active:
        raise AppError(404, "not_found", "User not found.")
    if payload.access == "client" and person.role != "client":
        raise AppError(422, "validation_error", "Check the highlighted fields.", {"access": "Client access is for client logins."})
    if payload.access == "staff" and person.role == "client":
        raise AppError(422, "validation_error", "Check the highlighted fields.", {"access": "Staff access is for staff logins."})
    existing = db.query(ProjectMember).filter(ProjectMember.project_id == project.id, ProjectMember.user_id == person.id).one_or_none()
    if existing:
        existing.access = payload.access
    else:
        db.add(ProjectMember(project_id=project.id, user_id=person.id, access=payload.access, created_at=utcnow()))
    notify(db, user=person, type_="project_shared", title=f"Project shared: {project.name}", body=f"You now have {payload.access} access to {project.name}.", entity_type="project", entity_id=project.id)
    log_activity(db, user=user, organisation_id=user.organisation_id, action="updated", entity_type="project_member", entity_id=person.id, project_id=project.id, changes={"access": payload.access})
    db.commit()
    return {"user_id": person.id, "access": payload.access}


@router.delete("/projects/{project_id}/members/{member_id}", status_code=204)
def remove_member(project_id: uuid.UUID, member_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "admin":
        raise AppError(403, "forbidden", "Only an admin can change sharing.")
    project = get_project(db, user, project_id)
    db.query(ProjectMember).filter(ProjectMember.project_id == project.id, ProjectMember.user_id == member_id).delete()
    db.commit()
    return Response(status_code=204)


@router.get("/projects/{project_id}/notes")
def list_notes(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    if user.role == "client":
        raise AppError(403, "forbidden", "Notes are internal.")
    rows = db.query(ProjectNote).filter(ProjectNote.project_id == project.id, ProjectNote.deleted_at.is_(None)).order_by(ProjectNote.created_at.desc()).all()
    return {"items": [{"id": row.id, "body": row.body, "author_id": row.author_id, "created_at": row.created_at} for row in rows]}


@router.post("/projects/{project_id}/notes", status_code=201)
def add_note(project_id: uuid.UUID, payload: NoteIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    require_edit_project(db, user, project)
    row = ProjectNote(project_id=project.id, author_id=user.id, body=payload.body.strip(), created_at=utcnow(), updated_at=utcnow())
    db.add(row)
    log_activity(db, user=user, organisation_id=user.organisation_id, action="created", entity_type="project_note", entity_id=project.id, project_id=project.id)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "body": row.body, "author_id": row.author_id, "created_at": row.created_at}


@router.get("/projects/{project_id}/milestones")
def list_milestones(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    rows = (
        db.query(ProjectMilestone)
        .filter(ProjectMilestone.project_id == project.id, ProjectMilestone.deleted_at.is_(None))
        .order_by(ProjectMilestone.due_date.asc().nullslast())
        .all()
    )
    return {"items": [{"id": row.id, "title": row.title, "due_date": row.due_date, "status": row.status} for row in rows]}


@router.post("/projects/{project_id}/milestones", status_code=201)
def add_milestone(project_id: uuid.UUID, payload: MilestoneIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    require_edit_project(db, user, project)
    row = ProjectMilestone(
        project_id=project.id,
        owner_id=user.id,
        title=payload.title.strip(),
        due_date=payload.due_date,
        status=payload.status,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(row)
    db.flush()
    if payload.due_date:
        from app.timeutil import today_local

        if payload.due_date <= today_local(user.timezone) + __import__("datetime").timedelta(days=7):
            notify(db, user=user, type_="milestone_due_soon", title=f"Milestone: {row.title}", body=f"{row.title} is due on {payload.due_date.isoformat()}.", entity_type="milestone", entity_id=row.id)
    log_activity(db, user=user, organisation_id=user.organisation_id, action="created", entity_type="milestone", entity_id=row.id, project_id=project.id, changes={"title": row.title})
    db.commit()
    return {"id": row.id, "title": row.title, "due_date": row.due_date, "status": row.status}


@router.get("/projects/{project_id}/activity")
def project_activity(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.models import ActivityLog

    project = get_project(db, user, project_id)
    rows = (
        db.query(ActivityLog)
        .filter(ActivityLog.project_id == project.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "action": row.action,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "changes": row.changes,
                "source": row.source,
                "actor_id": row.actor_id,
                "created_at": row.created_at,
            }
            for row in rows
        ]
    }


@router.get("/projects/{project_id}/comments")
def list_project_comments(project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    return _comments(db, "project", project.id)


@router.post("/projects/{project_id}/comments", status_code=201)
def add_project_comment(project_id: uuid.UUID, payload: CommentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_project(db, user, project_id)
    if not can_comment(db, user, project):
        raise AppError(403, "forbidden", "You cannot comment on this project.")
    return _add_comment(db, user, "project", project.id, payload.body, project.id)


def _comments(db: Session, entity_type: str, entity_id: uuid.UUID) -> dict:
    rows = (
        db.query(Comment, User)
        .join(User, User.id == Comment.author_id)
        .filter(Comment.entity_type == entity_type, Comment.entity_id == entity_id, Comment.deleted_at.is_(None))
        .order_by(Comment.created_at.asc())
        .all()
    )
    return {"items": [{"id": row.id, "body": row.body, "author_id": row.author_id, "author_name": person.name, "created_at": row.created_at} for row, person in rows]}


def _add_comment(db: Session, user: User, entity_type: str, entity_id: uuid.UUID, body: str, project_id: uuid.UUID | None):
    row = Comment(
        organisation_id=user.organisation_id,
        author_id=user.id,
        entity_type=entity_type,
        entity_id=entity_id,
        body=body.strip(),
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(row)
    db.flush()
    log_activity(db, user=user, organisation_id=user.organisation_id, action="commented", entity_type=entity_type, entity_id=entity_id, project_id=project_id)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "body": row.body, "author_id": user.id, "author_name": user.name, "created_at": row.created_at}


@router.get("/tasks")
def list_tasks(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    q: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    project_id: uuid.UUID | None = None,
    tag: str | None = None,
    overdue: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    sort: str = "due_date",
):
    query = visible_tasks(db, user)
    if status:
        query = query.filter(Task.status == status)
    if priority:
        query = query.filter(Task.priority == priority)
    if project_id:
        query = query.filter(Task.project_id == project_id)
    if q:
        query = query.filter(Task.title.ilike(f"%{q.replace('%', '')}%"))
    if tag:
        query = query.join(TaskTag, TaskTag.task_id == Task.id).join(Tag, Tag.id == TaskTag.tag_id).filter(Tag.name == tag.strip().lower())
    if overdue:
        from app.timeutil import today_local

        query = query.filter(Task.due_date.isnot(None), Task.due_date < today_local(user.timezone), Task.status != "Completed")
    priority_order = case((Task.priority == "Critical", 0), (Task.priority == "High", 1), (Task.priority == "Medium", 2), else_=3)
    sort_map = {
        "due_date": Task.due_date.asc().nullslast(),
        "-due_date": Task.due_date.desc().nullsfirst(),
        "title": Task.title.asc(),
        "-title": Task.title.desc(),
        "priority": priority_order.asc(),
        "-priority": priority_order.desc(),
        "created_at": Task.created_at.asc(),
        "-created_at": Task.created_at.desc(),
        "status": Task.status.asc(),
    }
    total = query.count()
    rows = query.order_by(sort_map.get(sort, Task.due_date.asc().nullslast())).offset((page - 1) * page_size).limit(page_size).all()
    names = _project_name_map(db, rows)
    tag_map = tags_for(db, [row.id for row in rows])
    return {
        "items": [task_out(db, user, row, names.get(row.project_id), tag_map.get(row.id, [])) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.post("/tasks", status_code=201)
def create_task(payload: TaskIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == "client":
        raise AppError(403, "forbidden", "You cannot create tasks.")
    if payload.start_date and payload.due_date and payload.due_date < payload.start_date:
        raise AppError(422, "validation_error", "Check the highlighted fields.", {"due_date": "Due date must be on or after the start date."})
    project = None
    if payload.project_id:
        project = get_project(db, user, payload.project_id)
        require_edit_project(db, user, project)
    task = Task(
        organisation_id=user.organisation_id,
        owner_id=user.id,
        assignee_id=payload.assignee_id,
        project_id=payload.project_id,
        milestone_id=payload.milestone_id,
        title=_required_text(payload.title, "title", "title"),
        description=payload.description,
        notes=payload.notes,
        priority=payload.priority,
        status=payload.status,
        start_date=payload.start_date,
        due_date=payload.due_date,
        estimate_minutes=payload.estimate_minutes,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    _apply_status(task, payload.status)
    db.add(task)
    db.flush()
    _apply_tags(db, user, task, payload.tags)
    log_activity(db, user=user, organisation_id=user.organisation_id, action="created", entity_type="task", entity_id=task.id, project_id=task.project_id, changes={"title": task.title})
    sync_task_notifications(db, task, user.timezone)
    db.commit()
    db.refresh(task)
    return task_out(db, user, task, project.name if project else None)


@router.get("/tasks/{task_id}")
def read_task(task_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_task(db, user, task_id)
    name = db.get(Project, task.project_id).name if task.project_id else None
    return task_out(db, user, task, name)


@router.patch("/tasks/{task_id}")
def update_task(task_id: uuid.UUID, payload: TaskPatch, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_task(db, user, task_id)
    require_edit_task(db, user, task)
    data = payload.model_dump(exclude_unset=True)
    for flag in ("clear_project", "clear_due_date", "clear_start_date", "clear_assignee", "tags"):
        data.pop(flag, None)
    if payload.clear_project:
        data["project_id"] = None
    if payload.clear_due_date:
        data["due_date"] = None
    if payload.clear_start_date:
        data["start_date"] = None
    if payload.clear_assignee:
        data["assignee_id"] = None
    if "project_id" in data and data["project_id"] is not None:
        project = get_project(db, user, data["project_id"])
        require_edit_project(db, user, project)
    start = data.get("start_date", task.start_date)
    due = data.get("due_date", task.due_date)
    if start and due and due < start:
        raise AppError(422, "validation_error", "Check the highlighted fields.", {"due_date": "Due date must be on or after the start date."})
    before_status = task.status
    for key, value in data.items():
        if key == "title" and isinstance(value, str):
            value = value.strip()
        if key == "status":
            _apply_status(task, value)
        else:
            setattr(task, key, value)
    task.updated_at = utcnow()
    if payload.tags is not None:
        _apply_tags(db, user, task, payload.tags)
    action = "status_changed" if task.status != before_status else "updated"
    log_activity(
        db,
        user=user,
        organisation_id=user.organisation_id,
        action=action,
        entity_type="task",
        entity_id=task.id,
        project_id=task.project_id,
        changes={"status": {"from": before_status, "to": task.status}} if action == "status_changed" else {"fields": list(data.keys())},
    )
    sync_task_notifications(db, task, user.timezone)
    db.commit()
    db.refresh(task)
    name = db.get(Project, task.project_id).name if task.project_id else None
    return task_out(db, user, task, name)


@router.patch("/tasks/{task_id}/status")
def update_task_status(task_id: uuid.UUID, payload: StatusIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_task(db, user, task_id)
    require_edit_task(db, user, task)
    previous = task.status
    _apply_status(task, payload.status)
    task.updated_at = utcnow()
    log_activity(
        db,
        user=user,
        organisation_id=user.organisation_id,
        action="status_changed",
        entity_type="task",
        entity_id=task.id,
        project_id=task.project_id,
        changes={"status": {"from": previous, "to": task.status}},
    )
    sync_task_notifications(db, task, user.timezone)
    db.commit()
    db.refresh(task)
    name = db.get(Project, task.project_id).name if task.project_id else None
    return task_out(db, user, task, name)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_task(db, user, task_id)
    require_edit_task(db, user, task)
    task.deleted_at = utcnow()
    task.updated_at = utcnow()
    log_activity(db, user=user, organisation_id=user.organisation_id, action="deleted", entity_type="task", entity_id=task.id, project_id=task.project_id)
    db.commit()
    return Response(status_code=204)


@router.get("/tasks/{task_id}/comments")
def list_task_comments(task_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_task(db, user, task_id)
    return _comments(db, "task", task.id)


@router.post("/tasks/{task_id}/comments", status_code=201)
def add_task_comment(task_id: uuid.UUID, payload: CommentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_task(db, user, task_id)
    project = db.get(Project, task.project_id) if task.project_id else None
    if not can_comment(db, user, project, task):
        raise AppError(403, "forbidden", "You cannot comment on this task.")
    return _add_comment(db, user, "task", task.id, payload.body, task.project_id)
