import uuid

import pytest
from sqlalchemy import func, select

from app.models import Project, ProjectMember, Task, TaskStatus

PROJECTS = "/api/projects"


def project_url(project_id) -> str:
    return f"{PROJECTS}/{project_id}"


def create_project(client, user, name="Alpha", description="First project") -> dict:
    response = client.post(PROJECTS, json={"name": name, "description": description}, headers=user.headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def add_member(client, owner, project_id, user) -> None:
    response = client.post(
        f"{project_url(project_id)}/members", json={"user_id": str(user.id)}, headers=owner.headers
    )
    assert response.status_code == 201, response.text


def add_task(db, project_id, creator_id, status=TaskStatus.TODO, assignee_id=None) -> Task:
    task = Task(
        project_id=uuid.UUID(str(project_id)),
        created_by=creator_id,
        title="Task",
        status=status,
        assignee_id=assignee_id,
    )
    db.add(task)
    db.commit()
    return task


def count(db, model, **filters) -> int:
    stmt = select(func.count()).select_from(model)
    for column, value in filters.items():
        stmt = stmt.where(getattr(model, column) == value)
    return db.scalar(stmt)


def assert_envelope_error(response, status_code):
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["success"] is False
    assert set(body) == {"success", "message", "errors"}
    return body


@pytest.fixture()
def users(api_user):
    owner, member, stranger = api_user("Owner"), api_user("Member"), api_user("Stranger")
    return owner, member, stranger


# --- authentication --------------------------------------------------------------------------

SOME_ID = "00000000-0000-0000-0000-000000000001"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", PROJECTS),
        ("get", PROJECTS),
        ("get", f"{PROJECTS}/{SOME_ID}"),
        ("put", f"{PROJECTS}/{SOME_ID}"),
        ("delete", f"{PROJECTS}/{SOME_ID}"),
        ("get", f"{PROJECTS}/{SOME_ID}/members"),
        ("post", f"{PROJECTS}/{SOME_ID}/members"),
        ("delete", f"{PROJECTS}/{SOME_ID}/members/{SOME_ID}"),
    ],
)
def test_every_endpoint_requires_authentication(client, method, path):
    kwargs = {"json": {"name": "x"}} if method in ("post", "put") else {}
    response = getattr(client, method)(path, **kwargs)
    assert_envelope_error(response, 401)
    assert response.headers["www-authenticate"] == "Bearer"


# --- create ----------------------------------------------------------------------------------


def test_create_project(client, db, users):
    owner, _, _ = users
    response = client.post(
        PROJECTS, json={"name": "  Alpha  ", "description": "  The first  "}, headers=owner.headers
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True and body["message"] == "Project created"
    data = body["data"]
    assert data["name"] == "Alpha"
    assert data["description"] == "The first"
    assert data["owner"] == {"id": str(owner.id), "name": "Owner"}
    assert {"id", "created_at", "updated_at"} <= set(data)

    project_id = uuid.UUID(data["id"])
    assert count(db, Project, id=project_id) == 1
    assert count(db, ProjectMember, project_id=project_id, user_id=owner.id) == 1


def test_owner_appears_in_members_after_create(client, users):
    owner, _, _ = users
    project = create_project(client, owner)
    members = client.get(f"{project_url(project['id'])}/members", headers=owner.headers).json()["data"]
    assert [(m["id"], m["is_owner"]) for m in members] == [(str(owner.id), True)]


def test_create_without_description(client, users):
    owner, _, _ = users
    response = client.post(PROJECTS, json={"name": "No desc"}, headers=owner.headers)
    assert response.status_code == 201
    assert response.json()["data"]["description"] is None
    blank = client.post(PROJECTS, json={"name": "Blank", "description": "   "}, headers=owner.headers)
    assert blank.json()["data"]["description"] is None


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"name": ""}, "name"),
        ({"name": "   "}, "name"),
        ({"name": "n" * 101}, "name"),
        ({}, "name"),
        ({"name": "ok", "description": "d" * 2001}, "description"),
    ],
)
def test_create_validation_errors(client, users, payload, field):
    owner, _, _ = users
    body = assert_envelope_error(client.post(PROJECTS, json=payload, headers=owner.headers), 422)
    assert [e["field"] for e in body["errors"]] == [field]


def test_create_accepts_boundary_lengths(client, users):
    owner, _, _ = users
    response = client.post(PROJECTS, json={"name": "n" * 100, "description": "d" * 2000}, headers=owner.headers)
    assert response.status_code == 201


