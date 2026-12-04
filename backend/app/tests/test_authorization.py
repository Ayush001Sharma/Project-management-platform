"""Tests for the central PBAC layer, against a real (SQLite) database with real
users, projects, memberships and tasks."""

import logging
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.authorization import (
    Action,
    AuthorizationDenied,
    DecisionKind,
    PolicyRuleViolation,
    TaskCompletionNotAllowed,
    accessible_project_ids_query,
    authorize,
    evaluate,
)
from app.authorization import registry
from app.authorization.registry import registered_policies
from app.main import app
from app.models import Project, ProjectMember, Task, TaskStatus

# --- fixtures --------------------------------------------------------------------------------


@pytest.fixture()
def world(db, make_user, make_project, make_task):
    """A project with an owner, plain member, task creator, task assignee, and an outsider.

    The owner is auto-added as a member (by make_project), as the app will do.
    `task` was created by `creator`, assigned to `assignee`, and is in Todo.
    """
    owner = make_user(name="Owner")
    member = make_user(name="Member")
    creator = make_user(name="Creator")
    assignee = make_user(name="Assignee")
    outsider = make_user(name="Outsider")

    project = make_project(owner)
    for user in (member, creator, assignee):
        db.add(ProjectMember(project_id=project.id, user_id=user.id))
    db.commit()

    task = make_task(project, creator, assignee_id=assignee.id, description="Write the report")
    return SimpleNamespace(
        db=db,
        owner=owner,
        member=member,
        creator=creator,
        assignee=assignee,
        outsider=outsider,
        project=project,
        task=task,
    )


def allowed(w, actor: str, action: Action, resource: str, context=None) -> bool:
    """Run authorize() and report allow/deny; also checks evaluate() agrees."""
    user, res = getattr(w, actor), getattr(w, resource)
    decision = evaluate(user, action, res, db=w.db, context=context)
    try:
        assert authorize(user, action, res, db=w.db, context=context) is None
        result = True
    except (AuthorizationDenied, PolicyRuleViolation):
        result = False
    assert decision.allowed is result
    return result


def set_status(w, status: TaskStatus) -> None:
    w.task.status = status
    w.db.commit()


# --- the policy matrix: an allow and a deny case for every policy ----------------------------

MATRIX = [
    # project:view -> member
    ("owner", Action.PROJECT_VIEW, "project", True),
    ("member", Action.PROJECT_VIEW, "project", True),
    ("outsider", Action.PROJECT_VIEW, "project", False),
    # project:update -> owner
    ("owner", Action.PROJECT_UPDATE, "project", True),
    ("member", Action.PROJECT_UPDATE, "project", False),
    ("outsider", Action.PROJECT_UPDATE, "project", False),
    # project:delete -> owner
    ("owner", Action.PROJECT_DELETE, "project", True),
    ("member", Action.PROJECT_DELETE, "project", False),
    ("outsider", Action.PROJECT_DELETE, "project", False),
    # project:manage_members -> owner
    ("owner", Action.PROJECT_MANAGE_MEMBERS, "project", True),
    ("member", Action.PROJECT_MANAGE_MEMBERS, "project", False),
    ("outsider", Action.PROJECT_MANAGE_MEMBERS, "project", False),
    # task:create (resource = project) -> member
    ("member", Action.TASK_CREATE, "project", True),
    ("owner", Action.TASK_CREATE, "project", True),
    ("outsider", Action.TASK_CREATE, "project", False),
    # task:view -> member of the task's project
    ("member", Action.TASK_VIEW, "task", True),
    ("assignee", Action.TASK_VIEW, "task", True),
    ("outsider", Action.TASK_VIEW, "task", False),
    # task:update -> creator OR assignee (membership alone is not enough)
    ("creator", Action.TASK_UPDATE, "task", True),
    ("assignee", Action.TASK_UPDATE, "task", True),
    ("member", Action.TASK_UPDATE, "task", False),
    ("owner", Action.TASK_UPDATE, "task", False),
    ("outsider", Action.TASK_UPDATE, "task", False),
    # task:delete -> owner AND Todo (task is in Todo here)
    ("owner", Action.TASK_DELETE, "task", True),
    ("creator", Action.TASK_DELETE, "task", False),
    ("assignee", Action.TASK_DELETE, "task", False),
    ("member", Action.TASK_DELETE, "task", False),
    ("outsider", Action.TASK_DELETE, "task", False),
]


