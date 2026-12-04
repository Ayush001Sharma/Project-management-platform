"""Policies about tasks. task:create acts on a Project; the others act on a Task."""

from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.authorization.actions import Action
from app.authorization.decision import Decision, Violation
from app.authorization.helpers import is_project_member, is_project_owner
from app.authorization.project_policies import can_view_project
from app.authorization.registry import policy
from app.models import Project, Task, TaskStatus, User


@policy(Action.TASK_CREATE, resource=Project, rule="User is a member of the project")
def can_create_task(user: User, project: Project, db: Session, context: Mapping[str, Any]) -> Decision:
    if is_project_member(db, user.id, project.id):
        return Decision.allow("User is a project member")
    return Decision.forbid("You must be a member of this project to create tasks")


@policy(Action.TASK_VIEW, resource=Task, rule="User is a member of the task's project")
def can_view_task(user: User, task: Task, db: Session, context: Mapping[str, Any]) -> Decision:
    # Delegate to the project:view policy instead of duplicating the membership rule.
    return can_view_project(user, task.project, db, context)


@policy(
    Action.TASK_UPDATE,
    resource=Task,
    rule="User is a member of the task's project AND is the task creator or the task assignee",
)
def can_update_task(user: User, task: Task, db: Session, context: Mapping[str, Any]) -> Decision:
    # Per the spec, project membership alone is not enough. It is still required, so a
    # creator who was removed from the project can no longer change (or read back) the task.
    if not is_project_member(db, user.id, task.project_id):
        return Decision.forbid("You are not a member of this project")
    if task.created_by == user.id:
        return Decision.allow("User created the task")
    if task.assignee_id is not None and task.assignee_id == user.id:
        return Decision.allow("User is the task assignee")
    return Decision.forbid("Only the task creator or assignee can update this task")


@policy(
    Action.TASK_DELETE,
    resource=Task,
    rule="Task status is Todo AND user is the owner of the task's project",
)
def can_delete_task(user: User, task: Task, db: Session, context: Mapping[str, Any]) -> Decision:
    if not is_project_owner(user.id, task.project):
        return Decision.forbid("Only the project owner can delete tasks")
    if task.status != TaskStatus.TODO:
        return Decision.forbid("Only tasks in Todo status can be deleted")
    return Decision.allow("User owns the project and the task is in Todo")


_MISSING = object()


def _effective(task: Task, context: Mapping[str, Any], field: str) -> Any:
    """The value `field` would have after the proposed change (context wins, even if None)."""
    value = context.get(field, _MISSING)
    return getattr(task, field) if value is _MISSING else value


def _is_blank(value: Any) -> bool:
    return not isinstance(value, str) or not value.strip()


@policy(
    Action.TASK_COMPLETE,
    resource=Task,
    rule="Task has an assignee AND a non-empty title AND a non-empty description",
)
def can_complete_task(user: User, task: Task, db: Session, context: Mapping[str, Any]) -> Decision:
    """Business rule for moving a task to Completed.

    Evaluated on the task as it would be after the proposed change: keys present in
    `context` (assignee_id, title, description) override stored values. Who may make
    the change is a separate check (task:update). Every unmet condition is reported.
    """
    violations: list[Violation] = []
    if _effective(task, context, "assignee_id") is None:
        violations.append(Violation("assignee_id", "Task must have an assignee"))
    if _is_blank(_effective(task, context, "title")):
        violations.append(Violation("title", "Task must have a title"))
    if _is_blank(_effective(task, context, "description")):
        violations.append(Violation("description", "Task must have a description"))

    if violations:
        return Decision.rule_violation("Task cannot be marked as Completed", violations)
    return Decision.allow("Task meets all completion requirements")