# --- list ------------------------------------------------------------------------------------


def test_list_shows_only_member_projects_newest_first(client, users):
    owner, member, stranger = users
    first = create_project(client, owner, name="First")
    second = create_project(client, owner, name="Second")
    strangers = create_project(client, stranger, name="Stranger's")

    data = client.get(PROJECTS, headers=owner.headers).json()["data"]
    assert [p["id"] for p in data] == [second["id"], first["id"]]
    assert strangers["id"] not in {p["id"] for p in data}

    assert client.get(PROJECTS, headers=member.headers).json()["data"] == []
    stranger_ids = [p["id"] for p in client.get(PROJECTS, headers=stranger.headers).json()["data"]]
    assert stranger_ids == [strangers["id"]]


def test_list_includes_projects_user_was_added_to(client, users):
    owner, member, _ = users
    project = create_project(client, owner)
    assert client.get(PROJECTS, headers=member.headers).json()["data"] == []
    add_member(client, owner, project["id"], member)
    data = client.get(PROJECTS, headers=member.headers).json()["data"]
    assert [p["id"] for p in data] == [project["id"]]
    assert data[0]["owner"] == {"id": str(owner.id), "name": "Owner"}


def test_list_counts(client, db, users):
    owner, member, _ = users
    busy = create_project(client, owner, name="Busy")
    empty = create_project(client, owner, name="Empty")
    add_member(client, owner, busy["id"], member)
    add_task(db, busy["id"], owner.id)
    add_task(db, busy["id"], owner.id, status=TaskStatus.COMPLETED)
    add_task(db, busy["id"], member.id, assignee_id=member.id)

    data = {p["name"]: p for p in client.get(PROJECTS, headers=owner.headers).json()["data"]}
    assert (data["Busy"]["member_count"], data["Busy"]["task_count"]) == (2, 3)
    assert (data["Empty"]["member_count"], data["Empty"]["task_count"]) == (1, 0)
    assert {"id", "name", "description", "owner", "created_at", "updated_at"} <= set(data["Busy"])


# --- get -------------------------------------------------------------------------------------


