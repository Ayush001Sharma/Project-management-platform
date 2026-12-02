"""Task business logic.

/{task_id} operations follow: load (404) -> authorize() -> act. All listing goes
through one query builder that is always scoped to the user's projects.
"""

import uuid
from typing import Any

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.authorization import (
    Action,
    accessible_project_ids_query,
    authorize,
    ensure_assignee_is_member,
    tasks_assigned_to,
)
from app.core.exceptions import NotFoundError
from app.models import Task, TaskPriority, TaskStatus, User
from app.schemas.task import TaskCreate, TaskListFilters, TaskPage, TaskResponse
from app.services.project_service import get_project_or_404

LIKE_ESCAPE = "!"
_PRIORITY_RANK = case(
    {TaskPriority.LOW: 1, TaskPriority.MEDIUM: 2, TaskPriority.HIGH: 3},
    value=Task.priority,
)


def get_task_or_404(db: Session, task_id: uuid.UUID) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("Task not found")
    return task


def _with_relations(stmt: Select) -> Select:
    # Many-to-one joins: one query, no N+1.
    return stmt.options(joinedload(Task.project), joinedload(Task.creator), joinedload(Task.assignee))


# --- create / read / delete ------------------------------------------------------------------


def create_task(db: Session, user: User, project_id: uuid.UUID, data: TaskCreate) -> TaskResponse:
    project = get_project_or_404(db, project_id)
    authorize(user, Action.TASK_CREATE, project, db=db)
    if data.assignee_id is not None:
        ensure_assignee_is_member(db, project.id, data.assignee_id)

    task = Task(
        project_id=project.id,
        title=data.title,
        description=data.description,
        assignee_id=data.assignee_id,
        priority=data.priority,
        status=TaskStatus.TODO,
        due_date=data.due_date,
        created_by=user.id,
    )
    db.add(task)
    db.commit()
    return TaskResponse.model_validate(task)


def get_task(db: Session, user: User, task_id: uuid.UUID) -> TaskResponse:
    task = get_task_or_404(db, task_id)
    authorize(user, Action.TASK_VIEW, task, db=db)
    return TaskResponse.model_validate(task)


def delete_task(db: Session, user: User, task_id: uuid.UUID) -> None:
    task = get_task_or_404(db, task_id)
    authorize(user, Action.TASK_DELETE, task, db=db)
    db.delete(task)
    db.commit()


# --- update (shared by PUT and PATCH) --------------------------------------------------------


def update_task(db: Session, user: User, task_id: uuid.UUID, changes: dict[str, Any]) -> TaskResponse:
    """Apply `changes` (only the fields to change; values may be None to clear).

    load -> task:update -> assignee validation -> task:complete on the proposed
    state whenever the resulting status is Completed -> save.
    """
    task = get_task_or_404(db, task_id)
    authorize(user, Action.TASK_UPDATE, task, db=db)

    new_assignee = changes.get("assignee_id")
    if new_assignee is not None:
        ensure_assignee_is_member(db, task.project_id, new_assignee)

    # Checked whenever the task ends up Completed: newly completed, or already
    # Completed and being edited (an edit must not break the completion rules).
    if changes.get("status", task.status) == TaskStatus.COMPLETED:
        context = {
            field: changes[field] for field in ("assignee_id", "title", "description") if field in changes
        }
        authorize(user, Action.TASK_COMPLETE, task, db=db, context=context)

    for field, value in changes.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return TaskResponse.model_validate(task)


# --- listing ---------------------------------------------------------------------------------


def _escape_like(term: str) -> str:
    return (
        term.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )


def _conditions(user: User, filters: TaskListFilters, project_id: uuid.UUID | None) -> list:
    conditions = [Task.project_id.in_(accessible_project_ids_query(user))]
    if project_id is not None:
        conditions.append(Task.project_id == project_id)
    if filters.status is not None:
        conditions.append(Task.status == filters.status)
    if filters.priority is not None:
        conditions.append(Task.priority == filters.priority)
    if filters.assigned_to_me:
        conditions.append(tasks_assigned_to(user.id))
    if filters.assignee_id is not None:
        conditions.append(tasks_assigned_to(filters.assignee_id))
    if filters.search:
        pattern = f"%{_escape_like(filters.search)}%"
        conditions.append(
            or_(
                Task.title.ilike(pattern, escape=LIKE_ESCAPE),
                Task.description.ilike(pattern, escape=LIKE_ESCAPE),
            )
        )
    return conditions


def _ordering(filters: TaskListFilters) -> list:
    descending = filters.order == "desc"

    def directed(column):
        return column.desc() if descending else column.asc()

    if filters.sort_by == "priority":
        keys = [directed(_PRIORITY_RANK)]
    elif filters.sort_by == "due_date":
        # Tasks without a due date always come last, in both directions and on every DB.
        keys = [Task.due_date.is_(None).asc(), directed(Task.due_date)]
    else:
        keys = [directed(Task.created_at)]
    return [*keys, Task.id.asc()]  # deterministic tiebreak


def list_tasks(
    db: Session, user: User, filters: TaskListFilters, project_id: uuid.UUID | None = None
) -> TaskPage:
    """The one listing path for /api/tasks and /api/projects/{id}/tasks.

    Always limited to projects the user is a member of. If a project_id is given,
    it must exist (404) and the user must be allowed to view it (403).
    """
    if project_id is not None:
        project = get_project_or_404(db, project_id)
        authorize(user, Action.PROJECT_VIEW, project, db=db)

    conditions = _conditions(user, filters, project_id)
    total = db.scalar(select(func.count()).select_from(Task).where(*conditions)) or 0
    stmt = (
        _with_relations(select(Task))
        .where(*conditions)
        .order_by(*_ordering(filters))
        .offset((filters.page - 1) * filters.limit)
        .limit(filters.limit)
    )
    items = [TaskResponse.model_validate(task) for task in db.scalars(stmt).unique()]
    return TaskPage(
        items=items,
        page=filters.page,
        limit=filters.limit,
        total=total,
        total_pages=(total + filters.limit - 1) // filters.limit,
    )


def recent_tasks(db: Session, user: User, limit: int = 5) -> list[TaskResponse]:
    """Most recently updated tasks in the user's projects."""
    stmt = (
        _with_relations(select(Task))
        .where(Task.project_id.in_(accessible_project_ids_query(user)))
        .order_by(Task.updated_at.desc(), Task.id.asc())
        .limit(limit)
    )
    return [TaskResponse.model_validate(task) for task in db.scalars(stmt).unique()]