@pytest.mark.parametrize(
    ("actor", "action", "resource", "expected"),
    MATRIX,
    ids=[f"{a}-{act.value}-{'allow' if e else 'deny'}" for a, act, _, e in MATRIX],
)
def test_policy_matrix(world, actor, action, resource, expected):
    assert allowed(world, actor, action, resource) is expected


def test_matrix_has_allow_and_deny_case_for_every_forbidden_style_policy():
    covered = {(action, expected) for _, action, _, expected in MATRIX}
    for action in Action:
        if action is Action.TASK_COMPLETE:
            continue  # covered by the completion tests below
        assert (action, True) in covered, f"no allow test for {action.value}"
        assert (action, False) in covered, f"no deny test for {action.value}"


# --- denial reasons and exception types ------------------------------------------------------


@pytest.mark.parametrize(
    ("actor", "action", "resource", "reason"),
    [
        ("outsider", Action.PROJECT_VIEW, "project", "You are not a member of this project"),
        ("member", Action.PROJECT_UPDATE, "project", "Only the project owner can update this project"),
        ("member", Action.PROJECT_DELETE, "project", "Only the project owner can delete this project"),
        (
            "member",
            Action.PROJECT_MANAGE_MEMBERS,
            "project",
            "Only the project owner can manage project members",
        ),
        (
            "outsider",
            Action.TASK_CREATE,
            "project",
            "You must be a member of this project to create tasks",
        ),
        ("member", Action.TASK_UPDATE, "task", "Only the task creator or assignee can update this task"),
        ("member", Action.TASK_DELETE, "task", "Only the project owner can delete tasks"),
    ],
)
def test_denial_raises_403_with_reason(world, actor, action, resource, reason):
    with pytest.raises(AuthorizationDenied) as exc_info:
        authorize(getattr(world, actor), action, getattr(world, resource), db=world.db)
    exc = exc_info.value
    assert exc.status_code == 403
    assert exc.message == reason
    assert exc.reason == reason
    assert exc.action == action.value
    assert exc.resource_id == getattr(world, resource).id


# --- task:delete: both conditions required ---------------------------------------------------


@pytest.mark.parametrize(
    ("status", "expected"),
    [(TaskStatus.TODO, True), (TaskStatus.IN_PROGRESS, False), (TaskStatus.COMPLETED, False)],
)
def test_owner_can_delete_only_todo_tasks(world, status, expected):
    set_status(world, status)
    assert allowed(world, "owner", Action.TASK_DELETE, "task") is expected


def test_owner_deleting_non_todo_task_gets_status_reason(world):
    set_status(world, TaskStatus.IN_PROGRESS)
    with pytest.raises(AuthorizationDenied) as exc_info:
        authorize(world.owner, Action.TASK_DELETE, world.task, db=world.db)
    assert exc_info.value.message == "Only tasks in Todo status can be deleted"
    assert exc_info.value.status_code == 403


@pytest.mark.parametrize("actor", ["creator", "assignee", "member", "outsider"])
def test_non_owner_cannot_delete_even_todo_task(world, actor):
    assert world.task.status == TaskStatus.TODO
    assert allowed(world, actor, Action.TASK_DELETE, "task") is False


# --- task:complete ---------------------------------------------------------------------------


def completion_errors(world, task=None, context=None):
    task = task or world.task
    with pytest.raises(TaskCompletionNotAllowed) as exc_info:
        authorize(world.assignee, Action.TASK_COMPLETE, task, db=world.db, context=context)
    exc = exc_info.value
    assert exc.status_code == 422
    return exc.errors


def test_completion_allowed_when_everything_is_set(world):
    assert allowed(world, "assignee", Action.TASK_COMPLETE, "task") is True


def test_completion_without_assignee_is_rule_violation(world):
    world.task.assignee_id = None
    world.db.commit()
    decision = evaluate(world.creator, Action.TASK_COMPLETE, world.task, db=world.db)
    assert decision.allowed is False
    assert decision.kind is DecisionKind.RULE_VIOLATION
    assert completion_errors(world) == [{"field": "assignee_id", "message": "Task must have an assignee"}]


