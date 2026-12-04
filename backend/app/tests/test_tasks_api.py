import uuid
from types import SimpleNamespace

import pytest

from app.tests.api_helpers import (
    DASHBOARD,
    TASKS,
    add_member,
    assert_error,
    remove_member,
    create_project,
    create_task,
    patch_task,
    project_tasks_url,
    task_url,
)


@pytest.fixture()
def team(client, api_user):
    """Project owned by `owner`; members `creator`, `assignee`, `other`; `stranger` is outside."""
    owner, creator, assignee, other, stranger = (
        api_user("Owner"),
        api_user("Creator"),
        api_user("Assignee"),
        api_user("Other"),
        api_user("Stranger"),
    )
    project = create_project(client, owner, name="Team project")
    for user in (creator, assignee, other):
        add_member(client, owner, project["id"], user)
    task = create_task(
        client, creator, project["id"], title="Write docs", description="Explain it", assignee_id=assignee.id
    )
    return SimpleNamespace(
        owner=owner, creator=creator, assignee=assignee, other=other, stranger=stranger, project=project, task=task
    )


# --- authentication --------------------------------------------------------------------------

SOME_ID = "00000000-0000-0000-0000-000000000001"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", project_tasks_url(SOME_ID)),
        ("get", project_tasks_url(SOME_ID)),
        ("get", TASKS),
        ("get", task_url(SOME_ID)),
        ("put", task_url(SOME_ID)),
        ("patch", task_url(SOME_ID)),
        ("delete", task_url(SOME_ID)),
        ("get", DASHBOARD),
    ],
)
def test_every_endpoint_requires_authentication(client, method, path):
    kwargs = {"json": {"title": "x"}} if method in ("post", "put", "patch") else {}
    response = getattr(client, method)(path, **kwargs)
    assert_error(response, 401)
    assert response.headers["www-authenticate"] == "Bearer"


# --- create ----------------------------------------------------------------------------------


def test_member_creates_task(client, team):
    response = client.post(
        project_tasks_url(team.project["id"]),
        json={"title": "  New task  ", "status": "Completed"},  # status is not accepted on create
        headers=team.other.headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True and body["message"] == "Task created"
    data = body["data"]
    assert data["title"] == "New task"
    assert data["status"] == "Todo"
    assert data["priority"] == "Medium"
    assert data["description"] is None and data["assignee"] is None and data["due_date"] is None
    assert data["creator"] == {"id": str(team.other.id), "name": "Other"}
    assert data["project"] == {"id": team.project["id"], "name": "Team project"}
    assert {"id", "created_at", "updated_at"} <= set(data)


def test_create_with_all_fields(client, team):
    data = create_task(
        client,
        team.creator,
        team.project["id"],
        title="Full",
        description="Details",
        assignee_id=team.assignee.id,
        priority="High",
        due_date="2020-01-01T09:30:00Z",  # past due dates are allowed
    )
    assert data["assignee"] == {"id": str(team.assignee.id), "name": "Assignee"}
    assert (data["priority"], data["description"]) == ("High", "Details")
    assert data["due_date"] == "2020-01-01T09:30:00Z"


def test_owner_is_a_member_and_can_create(client, team):
    assert create_task(client, team.owner, team.project["id"])["creator"]["id"] == str(team.owner.id)


def test_non_member_cannot_create(client, team):
    response = client.post(project_tasks_url(team.project["id"]), json={"title": "x"}, headers=team.stranger.headers)
    assert assert_error(response, 403)["message"] == "You must be a member of this project to create tasks"


def test_create_in_unknown_project_is_404(client, team):
    response = client.post(project_tasks_url(uuid.uuid4()), json={"title": "x"}, headers=team.stranger.headers)
    assert assert_error(response, 404)["message"] == "Project not found"


@pytest.mark.parametrize("who", ["stranger", "unknown"])
def test_assignee_must_be_a_project_member(client, team, who):
    assignee_id = str(team.stranger.id) if who == "stranger" else str(uuid.uuid4())
    response = client.post(
        project_tasks_url(team.project["id"]),
        json={"title": "x", "assignee_id": assignee_id},
        headers=team.creator.headers,
    )
    body = assert_error(response, 422)
    assert body["message"] == "Assignee must be a member of the project"
    assert body["errors"] == [{"field": "assignee_id", "message": "Assignee must be a member of the project"}]


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"title": ""}, "title"),
        ({"title": "   "}, "title"),
        ({"title": "t" * 201}, "title"),
        ({}, "title"),
        ({"title": "x", "priority": "Urgent"}, "priority"),
        ({"title": "x", "priority": "high"}, "priority"),
        ({"title": "x", "description": "d" * 5001}, "description"),
        ({"title": "x", "due_date": "not a date"}, "due_date"),
        ({"title": "x", "assignee_id": "nope"}, "assignee_id"),
    ],
)
def test_create_validation_errors(client, team, payload, field):
    response = client.post(project_tasks_url(team.project["id"]), json=payload, headers=team.creator.headers)
    body = assert_error(response, 422)
    assert [e["field"] for e in body["errors"]] == [field]


