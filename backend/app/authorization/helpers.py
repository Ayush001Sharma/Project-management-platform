"""Ownership/membership primitives. These live ONLY in the authorization package.

Routers and services must not compare owner/creator/assignee ids or query
memberships themselves; they call authorize(), or use
accessible_project_ids_query() to scope list queries.
"""

import uuid

from sqlalchemy import ColumnElement, Select, select
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember, Task, User


def is_project_member(db: Session, user_id: uuid.UUID, project_id: uuid.UUID) -> bool:
    stmt = (
        select(ProjectMember.id)
        .where(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
        .limit(1)
    )
    return db.scalar(stmt) is not None


def is_project_owner(user_id: uuid.UUID, project: Project) -> bool:
    return project.owner_id == user_id


def accessible_project_ids_query(user: User) -> Select[tuple[uuid.UUID]]:
    """SELECT of the ids of every project `user` is a member of.

    Use it to scope list/search/dashboard queries, e.g.
    ``select(Task).where(Task.project_id.in_(accessible_project_ids_query(user)))``.
    """
    return select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)


def tasks_assigned_to(user_id: uuid.UUID) -> ColumnElement[bool]:
    """Filter condition: tasks assigned to `user_id`.

    A data filter (e.g. "My Tasks"), not a permission check. It lives here because
    assignee comparisons are reserved for this package by the architecture guard.
    """
    return Task.assignee_id == user_id