@pytest.mark.parametrize("title", ["", "   ", "\t\n"])
def test_completion_with_empty_title_is_denied(world, title):
    assert completion_errors(world, context={"title": title}) == [
        {"field": "title", "message": "Task must have a title"}
    ]


@pytest.mark.parametrize("description", [None, "", "   ", "\n\t "])
def test_completion_with_empty_or_whitespace_description_is_denied(world, description):
    world.task.description = description
    world.db.commit()
    assert completion_errors(world) == [
        {"field": "description", "message": "Task must have a description"}
    ]


def test_completion_lists_every_unmet_condition(world, make_task):
    bare = make_task(world.project, world.creator, title="   ", description="")
    assert completion_errors(world, task=bare) == [
        {"field": "assignee_id", "message": "Task must have an assignee"},
        {"field": "title", "message": "Task must have a title"},
        {"field": "description", "message": "Task must have a description"},
    ]


def test_completion_context_can_supply_missing_values(world, make_task):
    bare = make_task(world.project, world.creator, description=None)
    context = {"assignee_id": world.assignee.id, "description": "Now described"}
    assert authorize(world.creator, Action.TASK_COMPLETE, bare, db=world.db, context=context) is None


def test_completion_context_clearing_assignee_is_denied(world):
    assert world.task.assignee_id is not None
    assert completion_errors(world, context={"assignee_id": None}) == [
        {"field": "assignee_id", "message": "Task must have an assignee"}
    ]


def test_completion_context_blanking_description_is_denied(world):
    assert completion_errors(world, context={"description": "  "})[0]["field"] == "description"


def test_completion_context_does_not_mutate_the_task(world):
    evaluate(world.assignee, Action.TASK_COMPLETE, world.task, db=world.db, context={"assignee_id": None})
    assert world.task.assignee_id == world.assignee.id


# --- engine behaviour ------------------------------------------------------------------------


def test_every_action_has_a_registered_policy():
    assert set(registered_policies()) == set(Action)


def test_unknown_action_is_denied(world):
    decision = evaluate(world.owner, "project:explode", world.project, db=world.db)
    assert decision.allowed is False
    with pytest.raises(AuthorizationDenied) as exc_info:
        authorize(world.owner, "project:explode", world.project, db=world.db)
    assert exc_info.value.status_code == 403
    assert exc_info.value.message == "Unknown action"


def test_action_given_as_string_value_works(world):
    assert authorize(world.owner, "project:update", world.project, db=world.db) is None


def test_action_without_registered_policy_is_denied(world, monkeypatch):
    monkeypatch.delitem(registry._REGISTRY, Action.PROJECT_VIEW)
    with pytest.raises(AuthorizationDenied):
        authorize(world.owner, Action.PROJECT_VIEW, world.project, db=world.db)


def test_none_user_is_denied(world):
    with pytest.raises(AuthorizationDenied) as exc_info:
        authorize(None, Action.PROJECT_VIEW, world.project, db=world.db)
    assert exc_info.value.status_code == 403


@pytest.mark.parametrize(
    ("action", "resource"),
    [
        (Action.TASK_CREATE, "task"),  # expects a Project
        (Action.TASK_UPDATE, "project"),  # expects a Task
        (Action.PROJECT_VIEW, "task"),  # expects a Project
    ],
)
def test_wrong_resource_type_is_denied(world, action, resource):
    with pytest.raises(AuthorizationDenied) as exc_info:
        authorize(world.owner, action, getattr(world, resource), db=world.db)
    assert exc_info.value.message == "Invalid resource for this action"


def test_none_resource_is_denied(world):
    with pytest.raises(AuthorizationDenied):
        authorize(world.owner, Action.PROJECT_VIEW, None, db=world.db)


def test_registering_a_second_policy_for_an_action_fails():
    with pytest.raises(RuntimeError):
        registry.policy(Action.PROJECT_VIEW, resource=Project, rule="dup")(lambda *a: None)


def test_denials_are_logged_with_user_action_and_resource(world, caplog):
    with caplog.at_level(logging.INFO, logger="app.authorization"):
        with pytest.raises(AuthorizationDenied):
            authorize(world.member, Action.PROJECT_UPDATE, world.project, db=world.db)
    assert str(world.member.id) in caplog.text
    assert "project:update" in caplog.text
    assert str(world.project.id) in caplog.text