def test_invalid_priority_lists_allowed_values(client, team):
    response = client.post(
        project_tasks_url(team.project["id"]), json={"title": "x", "priority": "Urgent"}, headers=team.creator.headers
    )
    message = assert_error(response, 422)["errors"][0]["message"]
    assert all(value in message for value in ("Low", "Medium", "High"))


# --- view ------------------------------------------------------------------------------------


def test_member_views_task(client, team):
    response = client.get(task_url(team.task["id"]), headers=team.other.headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == team.task["id"]
    assert data["creator"]["id"] == str(team.creator.id)
    assert data["assignee"]["id"] == str(team.assignee.id)
    assert data["project"]["id"] == team.project["id"]
    assert "password" not in response.text


def test_non_member_cannot_view_task(client, team):
    assert_error(client.get(task_url(team.task["id"]), headers=team.stranger.headers), 403)


def test_missing_task_is_404(client, team):
    assert assert_error(client.get(task_url(uuid.uuid4()), headers=team.owner.headers), 404)["message"] == "Task not found"


def test_invalid_task_id_is_422(client, team):
    assert_error(client.get(task_url("nope"), headers=team.owner.headers), 422)


# --- update permissions ----------------------------------------------------------------------


@pytest.mark.parametrize("who", ["creator", "assignee"])
def test_creator_or_assignee_can_update(client, team, who):
    response = patch_task(client, getattr(team, who), team.task["id"], title="Renamed")
    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Renamed"


def test_unrelated_member_cannot_update(client, team):
    body = assert_error(patch_task(client, team.other, team.task["id"], title="x"), 403)
    assert body["message"] == "Only the task creator or assignee can update this task"


def test_project_owner_who_is_neither_creator_nor_assignee_cannot_update(client, team):
    """Spec-literal: task:update is creator OR assignee; ownership alone is not enough."""
    body = assert_error(patch_task(client, team.owner, team.task["id"], title="x"), 403)
    assert body["message"] == "Only the task creator or assignee can update this task"
    put = client.put(
        task_url(team.task["id"]),
        json={
            "title": "x",
            "description": None,
            "assignee_id": None,
            "priority": "Low",
            "status": "Todo",
            "due_date": None,
        },
        headers=team.owner.headers,
    )
    assert_error(put, 403)


def test_stranger_cannot_update(client, team):
    assert_error(patch_task(client, team.stranger, team.task["id"], title="x"), 403)


def test_update_missing_task_is_404(client, team):
    assert_error(patch_task(client, team.creator, uuid.uuid4(), title="x"), 404)


def test_update_changes_updated_at(client, team):
    data = patch_task(client, team.creator, team.task["id"], priority="High").json()["data"]
    assert data["updated_at"] > team.task["updated_at"]
    assert data["created_at"] == team.task["created_at"]


# --- PUT vs PATCH ----------------------------------------------------------------------------


def test_patch_keeps_absent_fields(client, team):
    patch_task(client, team.creator, team.task["id"], due_date="2030-05-01T00:00:00Z")
    data = patch_task(client, team.creator, team.task["id"], priority="Low").json()["data"]
    assert data["priority"] == "Low"
    assert data["title"] == "Write docs"
    assert data["description"] == "Explain it"
    assert data["assignee"]["id"] == str(team.assignee.id)
    assert data["due_date"] == "2030-05-01T00:00:00Z"
    assert data["status"] == "Todo"


@pytest.mark.parametrize(("field", "response_key"), [("description", "description"), ("assignee_id", "assignee"), ("due_date", "due_date")])
def test_patch_with_explicit_null_clears_nullable_fields(client, team, field, response_key):
    patch_task(client, team.creator, team.task["id"], due_date="2030-05-01T00:00:00Z")
    response = client.patch(task_url(team.task["id"]), json={field: None}, headers=team.creator.headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data[response_key] is None
    assert data["title"] == "Write docs"


@pytest.mark.parametrize("field", ["title", "priority", "status"])
def test_patch_with_null_for_required_field_is_422(client, team, field):
    response = client.patch(task_url(team.task["id"]), json={field: None}, headers=team.creator.headers)
    assert [e["field"] for e in assert_error(response, 422)["errors"]] == [field]


def test_empty_patch_is_a_no_op(client, team):
    response = client.patch(task_url(team.task["id"]), json={}, headers=team.creator.headers)
    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Write docs"


FULL_PUT = {
    "title": "Replaced",
    "description": None,
    "assignee_id": None,
    "priority": "High",
    "status": "In Progress",
    "due_date": None,
}


def test_put_replaces_all_fields(client, team):
    response = client.put(task_url(team.task["id"]), json=FULL_PUT, headers=team.creator.headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert (data["title"], data["priority"], data["status"]) == ("Replaced", "High", "In Progress")
    assert data["description"] is None and data["assignee"] is None and data["due_date"] is None


def test_put_requires_every_field(client, team):
    payload = {"title": "Only a title"}
    body = assert_error(client.put(task_url(team.task["id"]), json=payload, headers=team.creator.headers), 422)
    assert {e["field"] for e in body["errors"]} == {"description", "assignee_id", "priority", "status", "due_date"}


@pytest.mark.parametrize("method", ["put", "patch"])
def test_assigning_to_non_member_is_422(client, team, method):
    payload = {**FULL_PUT, "assignee_id": str(team.stranger.id)} if method == "put" else {"assignee_id": str(team.stranger.id)}
    response = getattr(client, method)(task_url(team.task["id"]), json=payload, headers=team.creator.headers)
    assert assert_error(response, 422)["message"] == "Assignee must be a member of the project"


def test_reassigning_to_another_member_works(client, team):
    data = patch_task(client, team.creator, team.task["id"], assignee_id=team.other.id).json()["data"]
    assert data["assignee"]["id"] == str(team.other.id)
    # The previous assignee lost update rights; the new one has them.
    assert_error(patch_task(client, team.assignee, team.task["id"], title="x"), 403)
    assert patch_task(client, team.other, team.task["id"], title="y").status_code == 200


# --- completion ------------------------------------------------------------------------------


def test_status_can_move_freely_between_non_completed_states(client, team):
    for status in ("In Progress", "Todo", "In Progress"):
        assert patch_task(client, team.creator, team.task["id"], status=status).json()["data"]["status"] == status


def test_complete_with_everything_set(client, team):
    response = patch_task(client, team.assignee, team.task["id"], status="Completed")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "Completed"


def test_complete_without_assignee_is_422(client, team):
    task = create_task(client, team.creator, team.project["id"], title="Unassigned", description="Has one")
    body = assert_error(patch_task(client, team.creator, task["id"], status="Completed"), 422)
    assert body["message"] == "Task cannot be marked as Completed"
    assert body["errors"] == [{"field": "assignee_id", "message": "Task must have an assignee"}]


@pytest.mark.parametrize("description", [None, "", "   "])
def test_complete_lists_all_unmet_conditions(client, team, description):
    task = create_task(client, team.creator, team.project["id"], title="Bare")
    response = client.patch(
        task_url(task["id"]), json={"status": "Completed", "description": description}, headers=team.creator.headers
    )
    body = assert_error(response, 422)
    assert body["errors"] == [
        {"field": "assignee_id", "message": "Task must have an assignee"},
        {"field": "description", "message": "Task must have a description"},
    ]
    # Nothing was saved.
    assert client.get(task_url(task["id"]), headers=team.creator.headers).json()["data"]["status"] == "Todo"


def test_single_patch_can_set_assignee_description_and_complete(client, team):
    task = create_task(client, team.creator, team.project["id"], title="Bare")
    response = patch_task(
        client, team.creator, task["id"], assignee_id=team.assignee.id, description="Done", status="Completed"
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert (data["status"], data["assignee"]["id"], data["description"]) == ("Completed", str(team.assignee.id), "Done")


def test_put_to_completed_checks_the_new_values(client, team):
    response = client.put(
        task_url(team.task["id"]), json={**FULL_PUT, "status": "Completed"}, headers=team.creator.headers
    )
    assert [e["field"] for e in assert_error(response, 422)["errors"]] == ["assignee_id", "description"]


def test_clearing_assignee_while_completing_fails(client, team):
    response = client.patch(
        task_url(team.task["id"]), json={"status": "Completed", "assignee_id": None}, headers=team.creator.headers
    )
    assert assert_error(response, 422)["errors"] == [{"field": "assignee_id", "message": "Task must have an assignee"}]


@pytest.mark.parametrize("change", [{"description": None}, {"description": "   "}, {"assignee_id": None}])
def test_editing_completed_task_cannot_break_completion_rules(client, team, change):
    assert patch_task(client, team.assignee, team.task["id"], status="Completed").status_code == 200
    response = client.patch(task_url(team.task["id"]), json=change, headers=team.creator.headers)
    assert_error(response, 422)
    data = client.get(task_url(team.task["id"]), headers=team.creator.headers).json()["data"]
    assert data["status"] == "Completed" and data["description"] == "Explain it" and data["assignee"] is not None


def test_completed_task_can_still_be_edited_validly_and_reopened(client, team):
    patch_task(client, team.assignee, team.task["id"], status="Completed")
    assert patch_task(client, team.creator, team.task["id"], priority="High").status_code == 200
    reopened = patch_task(client, team.creator, team.task["id"], status="Todo")
    assert reopened.json()["data"]["status"] == "Todo"
    # Once reopened, the assignee may be cleared again.
    cleared = client.patch(task_url(team.task["id"]), json={"assignee_id": None}, headers=team.creator.headers)
    assert cleared.status_code == 200


# --- delete ----------------------------------------------------------------------------------


def test_owner_deletes_todo_task(client, team):
    response = client.delete(task_url(team.task["id"]), headers=team.owner.headers)
    assert response.status_code == 200
    assert response.json() == {"success": True, "message": "Task deleted", "data": None}
    assert_error(client.get(task_url(team.task["id"]), headers=team.owner.headers), 404)


@pytest.mark.parametrize("status", ["In Progress", "Completed"])
def test_owner_cannot_delete_non_todo_task(client, team, status):
    assert patch_task(client, team.assignee, team.task["id"], status=status).status_code == 200
    body = assert_error(client.delete(task_url(team.task["id"]), headers=team.owner.headers), 403)
    assert body["message"] == "Only tasks in Todo status can be deleted"


@pytest.mark.parametrize("who", ["creator", "assignee", "other", "stranger"])
def test_non_owner_cannot_delete_todo_task(client, team, who):
    response = client.delete(task_url(team.task["id"]), headers=getattr(team, who).headers)
    assert_error(response, 403)
    assert client.get(task_url(team.task["id"]), headers=team.owner.headers).status_code == 200


def test_delete_missing_task_is_404(client, team):
    assert_error(client.delete(task_url(uuid.uuid4()), headers=team.owner.headers), 404)


# --- removed members --------------------------------------------------------------------------


@pytest.mark.parametrize("method", ["patch", "put"])
def test_creator_removed_from_project_cannot_update_or_read_the_task(client, team, method):
    """A creator who was removed from the project is no longer a member: updating the task
    (or reading it back through the update response) is a 403, like viewing it."""
    remove_member(client, team.owner, team.project["id"], team.creator)
    full = {
        "title": "Hijacked",
        "description": "d",
        "assignee_id": None,
        "priority": "High",
        "status": "In Progress",
        "due_date": None,
    }
    body = {} if method == "patch" else full
    response = getattr(client, method)(task_url(team.task["id"]), json=body, headers=team.creator.headers)
    error = assert_error(response, 403)
    assert "Write docs" not in response.text
    assert error["message"] == "You are not a member of this project"
    unchanged = client.get(task_url(team.task["id"]), headers=team.owner.headers).json()["data"]
    assert unchanged["title"] == "Write docs"
