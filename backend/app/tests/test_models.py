import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.models import Project, ProjectMember, Task, TaskPriority, TaskStatus, User


def _count(db, model, **filters) -> int:
    stmt = select(func.count()).select_from(model)
    for column, value in filters.items():
        stmt = stmt.where(getattr(model, column) == value)
    return db.scalar(stmt)


def test_email_is_stored_lowercase(db, make_user):
    user = make_user(email="  MiXed@Example.COM ")
    db.refresh(user)
    assert user.email == "mixed@example.com"


def test_duplicate_email_is_rejected(db, make_user):
    make_user(email="dup@example.com")
    db.add(User(name="Other", email="DUP@example.com", password_hash="x"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_duplicate_membership_is_rejected(db, make_user, make_project):
    owner = make_user()
    project = make_project(owner)
    db.add(ProjectMember(project_id=project.id, user_id=owner.id))
    with pytest.raises(IntegrityError):
        db.commit()


def test_deleting_project_cascades_to_members_and_tasks(db, make_user, make_project, make_task):
    owner = make_user()
    other = make_user()
    project = make_project(owner)
    db.add(ProjectMember(project_id=project.id, user_id=other.id))
    db.commit()
    make_task(project, owner)
    make_task(project, owner, assignee_id=other.id)
    assert _count(db, ProjectMember) == 2
    assert _count(db, Task) == 2

    db.delete(project)
    db.commit()

    assert _count(db, Project) == 0
    assert _count(db, ProjectMember) == 0
    assert _count(db, Task) == 0
    assert _count(db, User) == 2  # users are untouched


def test_deleting_assignee_sets_task_assignee_to_null(db, make_user, make_project, make_task):
    owner = make_user()
    assignee = make_user()
    project = make_project(owner)
    task = make_task(project, owner, assignee_id=assignee.id)
    assert task.assignee_id == assignee.id

    db.delete(assignee)
    db.commit()
    db.refresh(task)

    assert task.assignee_id is None
    assert _count(db, Task) == 1


def test_owner_with_projects_cannot_be_deleted(db, make_user, make_project):
    owner = make_user()
    make_project(owner)
    db.delete(owner)
    with pytest.raises(IntegrityError):
        db.commit()


def test_task_defaults_and_stored_values(db, make_user, make_project, make_task):
    owner = make_user()
    project = make_project(owner)
    task = make_task(project, owner)
    db.refresh(task)

    assert task.status is TaskStatus.TODO
    assert task.priority is TaskPriority.MEDIUM
    assert task.created_at is not None and task.updated_at is not None
    assert task.assignee_id is None and task.due_date is None
    # Enums are stored using their exact display values.
    stored = db.execute(text("select status, priority from tasks")).one()
    assert tuple(stored) == ("Todo", "Medium")


def test_in_progress_status_uses_display_value(db, make_user, make_project, make_task):
    owner = make_user()
    task = make_task(make_project(owner), owner, status=TaskStatus.IN_PROGRESS)
    assert db.scalar(text("select status from tasks where id = :id"), {"id": task.id.hex}) == (
        "In Progress"
    )


@pytest.mark.parametrize(
    ("column", "bad_value"),
    [("status", "Done"), ("priority", "Urgent")],
)
def test_invalid_enum_value_is_rejected_by_check_constraint(
    db, make_user, make_project, column, bad_value
):
    owner = make_user()
    project = make_project(owner)
    values = {"status": "Todo", "priority": "Low", column: bad_value}
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "insert into tasks (id, project_id, title, created_by, priority, status) "
                "values (:id, :project_id, 'x', :created_by, :priority, :status)"
            ),
            {
                "id": uuid.uuid4().hex,
                "project_id": project.id.hex,
                "created_by": owner.id.hex,
                **values,
            },
        )
