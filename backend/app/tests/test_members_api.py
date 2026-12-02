import uuid

import pytest
from sqlalchemy import func, select

from app.models import ProjectMember, Task
from app.tests.test_projects_api import add_task, assert_envelope_error, create_project, project_url


def members_url(project_id) -> str:
    return f"{project_url(project_id)}/members"


def member_url(project_id, user_id) -> str:
    return f"{members_url(project_id)}/{user_id}"


@pytest.fixture()
def setup(client, api_user):
    owner, member, other, stranger = api_user("Owner"), api_user("Member"), api_user("Other"), api_user("Stranger")
    project = create_project(client, owner)
    for user in (member, other):
        response = client.post(members_url(project["id"]), json={"user_id": str(user.id)}, headers=owner.headers)
        assert response.status_code == 201, response.text
    return owner, member, other, stranger, project


# --- add -------------------------------------------------------------------------------------


def test_owner_adds_member_by_email(client, api_user):
    owner, newbie = api_user("Owner"), api_user("Newbie")
    project = create_project(client, owner)

    response = client.post(members_url(project["id"]), json={"email": newbie.email.upper()}, headers=owner.headers)
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["id"] == str(newbie.id)
    assert (data["name"], data["email"], data["is_owner"]) == ("Newbie", newbie.email, False)
    assert "joined_at" in data
    assert "password" not in response.text


def test_owner_adds_member_by_user_id(client, db, api_user):
    owner, newbie = api_user("Owner"), api_user("Newbie")
    project = create_project(client, owner)
    response = client.post(members_url(project["id"]), json={"user_id": str(newbie.id)}, headers=owner.headers)
    assert response.status_code == 201
    assert response.json()["data"]["id"] == str(newbie.id)
    assert db.scalar(
        select(func.count()).select_from(ProjectMember).where(ProjectMember.user_id == newbie.id)
    ) == 1


def test_added_user_gains_access(client, api_user):
    owner, newbie = api_user("Owner"), api_user("Newbie")
    project = create_project(client, owner)
    assert client.get(project_url(project["id"]), headers=newbie.headers).status_code == 403
    client.post(members_url(project["id"]), json={"user_id": str(newbie.id)}, headers=owner.headers)
    assert client.get(project_url(project["id"]), headers=newbie.headers).status_code == 200


def test_adding_existing_member_is_409(client, setup):
    owner, member, _, _, project = setup
    response = client.post(members_url(project["id"]), json={"email": member.email}, headers=owner.headers)
    body = assert_envelope_error(response, 409)
    assert body["message"] == "User is already a member of this project"
    # The owner is a member too.
    owner_again = client.post(members_url(project["id"]), json={"user_id": str(owner.id)}, headers=owner.headers)
    assert_envelope_error(owner_again, 409)


@pytest.mark.parametrize(
    "payload",
    [{"email": "nobody@example.com"}, {"user_id": "00000000-0000-0000-0000-00000000dead"}],
)
def test_adding_unknown_user_is_404(client, setup, payload):
    owner, _, _, _, project = setup
    body = assert_envelope_error(client.post(members_url(project["id"]), json=payload, headers=owner.headers), 404)
    assert body["message"] == "User not found"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"email": None, "user_id": None},
        {"email": "a@example.com", "user_id": "00000000-0000-0000-0000-000000000001"},
        {"email": "not-an-email"},
        {"user_id": "not-a-uuid"},
    ],
)
def test_add_member_payload_validation_is_422(client, setup, payload):
    owner, _, _, _, project = setup
    assert_envelope_error(client.post(members_url(project["id"]), json=payload, headers=owner.headers), 422)


def test_exactly_one_identifier_message(client, setup):
    owner, _, _, _, project = setup
    body = assert_envelope_error(client.post(members_url(project["id"]), json={}, headers=owner.headers), 422)
    assert body["errors"] == [{"field": "body", "message": "Provide exactly one of email or user_id"}]


@pytest.mark.parametrize("who", ["member", "stranger"])
def test_non_owner_cannot_add_members(client, api_user, setup, who):
    owner, member, _, stranger, project = setup
    target = api_user("Target")
    actor = {"member": member, "stranger": stranger}[who]
    response = client.post(members_url(project["id"]), json={"user_id": str(target.id)}, headers=actor.headers)
    body = assert_envelope_error(response, 403)
    assert body["message"] == "Only the project owner can manage project members"
    assert client.get(project_url(project["id"]), headers=target.headers).status_code == 403


def test_add_member_to_missing_project_is_404(client, setup):
    owner, member, _, _, _ = setup
    response = client.post(members_url(uuid.uuid4()), json={"user_id": str(member.id)}, headers=owner.headers)
    assert assert_envelope_error(response, 404)["message"] == "Project not found"


# --- list ------------------------------------------------------------------------------------


