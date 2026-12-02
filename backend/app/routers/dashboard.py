from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models import User
from app.routers.projects import UNAUTHORIZED
from app.schemas.common import ApiResponse, success_response
from app.schemas.dashboard import DashboardStats
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/stats",
    response_model=ApiResponse[DashboardStats],
    summary="Dashboard statistics",
    description=(
        "Everything is limited to projects the current user is a member of.\n\n"
        "- `total_projects`: projects the user is a member of.\n"
        "- `active_projects`: projects with at least one task whose status is not Completed "
        "(a project with no tasks, or only Completed tasks, is not active).\n"
        "- `total_tasks`: all tasks in those projects.\n"
        "- `completed_tasks`: tasks with status Completed.\n"
        "- `pending_tasks`: tasks with status other than Completed (Todo or In Progress).\n"
        "- `recent_projects`: the 5 newest projects, with member and task counts.\n"
        "- `recent_tasks`: the 5 most recently updated tasks."
    ),
    responses=UNAUTHORIZED,
)
def get_stats(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return success_response(dashboard_service.get_stats(db, current_user), "Dashboard statistics")
