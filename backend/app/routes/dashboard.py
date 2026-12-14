from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.access import require_ai, visible_projects, visible_tasks
from app.ai.service import BriefingOutput, complete_json, open_provider, record_usage, assert_budget
from app.database import get_db
from app.deps import get_current_user
from app.errors import AppError
from app.models import ActivityLog, AIRecommendation, DailyBriefing, Project, ProjectMember, ProjectMilestone, Task, User
from app.progress import progress_percent
from app.security import utcnow
from app.serialize import task_counts
from app.timeutil import today_local, week_start_utc
from app.ai.providers import ProviderError

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _visible_activity(db: Session, user: User):
    query = db.query(ActivityLog).filter(ActivityLog.organisation_id == user.organisation_id)
    if user.role == "admin":
        return query
    project_ids = [row[0] for row in db.query(ProjectMember.project_id).filter(ProjectMember.user_id == user.id).all()]
    if not project_ids:
        return query.filter(ActivityLog.actor_id == user.id)
    return query.filter((ActivityLog.project_id.in_(project_ids)) | (ActivityLog.actor_id == user.id))


def computed_briefing(db: Session, user: User) -> dict:
    today = today_local(user.timezone)
    horizon = today + timedelta(days=7)
    tasks = visible_tasks(db, user).all()
    overdue = [task for task in tasks if task.due_date and task.due_date < today and task.status != "Completed"]
    due_today = [task for task in tasks if task.due_date == today and task.status != "Completed"]
    upcoming = [task for task in tasks if task.due_date and today <= task.due_date <= horizon and task.status != "Completed"]
    priorities = sorted(due_today + overdue, key=lambda task: ({"Critical": 0, "High": 1, "Medium": 2, "Low": 3}.get(task.priority, 4), task.due_date or today))[:5]
    projects = visible_projects(db, user).filter(Project.archived_at.is_(None), Project.status == "Active").all()
    behind = []
    overdue_ids = {task.project_id for task in overdue if task.project_id}
    for project in projects:
        if project.id in overdue_ids or project.status == "On Hold":
            behind.append(f"{project.name}: overdue work" if project.id in overdue_ids else f"{project.name}: on hold")
    return {
        "source": "computed",
        "generated_at": None,
        "priorities_today": [task.title for task in priorities],
        "needs_attention": [f"{task.title} (due {task.due_date.isoformat()})" for task in overdue[:8]],
        "falling_behind": behind[:8],
        "deadlines": [f"{task.title} · {task.due_date.isoformat()}" for task in upcoming[:8]],
        "risks": [],
        "improvements": [],
        "opportunities": [],
    }


