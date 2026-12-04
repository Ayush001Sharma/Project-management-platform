"""Relationship-based validation rules (not permissions).

They raise 422, not 403: the caller is allowed to act, but the data is invalid.
"""

import uuid

from sqlalchemy.orm import Session

from app.authorization.helpers import is_project_member
from app.core.exceptions import UnprocessableEntityError

ASSIGNEE_NOT_MEMBER = "Assignee must be a member of the project"


def ensure_assignee_is_member(db: Session, project_id: uuid.UUID, assignee_id: uuid.UUID) -> None:
    """Raise 422 unless `assignee_id` is a member of the project (unknown users included).

    The membership row stays share-locked until the caller commits, so removing that
    member concurrently waits and then unassigns the task, instead of leaving it
    assigned to a non-member.
    """
    if not is_project_member(db, assignee_id, project_id, lock=True):
        raise UnprocessableEntityError(
            ASSIGNEE_NOT_MEMBER,
            errors=[{"field": "assignee_id", "message": ASSIGNEE_NOT_MEMBER}],
        )