def test_allows_are_not_logged_as_denials(world, caplog):
    with caplog.at_level(logging.INFO, logger="app.authorization"):
        authorize(world.owner, Action.PROJECT_UPDATE, world.project, db=world.db)
    assert "denied" not in caplog.text


# --- edge cases ------------------------------------------------------------------------------


def test_project_view_relies_on_membership_row_not_ownership(world):
    """The owner is not special-cased: without a membership row they cannot view.

    In the app this never happens (the owner is auto-added and cannot be removed),
    but it proves the policy is membership-based as specified.
    """
    world.db.execute(
        ProjectMember.__table__.delete().where(
            ProjectMember.project_id == world.project.id, ProjectMember.user_id == world.owner.id
        )
    )
    world.db.commit()
    assert allowed(world, "owner", Action.PROJECT_VIEW, "project") is False
    assert allowed(world, "owner", Action.PROJECT_UPDATE, "project") is True


def test_creator_removed_from_project_can_neither_update_nor_view(world):
    """task:update requires membership too: a creator who was removed from the project
    must not keep write access (or read access through the update response)."""
    world.db.execute(
        ProjectMember.__table__.delete().where(
            ProjectMember.project_id == world.project.id, ProjectMember.user_id == world.creator.id
        )
    )
    world.db.commit()
    assert allowed(world, "creator", Action.TASK_UPDATE, "task") is False
    assert allowed(world, "creator", Action.TASK_VIEW, "task") is False


def test_assignee_who_is_not_creator_can_update(world):
    assert world.task.created_by != world.assignee.id
    assert allowed(world, "assignee", Action.TASK_UPDATE, "task") is True


def test_owner_who_is_also_creator_can_update_and_delete_todo_task(world, make_task):
    own_task = make_task(world.project, world.owner)
    world.own_task = own_task
    assert allowed(world, "owner", Action.TASK_UPDATE, "own_task") is True
    assert allowed(world, "owner", Action.TASK_DELETE, "own_task") is True


def test_unassigned_task_does_not_match_anonymous_assignee(world, make_task):
    unassigned = make_task(world.project, world.creator)
    world.unassigned = unassigned
    assert allowed(world, "member", Action.TASK_UPDATE, "unassigned") is False


def test_accessible_project_ids_query_returns_only_member_projects(world, make_user, make_project):
    other_owner = make_user(name="Other owner")
    other_project = make_project(other_owner)

    def ids_for(user):
        return set(world.db.scalars(accessible_project_ids_query(user)))

    assert ids_for(world.member) == {world.project.id}
    assert ids_for(world.outsider) == set()
    assert ids_for(other_owner) == {other_project.id}

    world.db.add(ProjectMember(project_id=other_project.id, user_id=world.member.id))
    world.db.commit()
    assert ids_for(world.member) == {world.project.id, other_project.id}

    # Usable as a subquery to scope list queries centrally.
    visible_tasks = world.db.scalars(
        select(Task).where(Task.project_id.in_(accessible_project_ids_query(world.outsider)))
    ).all()
    assert visible_tasks == []


# --- HTTP mapping through the existing handlers ----------------------------------------------


@app.get("/__test__/authz/denied")
def _raise_denied():
    raise AuthorizationDenied("Only the project owner can update this project", action="project:update")


@app.get("/__test__/authz/completion")
def _raise_completion():
    from app.authorization import Violation

    raise TaskCompletionNotAllowed(
        [Violation("assignee_id", "Task must have an assignee"), Violation("title", "Task must have a title")]
    )


def test_authorization_denied_renders_403_envelope(client):
    response = client.get("/__test__/authz/denied")
    assert response.status_code == 403
    assert response.json() == {
        "success": False,
        "message": "Only the project owner can update this project",
        "errors": {"action": "project:update"},
    }


def test_task_completion_not_allowed_renders_422_envelope(client):
    response = client.get("/__test__/authz/completion")
    assert response.status_code == 422
    assert response.json() == {
        "success": False,
        "message": "Task cannot be marked as Completed",
        "errors": [
            {"field": "assignee_id", "message": "Task must have an assignee"},
            {"field": "title", "message": "Task must have a title"},
        ],
    }
