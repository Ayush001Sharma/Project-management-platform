"""Concurrency: assigning a task to a user while that user is removed from the project.

The invariant "a task's assignee is a member of its project" must hold even when the
assignment and the removal run in parallel transactions. Needs real row locks, so it
runs only against PostgreSQL (TEST_DATABASE_URL); SQLite serialises writers anyway.
"""

import threading
import time

import pytest
from sqlalchemy import select

from app.authorization import ensure_assignee_is_member, membership_store
from app.models import Project, ProjectMember, Task
from app.tests.conftest import USING_SQLITE

pytestmark = pytest.mark.skipif(USING_SQLITE, reason="needs PostgreSQL row locking (set TEST_DATABASE_URL)")


def test_member_removed_while_being_assigned_ends_up_unassigned(
    session_factory, make_user, make_project, make_task, db
):
    owner = make_user(name="Owner")
    assignee = make_user(name="Assignee")
    project = make_project(owner)
    db.add(ProjectMember(project_id=project.id, user_id=assignee.id))
    db.commit()
    task = make_task(project, owner)

    # Transaction A (task update): validates the assignee and sets it, not yet committed.
    assigning = session_factory()
    ensure_assignee_is_member(assigning, project.id, assignee.id)
    assigning.get(Task, task.id).assignee_id = assignee.id
    assigning.flush()

    # Transaction B (member removal) runs while A is still open.
    removal_error: list[BaseException] = []

    def remove() -> None:
        removing = session_factory()
        try:
            membership_store.remove_member(removing, removing.get(Project, project.id), assignee.id)
            removing.commit()
        except BaseException as exc:  # pragma: no cover - reported below
            removal_error.append(exc)
        finally:
            removing.close()

    remover = threading.Thread(target=remove)
    remover.start()
    time.sleep(0.5)  # let B reach its DELETE/UPDATE before A commits
    assigning.commit()
    assigning.close()
    remover.join(timeout=10)
    assert not remover.is_alive() and not removal_error

    db.expire_all()
    assert _membership_id(db, project.id, assignee.id) is None
    assert db.get(Task, task.id).assignee_id is None, "task left assigned to a removed member"


def _membership_id(db, project_id, user_id):
    return db.scalar(
        select(ProjectMember.id).where(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
    )
