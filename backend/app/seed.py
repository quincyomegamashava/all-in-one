"""Create the organisation, owner and default categories. Demo rows are optional and removable."""

from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.constants import CATEGORIES
from app.models import Organisation, Project, ProjectCategory, ProjectMilestone, Task, User, UserSettings
from app.security import hash_password, utcnow
from app.timeutil import today_local


def seed(db: Session) -> User:
    settings = get_settings()
    org = db.query(Organisation).filter(Organisation.name == settings.organisation_name).one_or_none()
    if org is None:
        org = Organisation(name=settings.organisation_name, created_at=utcnow(), updated_at=utcnow())
        db.add(org)
        db.flush()
    admin = db.query(User).filter(User.is_owner.is_(True)).one_or_none()
    if admin is None:
        if not settings.admin_email or not settings.admin_password:
            raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD to create the owner account.")
        if len(settings.admin_password) < 10:
            raise SystemExit("ADMIN_PASSWORD must be at least 10 characters.")
        admin = User(
            organisation_id=org.id,
            email=settings.admin_email.lower(),
            password_hash=hash_password(settings.admin_password),
            name=settings.admin_name or "Quincy Mashava",
            timezone="Africa/Harare",
            role="admin",
            is_owner=True,
            is_active=True,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(admin)
        db.flush()
        db.add(UserSettings(user_id=admin.id, theme="system"))
        org.owner_id = admin.id
    for name, colour in CATEGORIES:
        exists = (
            db.query(ProjectCategory)
            .filter(ProjectCategory.organisation_id == org.id, ProjectCategory.name == name, ProjectCategory.deleted_at.is_(None))
            .one_or_none()
        )
        if exists is None:
            db.add(
                ProjectCategory(
                    organisation_id=org.id,
                    owner_id=admin.id,
                    name=name,
                    colour=colour,
                    created_at=utcnow(),
                    updated_at=utcnow(),
                )
            )
    if settings.seed_demo:
        _demo(db, org, admin)
    db.commit()
    return admin


def _demo(db: Session, org: Organisation, admin: User) -> None:
    if db.query(Project).filter(Project.is_demo.is_(True)).count():
        return
    today = today_local(admin.timezone)
    portal = Project(
        organisation_id=org.id,
        owner_id=admin.id,
        name="Simone client portal",
        description="DEMO DATA — sample freelance project. Remove with python -m app.cli clear-demo.",
        objectives="Give Simone a private place to track client work.",
        expected_outcomes="A working project and task list.",
        status="Active",
        priority="High",
        currency="USD",
        budget=2500,
        tax_rate=15,
        start_date=today - timedelta(days=14),
        target_date=today + timedelta(days=30),
        is_demo=True,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    internal = Project(
        organisation_id=org.id,
        owner_id=admin.id,
        name="DevOps checklist",
        description="DEMO DATA — sample internal project.",
        status="Planning",
        priority="Medium",
        currency="ZiG",
        is_demo=True,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    done = Project(
        organisation_id=org.id,
        owner_id=admin.id,
        name="Completed sample",
        description="DEMO DATA",
        status="Completed",
        priority="Low",
        currency="USD",
        is_demo=True,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add_all([portal, internal, done])
    db.flush()
    db.add(ProjectMilestone(project_id=portal.id, owner_id=admin.id, title="First client review", due_date=today + timedelta(days=3), status="Not Started", created_at=utcnow(), updated_at=utcnow()))
    db.add_all(
        [
            Task(organisation_id=org.id, owner_id=admin.id, project_id=portal.id, title="Confirm hosting", status="Completed", priority="High", due_date=today - timedelta(days=2), completed_at=utcnow(), is_demo=True, created_at=utcnow(), updated_at=utcnow()),
            Task(organisation_id=org.id, owner_id=admin.id, project_id=portal.id, title="Collect brand notes", status="To Do", priority="Critical", due_date=today - timedelta(days=1), is_demo=True, created_at=utcnow(), updated_at=utcnow()),
            Task(organisation_id=org.id, owner_id=admin.id, project_id=portal.id, title="Draft the sitemap", status="In Progress", priority="Medium", due_date=today + timedelta(days=2), is_demo=True, created_at=utcnow(), updated_at=utcnow()),
            Task(organisation_id=org.id, owner_id=admin.id, project_id=internal.id, title="Write backup steps", status="To Do", priority="Low", due_date=today + timedelta(days=10), is_demo=True, created_at=utcnow(), updated_at=utcnow()),
        ]
    )


def clear_demo(db: Session) -> int:
    from app.models import Comment, ProjectMember, ProjectMilestone, ProjectNote

    projects = db.query(Project).filter(Project.is_demo.is_(True)).all()
    project_ids = [row.id for row in projects]
    task_ids = [row.id for row in db.query(Task).filter(Task.is_demo.is_(True)).all()]
    if project_ids:
        db.query(ProjectMember).filter(ProjectMember.project_id.in_(project_ids)).delete(synchronize_session=False)
        db.query(ProjectNote).filter(ProjectNote.project_id.in_(project_ids)).delete(synchronize_session=False)
        db.query(ProjectMilestone).filter(ProjectMilestone.project_id.in_(project_ids)).delete(synchronize_session=False)
        db.query(Comment).filter(Comment.entity_type == "project", Comment.entity_id.in_(project_ids)).delete(synchronize_session=False)
    if task_ids:
        db.query(Comment).filter(Comment.entity_type == "task", Comment.entity_id.in_(task_ids)).delete(synchronize_session=False)
        db.query(Task).filter(Task.id.in_(task_ids)).delete(synchronize_session=False)
    removed = len(projects)
    if project_ids:
        db.query(Project).filter(Project.id.in_(project_ids)).delete(synchronize_session=False)
    db.commit()
    return removed
