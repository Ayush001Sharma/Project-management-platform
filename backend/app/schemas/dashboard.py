from app.schemas.base import APIModel
from app.schemas.project import ProjectListItem
from app.schemas.task import TaskResponse


class DashboardStats(APIModel):
    total_projects: int
    active_projects: int
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    recent_projects: list[ProjectListItem]
    recent_tasks: list[TaskResponse]