@router.get("/summary")
def summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = today_local(user.timezone)
    horizon = today + timedelta(days=7)
    week_start = week_start_utc(user.timezone)
    projects = visible_projects(db, user)
    tasks = visible_tasks(db, user)
    active = projects.filter(Project.status == "Active", Project.archived_at.is_(None)).count()
    completed_projects = projects.filter(Project.status == "Completed").count()
    pending = tasks.filter(Task.status != "Completed").count()
    overdue = tasks.filter(Task.status != "Completed", Task.due_date.isnot(None), Task.due_date < today).count()
    weekly = tasks.filter(Task.status == "Completed", Task.completed_at.isnot(None), Task.completed_at >= week_start).count()
    upcoming_tasks = (
        tasks.filter(Task.status != "Completed", Task.due_date.isnot(None), Task.due_date >= today, Task.due_date <= horizon)
        .order_by(Task.due_date.asc())
        .limit(12)
        .all()
    )
    names = {row.id: row.name for row in db.query(Project).filter(Project.id.in_([task.project_id for task in upcoming_tasks if task.project_id])).all()}
    deadlines = [
        {"kind": "task", "id": task.id, "title": task.title, "due_date": task.due_date, "project_id": task.project_id, "project_name": names.get(task.project_id)}
        for task in upcoming_tasks
    ]
    project_rows = projects.filter(Project.archived_at.is_(None), Project.status.notin_(["Cancelled"])).order_by(Project.updated_at.desc()).limit(8).all()
    counts = task_counts(db, [row.id for row in project_rows])
    progress = []
    for row in project_rows:
        stats = counts.get(row.id, {"total": 0, "completed": 0})
        progress.append(
            {
                "id": row.id,
                "name": row.name,
                "status": row.status,
                "progress": progress_percent(row.progress_override, stats["total"], stats["completed"]),
            }
        )
    status_counts = {name: tasks.filter(Task.status == name).count() for name in ("To Do", "In Progress", "Under Review", "Completed")}
    activity = (
        _visible_activity(db, user).order_by(ActivityLog.created_at.desc()).limit(8).all()
    )
    recommendations = []
    if user.role != "client":
        rec_query = db.query(AIRecommendation).filter(
            AIRecommendation.organisation_id == user.organisation_id,
            AIRecommendation.deleted_at.is_(None),
        )
        if user.role != "admin":
            visible_ids = [row.id for row in projects.all()]
            rec_query = rec_query.filter(AIRecommendation.entity_id.in_(visible_ids or [user.id]))
        seen_entities: set = set()
        for row in rec_query.order_by(AIRecommendation.created_at.desc()).limit(30).all():
            if row.entity_id in seen_entities:
                continue
            seen_entities.add(row.entity_id)
            recommendations.append(
                {
                    "id": row.id,
                    "feature": row.feature,
                    "entity_type": row.entity_type,
                    "entity_id": row.entity_id,
                    "summary": (row.output or {}).get("summary") or row.output_text[:180],
                    "created_at": row.created_at,
                }
            )
            if len(recommendations) == 5:
                break
    milestones = (
        db.query(ProjectMilestone)
        .join(Project, Project.id == ProjectMilestone.project_id)
        .filter(
            Project.organisation_id == user.organisation_id,
            Project.deleted_at.is_(None),
            ProjectMilestone.deleted_at.is_(None),
            ProjectMilestone.due_date.isnot(None),
            ProjectMilestone.due_date >= today,
            ProjectMilestone.due_date <= horizon,
            ProjectMilestone.status != "Done",
        )
    )
    if user.role != "admin":
        milestones = milestones.join(ProjectMember, ProjectMember.project_id == Project.id).filter(ProjectMember.user_id == user.id)
    for row in milestones.limit(8).all():
        deadlines.append({"kind": "milestone", "id": row.id, "title": row.title, "due_date": row.due_date, "project_id": row.project_id, "project_name": None})
    deadlines.sort(key=lambda item: item["due_date"] or today)
    return {
        "active_projects": active,
        "completed_projects": completed_projects,
        "pending_tasks": pending,
        "overdue_tasks": overdue,
        "upcoming_deadlines": deadlines[:12],
        "weekly_tasks_completed": weekly,
        "project_progress": progress,
        "task_status_counts": status_counts,
        "recent_activity": [
            {"id": row.id, "action": row.action, "entity_type": row.entity_type, "entity_id": row.entity_id, "source": row.source, "created_at": row.created_at}
            for row in activity
        ],
        "ai_recommendations": recommendations,
        "briefing": computed_briefing(db, user),
    }


@router.get("/briefing")
def briefing(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    base = computed_briefing(db, user)
    latest = (
        db.query(DailyBriefing)
        .filter(DailyBriefing.user_id == user.id, DailyBriefing.source == "ai")
        .order_by(DailyBriefing.created_at.desc())
        .first()
    )
    if latest:
        return {"source": "ai", "generated_at": latest.created_at, **latest.content, "computed": base}
    return base


@router.post("/briefing/generate")
def generate_briefing(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_ai(user)
    assert_budget(db, user)
    facts = computed_briefing(db, user)
    provider = open_provider()
    messages = [
        {"role": "system", "content": "Return JSON only with keys priorities_today, needs_attention, falling_behind, deadlines, risks, improvements, opportunities. Each value is a list of short strings. Use only the facts given."},
        {"role": "user", "content": str({key: facts[key] for key in ("priorities_today", "needs_attention", "falling_behind", "deadlines")})},
    ]
    try:
        parsed, result = complete_json(provider, messages, BriefingOutput)
    except ProviderError as exc:
        raise AppError(503, exc.code, str(exc)) from exc
    record_usage(db, user, provider=provider.name, model=result.model, feature="daily_briefing", result=result)
    row = DailyBriefing(
        organisation_id=user.organisation_id,
        user_id=user.id,
        briefing_date=today_local(user.timezone),
        content=parsed.model_dump(),
        source="ai",
        created_at=utcnow(),
    )
    db.add(row)
    db.commit()
    return {"source": "ai", "generated_at": row.created_at, **parsed.model_dump()}
