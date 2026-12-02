"""Dashboard statistics, computed with aggregate queries over the user's projects."""

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.authorization import accessible_project_ids_query
from app.models import Project, Task, TaskStatus, User
from app.schemas.dashboard import DashboardStats
from app.services.project_service import list_projects
from app.services.task_service import recent_tasks

RECENT_LIMIT = 5


def get_stats(db: Session, user: User) -> DashboardStats:
    accessible = accessible_project_ids_query(user)

    total_projects = db.scalar(
        select(func.count()).select_from(Project).where(Project.id.in_(accessible))
    )

    is_completed = Task.status == TaskStatus.COMPLETED
    total_tasks, completed_tasks = db.execute(
        select(
            func.count(Task.id),
            func.coalesce(func.sum(case((is_completed, 1), else_=0)), 0),
        ).where(Task.project_id.in_(accessible))
    ).one()

    # Active = has at least one task that is not Completed.
    active_projects = db.scalar(
        select(func.count(func.distinct(Task.project_id))).where(
            Task.project_id.in_(accessible), Task.status != TaskStatus.COMPLETED
        )
    )

    return DashboardStats(
        total_projects=total_projects or 0,
        active_projects=active_projects or 0,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        pending_tasks=total_tasks - completed_tasks,
        recent_projects=list_projects(db, user, limit=RECENT_LIMIT),
        recent_tasks=recent_tasks(db, user, limit=RECENT_LIMIT),
    )
