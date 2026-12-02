import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models import User
from app.routers.projects import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.routers.tasks import LIST_DESCRIPTION
from app.schemas.common import ApiResponse, ErrorResponse, success_response
from app.schemas.task import TaskCreate, TaskListFilters, TaskPage, TaskResponse
from app.services import task_service

router = APIRouter(prefix="/projects/{project_id}/tasks", tags=["Tasks"])


@router.post(
    "",
    response_model=ApiResponse[TaskResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a task in a project",
    description=(
        "Requires project membership (`task:create`). The task starts in Todo with the current "
        "user as creator. An assignee must be a project member. Past due dates are allowed."
    ),
    responses={
        **UNAUTHORIZED,
        **FORBIDDEN,
        **NOT_FOUND,
        422: {"model": ErrorResponse, "description": "Validation failed or assignee is not a member"},
    },
)
def create_task(
    project_id: uuid.UUID,
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = task_service.create_task(db, current_user, project_id, payload)
    return success_response(task, "Task created")


@router.get(
    "",
    response_model=ApiResponse[TaskPage],
    summary="List a project's tasks",
    description="Requires project membership (`project:view`). " + LIST_DESCRIPTION,
    responses={**UNAUTHORIZED, **FORBIDDEN, **NOT_FOUND},
)
def list_project_tasks(
    project_id: uuid.UUID,
    params: Annotated[TaskListFilters, Query()],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    page = task_service.list_tasks(db, current_user, params, project_id=project_id)
    return success_response(page, "Tasks retrieved")
