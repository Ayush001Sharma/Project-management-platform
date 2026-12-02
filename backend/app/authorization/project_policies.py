"""Policies whose resource is a Project."""

from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.authorization.actions import Action
from app.authorization.decision import Decision
from app.authorization.helpers import is_project_member, is_project_owner
from app.authorization.registry import policy
from app.models import Project, User


@policy(Action.PROJECT_VIEW, resource=Project, rule="User is a member of the project")
def can_view_project(user: User, project: Project, db: Session, context: Mapping[str, Any]) -> Decision:
    # Membership row only: the owner passes because they are auto-added as a member.
    if is_project_member(db, user.id, project.id):
        return Decision.allow("User is a project member")
    return Decision.forbid("You are not a member of this project")


def _owner_only(user: User, project: Project, denial: str) -> Decision:
    if is_project_owner(user.id, project):
        return Decision.allow("User is the project owner")
    return Decision.forbid(denial)


@policy(Action.PROJECT_UPDATE, resource=Project, rule="User is the project owner")
def can_update_project(user: User, project: Project, db: Session, context: Mapping[str, Any]) -> Decision:
    return _owner_only(user, project, "Only the project owner can update this project")


@policy(Action.PROJECT_DELETE, resource=Project, rule="User is the project owner")
def can_delete_project(user: User, project: Project, db: Session, context: Mapping[str, Any]) -> Decision:
    return _owner_only(user, project, "Only the project owner can delete this project")


@policy(Action.PROJECT_MANAGE_MEMBERS, resource=Project, rule="User is the project owner")
def can_manage_members(user: User, project: Project, db: Session, context: Mapping[str, Any]) -> Decision:
    return _owner_only(user, project, "Only the project owner can manage project members")