def test_get_project_as_member(client, db, users):
    owner, member, _ = users
    project = create_project(client, owner)
    add_member(client, owner, project["id"], member)
    add_task(db, project["id"], owner.id)
    add_task(db, project["id"], owner.id, status=TaskStatus.IN_PROGRESS)
    add_task(db, project["id"], owner.id, status=TaskStatus.IN_PROGRESS)
    add_task(db, project["id"], owner.id, status=TaskStatus.COMPLETED)

    response = client.get(project_url(project["id"]), headers=member.headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == project["id"]
    assert data["owner"]["id"] == str(owner.id)
    assert [(m["id"], m["is_owner"]) for m in data["members"]] == [
        (str(owner.id), True),
        (str(member.id), False),
    ]
    assert {"id", "name", "email", "joined_at", "is_owner"} == set(data["members"][0])
    assert data["task_summary"] == {
        "total": 4,
        "by_status": {"Todo": 1, "In Progress": 2, "Completed": 1},
    }


def test_get_project_task_summary_when_empty(client, users):
    owner, _, _ = users
    project = create_project(client, owner)
    summary = client.get(project_url(project["id"]), headers=owner.headers).json()["data"]["task_summary"]
    assert summary == {"total": 0, "by_status": {"Todo": 0, "In Progress": 0, "Completed": 0}}


def test_get_project_as_non_member_is_403(client, users):
    owner, _, stranger = users
    project = create_project(client, owner)
    body = assert_envelope_error(client.get(project_url(project["id"]), headers=stranger.headers), 403)
    assert body["message"] == "You are not a member of this project"


def test_get_missing_project_is_404_before_authorization(client, users):
    _, _, stranger = users
    # The stranger is a member of nothing, so a 403 here would mean authorization ran first.
    body = assert_envelope_error(client.get(project_url(uuid.uuid4()), headers=stranger.headers), 404)
    assert body["message"] == "Project not found"


def test_get_with_invalid_uuid_is_422(client, users):
    owner, _, _ = users
    body = assert_envelope_error(client.get(project_url("not-a-uuid"), headers=owner.headers), 422)
    assert body["errors"][0]["field"] == "project_id"


# --- update ----------------------------------------------------------------------------------


def test_owner_updates_project(client, users):
    owner, _, _ = users
    project = create_project(client, owner)
    response = client.put(
        project_url(project["id"]), json={"name": " Renamed ", "description": "New"}, headers=owner.headers
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert (data["name"], data["description"]) == ("Renamed", "New")
    assert data["updated_at"] >= project["updated_at"]
    detail = client.get(project_url(project["id"]), headers=owner.headers).json()["data"]
    assert detail["name"] == "Renamed"


def test_update_without_description_clears_it(client, users):
    owner, _, _ = users
    project = create_project(client, owner)
    response = client.put(project_url(project["id"]), json={"name": "Alpha"}, headers=owner.headers)
    assert response.json()["data"]["description"] is None


@pytest.mark.parametrize("who", ["member", "stranger"])
def test_non_owner_cannot_update(client, users, who):
    owner, member, stranger = users
    project = create_project(client, owner)
    add_member(client, owner, project["id"], member)
    actor = {"member": member, "stranger": stranger}[who]
    response = client.put(project_url(project["id"]), json={"name": "Hijacked"}, headers=actor.headers)
    body = assert_envelope_error(response, 403)
    assert body["message"] == "Only the project owner can update this project"
    detail = client.get(project_url(project["id"]), headers=owner.headers).json()["data"]
    assert detail["name"] == "Alpha"


def test_update_missing_project_is_404(client, users):
    owner, _, _ = users
    assert_envelope_error(client.put(project_url(uuid.uuid4()), json={"name": "x"}, headers=owner.headers), 404)


def test_update_validation_error_is_422(client, users):
    owner, _, _ = users
    project = create_project(client, owner)
    assert_envelope_error(client.put(project_url(project["id"]), json={"name": ""}, headers=owner.headers), 422)


# --- delete ----------------------------------------------------------------------------------


def test_owner_deletes_project_with_members_and_tasks(client, db, users):
    owner, member, _ = users
    project = create_project(client, owner)
    keep = create_project(client, owner, name="Keep")
    add_member(client, owner, project["id"], member)
    add_task(db, project["id"], owner.id)
    add_task(db, project["id"], member.id, assignee_id=member.id, status=TaskStatus.COMPLETED)
    add_task(db, keep["id"], owner.id)
    project_id = uuid.UUID(project["id"])

    response = client.delete(project_url(project["id"]), headers=owner.headers)
    assert response.status_code == 200
    assert response.json() == {"success": True, "message": "Project deleted", "data": None}

    db.expire_all()
    assert count(db, Project, id=project_id) == 0
    assert count(db, ProjectMember, project_id=project_id) == 0
    assert count(db, Task, project_id=project_id) == 0
    # The other project and the users are untouched.
    assert count(db, Task, project_id=uuid.UUID(keep["id"])) == 1
    assert count(db, ProjectMember, project_id=uuid.UUID(keep["id"])) == 1
    assert client.get("/api/auth/me", headers=member.headers).status_code == 200
    assert_envelope_error(client.get(project_url(project["id"]), headers=owner.headers), 404)


@pytest.mark.parametrize("who", ["member", "stranger"])
def test_non_owner_cannot_delete(client, db, users, who):
    owner, member, stranger = users
    project = create_project(client, owner)
    add_member(client, owner, project["id"], member)
    actor = {"member": member, "stranger": stranger}[who]
    body = assert_envelope_error(client.delete(project_url(project["id"]), headers=actor.headers), 403)
    assert body["message"] == "Only the project owner can delete this project"
    assert count(db, Project, id=uuid.UUID(project["id"])) == 1


def test_delete_missing_project_is_404(client, users):
    owner, _, _ = users
    assert_envelope_error(client.delete(project_url(uuid.uuid4()), headers=owner.headers), 404)


# --- response hygiene ------------------------------------------------------------------------


def test_project_responses_never_expose_password_hashes(client, users):
    owner, member, _ = users
    project = create_project(client, owner)
    add_member(client, owner, project["id"], member)
    responses = [
        client.get(PROJECTS, headers=owner.headers),
        client.get(project_url(project["id"]), headers=owner.headers),
        client.get(f"{project_url(project['id'])}/members", headers=owner.headers),
        client.put(project_url(project["id"]), json={"name": "x"}, headers=owner.headers),
    ]
    for response in responses:
        assert response.status_code == 200
        assert response.json()["success"] is True
        assert "password" not in response.text
        assert "$2b$" not in response.text