def test_members_list_flags_owner_first(client, setup):
    owner, member, other, _, project = setup
    response = client.get(members_url(project["id"]), headers=member.headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert [(m["id"], m["is_owner"]) for m in data] == [
        (str(owner.id), True),
        (str(member.id), False),
        (str(other.id), False),
    ]
    assert "password" not in response.text


def test_non_member_cannot_list_members(client, setup):
    _, _, _, stranger, project = setup
    assert_envelope_error(client.get(members_url(project["id"]), headers=stranger.headers), 403)


def test_list_members_of_missing_project_is_404(client, setup):
    owner, *_ = setup
    assert_envelope_error(client.get(members_url(uuid.uuid4()), headers=owner.headers), 404)


# --- remove ----------------------------------------------------------------------------------


def assignee_of(db, task_id):
    db.expire_all()
    return db.scalar(select(Task.assignee_id).where(Task.id == task_id))


def test_owner_removes_member_who_loses_access(client, setup):
    owner, member, other, _, project = setup
    assert client.get(project_url(project["id"]), headers=member.headers).status_code == 200

    response = client.delete(member_url(project["id"], member.id), headers=owner.headers)
    assert response.status_code == 200
    assert response.json() == {"success": True, "message": "Member removed", "data": None}

    assert_envelope_error(client.get(project_url(project["id"]), headers=member.headers), 403)
    assert project["id"] not in {p["id"] for p in client.get("/api/projects", headers=member.headers).json()["data"]}
    remaining = [m["id"] for m in client.get(members_url(project["id"]), headers=owner.headers).json()["data"]]
    assert remaining == [str(owner.id), str(other.id)]


def test_removing_member_unassigns_only_their_tasks_in_that_project(client, db, setup):
    owner, member, other, _, project = setup
    elsewhere = create_project(client, owner, name="Elsewhere")
    client.post(members_url(elsewhere["id"]), json={"user_id": str(member.id)}, headers=owner.headers)

    theirs_1 = add_task(db, project["id"], owner.id, assignee_id=member.id)
    theirs_2 = add_task(db, project["id"], member.id, assignee_id=member.id)
    others = add_task(db, project["id"], owner.id, assignee_id=other.id)
    unassigned = add_task(db, project["id"], owner.id)
    other_project = add_task(db, elsewhere["id"], owner.id, assignee_id=member.id)

    response = client.delete(member_url(project["id"], member.id), headers=owner.headers)
    assert response.status_code == 200

    assert assignee_of(db, theirs_1.id) is None
    assert assignee_of(db, theirs_2.id) is None
    assert assignee_of(db, others.id) == other.id
    assert assignee_of(db, unassigned.id) is None
    assert assignee_of(db, other_project.id) == member.id
    # Tasks themselves (including ones the removed member created) are kept.
    assert db.scalar(select(func.count()).select_from(Task)) == 5


def test_removing_non_member_is_404(client, setup):
    owner, _, _, stranger, project = setup
    response = client.delete(member_url(project["id"], stranger.id), headers=owner.headers)
    assert assert_envelope_error(response, 404)["message"] == "User is not a member of this project"
    unknown = client.delete(member_url(project["id"], uuid.uuid4()), headers=owner.headers)
    assert_envelope_error(unknown, 404)


def test_owner_cannot_be_removed(client, setup):
    owner, _, _, _, project = setup
    response = client.delete(member_url(project["id"], owner.id), headers=owner.headers)
    body = assert_envelope_error(response, 400)
    assert body["message"] == "The project owner cannot be removed from the project"
    assert client.get(project_url(project["id"]), headers=owner.headers).status_code == 200


@pytest.mark.parametrize("who", ["member", "stranger"])
def test_non_owner_cannot_remove_members(client, setup, who):
    owner, member, other, stranger, project = setup
    actor = {"member": member, "stranger": stranger}[who]
    response = client.delete(member_url(project["id"], other.id), headers=actor.headers)
    assert_envelope_error(response, 403)
    assert client.get(project_url(project["id"]), headers=other.headers).status_code == 200


def test_member_cannot_remove_the_owner_either(client, setup):
    owner, member, _, _, project = setup
    # Authorization runs before the owner rule, so a non-owner gets 403, not 400.
    assert_envelope_error(client.delete(member_url(project["id"], owner.id), headers=member.headers), 403)


def test_remove_member_from_missing_project_is_404(client, setup):
    owner, member, *_ = setup
    assert_envelope_error(client.delete(member_url(uuid.uuid4(), member.id), headers=owner.headers), 404)


def test_remove_member_with_invalid_user_id_is_422(client, setup):
    owner, _, _, _, project = setup
    assert_envelope_error(client.delete(member_url(project["id"], "nope"), headers=owner.headers), 422)


def test_removed_member_can_be_added_again(client, setup):
    owner, member, _, _, project = setup
    client.delete(member_url(project["id"], member.id), headers=owner.headers)
    response = client.post(members_url(project["id"]), json={"user_id": str(member.id)}, headers=owner.headers)
    assert response.status_code == 201
