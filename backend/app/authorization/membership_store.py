"""Membership persistence: the only place outside policies that reads or writes
project_members rows.

These functions manage data; they do NOT decide permissions. Callers must call
authorize() first (e.g. PROJECT_MANAGE_MEMBERS) and own the transaction:
nothing here commits.

They live in the authorization package so that membership queries and owner
comparisons stay in one package, which the architecture guard enforces.
"""

import enum
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.authorization.helpers import is_project_member, is_project_owner
from app.models import Project, ProjectMember, Task, User


@dataclass(frozen=True)
class MemberRow:
    user: User
    joined_at: datetime
    is_owner: bool


class RemovalResult(enum.Enum):
    REMOVED = "removed"
    NOT_A_MEMBER = "not_a_member"
    IS_OWNER = "is_owner"


def add_member(db: Session, project: Project, user_id: uuid.UUID) -> ProjectMember | None:
    """Add `user_id` to `project`. Returns None if they are already a member."""
    if is_project_member(db, user_id, project.id):
        return None
    membership = ProjectMember(project_id=project.id, user_id=user_id)
    db.add(membership)
    db.flush()
    return membership


def _members_select(project: Project):
    return (
        select(User, ProjectMember.joined_at)
        .join(ProjectMember, ProjectMember.user_id == User.id)
        .where(ProjectMember.project_id == project.id)
    )


def _to_row(project: Project, user: User, joined_at: datetime) -> MemberRow:
    return MemberRow(user=user, joined_at=joined_at, is_owner=is_project_owner(user.id, project))


def list_members(db: Session, project: Project) -> list[MemberRow]:
    """Members of `project`, owner first, then by join time."""
    rows = [_to_row(project, user, joined_at) for user, joined_at in db.execute(_members_select(project))]
    return sorted(rows, key=lambda r: (not r.is_owner, r.joined_at, r.user.name))


def get_member(db: Session, project: Project, user_id: uuid.UUID) -> MemberRow | None:
    row = db.execute(_members_select(project).where(User.id == user_id)).first()
    return _to_row(project, *row) if row else None


def remove_member(db: Session, project: Project, user_id: uuid.UUID) -> RemovalResult:
    """Remove `user_id` from `project` and unassign them from the project's tasks.

    Both changes happen in the caller's transaction. The owner is never removed.
    """
    if is_project_owner(user_id, project):
        return RemovalResult.IS_OWNER

    result = db.execute(
        delete(ProjectMember).where(
            ProjectMember.project_id == project.id, ProjectMember.user_id == user_id
        )
    )
    if result.rowcount == 0:
        return RemovalResult.NOT_A_MEMBER

    db.execute(
        update(Task)
        .where(Task.project_id == project.id, Task.assignee_id == user_id)
        .values(assignee_id=None)
    )
    return RemovalResult.REMOVED


def member_counts_subquery():
    """Subquery of (project_id, member_count), for aggregate list queries."""
    return (
        select(ProjectMember.project_id, func.count().label("member_count"))
        .group_by(ProjectMember.project_id)
        .subquery()
    )
