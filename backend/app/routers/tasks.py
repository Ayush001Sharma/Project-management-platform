import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models import User
from app.routers.projects import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.schemas.common import ApiResponse, ErrorResponse, success_response
from app.schemas.task import TaskListQuery, TaskPage, TaskPatch, TaskReplace, TaskResponse
from app.services import task_service

router = APIRouter(prefix="/tasks", tags=["Tasks"])

TASK_NOT_FOUND = {404: {"model": ErrorResponse, "description": "Task not found"}}
UPDATE_ERRORS = {
    **UNAUTHORIZED,
    **FORBIDDEN,
    **TASK_NOT_FOUND,
    422: {
        "model": ErrorResponse,
        "description": (
            "Validation failed, the assignee is not a project member, or the task cannot be "
            "Completed (every unmet condition is listed)"
        ),
    },
}
UPDATE_RULES = (
    "Only the task's creator or assignee may update it (`task:update`). "
    "Any status may move to any other. Whenever the resulting status is Completed, the task "
    "(after this change) must have an assignee, a title and a description (`task:complete`), "
    "otherwise 422 lists every unmet condition. A new assignee must be a project member."
)


LIST_DESCRIPTION = (
    "Always limited to projects you are a member of. Filters combine with AND. `search` is a "
    "case-insensitive substring match on title and description (`%` and `_` match literally). "
    "Sorted by `sort_by` then by id for a stable order; tasks without a due date sort last when "
    "sorting by `due_date`. A page past the end returns no items with correct totals."
)


@router.get(
    "",
    response_model=ApiResponse[TaskPage],
    summary="List, search and filter tasks",
    description=LIST_DESCRIPTION
    + " If `project_id` is given, the project must exist (404) and you must be a member (403).",
    responses={**UNAUTHORIZED, **FORBIDDEN, **NOT_FOUND},
)
def list_tasks(
    params: Annotated[TaskListQuery, Query()],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    page = task_service.list_tasks(db, current_user, params, project_id=params.project_id)
    return success_response(page, "Tasks retrieved")


@router.get(
    "/{task_id}",
    response_model=ApiResponse[TaskResponse],
    summary="Get a task",
    description="Requires membership of the task's project (`task:view`).",
    responses={**UNAUTHORIZED, **FORBIDDEN, **TASK_NOT_FOUND},
)
def get_task(task_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return success_response(task_service.get_task(db, current_user, task_id), "Task retrieved")


@router.put(
    "/{task_id}",
    response_model=ApiResponse[TaskResponse],
    summary="Replace a task",
    description=(
        "All editable fields are required; `description`, `assignee_id` and `due_date` may be null. "
        + UPDATE_RULES
    ),
    responses=UPDATE_ERRORS,
)
def replace_task(
    task_id: uuid.UUID,
    payload: TaskReplace,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = task_service.update_task(db, current_user, task_id, payload.changes())
    return success_response(task, "Task updated")


@router.patch(
    "/{task_id}",
    response_model=ApiResponse[TaskResponse],
    summary="Partially update a task",
    description=(
        "Send any subset of fields. Absent fields are kept; an explicit null clears "
        "`description`, `assignee_id` or `due_date`. " + UPDATE_RULES
    ),
    responses=UPDATE_ERRORS,
)
def patch_task(
    task_id: uuid.UUID,
    payload: TaskPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = task_service.update_task(db, current_user, task_id, payload.changes())
    return success_response(task, "Task updated")


@router.delete(
    "/{task_id}",
    response_model=ApiResponse[None],
    summary="Delete a task",
    description="Only the project owner may delete, and only tasks in Todo (`task:delete`).",
    responses={**UNAUTHORIZED, **FORBIDDEN, **TASK_NOT_FOUND},
)
def delete_task(task_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    task_service.delete_task(db, current_user, task_id)
    return success_response(None, "Task deleted")
