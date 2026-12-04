from types import SimpleNamespace

import pytest

from app.tests.api_helpers import (
    DASHBOARD,
    add_member,
    create_project,
    create_task,
    patch_task,
    remove_member,
)


def stats(client, user) -> dict:
    response = client.get(DASHBOARD, headers=user.headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True
    return body["data"]


def counts(data: dict) -> tuple:
    return (
        data["total_projects"],
        data["active_projects"],
        data["total_tasks"],
        data["completed_tasks"],
        data["pending_tasks"],
    )


def completed_task(client, user, project_id, title, assignee):
    task = create_task(client, user, project_id, title, description="done", assignee_id=assignee.id)
    assert patch_task(client, user, task["id"], status="Completed").status_code == 200
    return task


@pytest.fixture()
def scenario(client, api_user):
    """`me` sees four projects:
    - Mixed (mine):   Todo, In Progress, Completed  -> active
    - Finished (mine): two Completed                -> NOT active
    - Empty (mine):    no tasks                     -> NOT active
    - Shared (theirs, I'm a member): one Todo       -> active
    `them` also owns Private, which I cannot see (3 tasks, active).
    """
    me, them = api_user("Me"), api_user("Them")
    mixed = create_project(client, me, name="Mixed")
    finished = create_project(client, me, name="Finished")
    empty = create_project(client, me, name="Empty")
    shared = create_project(client, them, name="Shared")
    add_member(client, them, shared["id"], me)
    private = create_project(client, them, name="Private")

    create_task(client, me, mixed["id"], "Mixed todo")
    in_progress = create_task(client, me, mixed["id"], "Mixed in progress")
    patch_task(client, me, in_progress["id"], status="In Progress")
    completed_task(client, me, mixed["id"], "Mixed done", me)
    completed_task(client, me, finished["id"], "Finished 1", me)
    completed_task(client, me, finished["id"], "Finished 2", me)
    create_task(client, them, shared["id"], "Shared todo")
    for n in range(3):
        create_task(client, them, private["id"], f"Private {n}")

    return SimpleNamespace(me=me, them=them, mixed=mixed, finished=finished, empty=empty, shared=shared, private=private)


def test_dashboard_counts(client, scenario):
    data = stats(client, scenario.me)
    # projects: 4 total, active = Mixed + Shared; tasks: 6 total, 3 completed, 3 pending
    assert counts(data) == (4, 2, 6, 3, 3)


def test_dashboard_never_counts_projects_i_am_not_in(client, scenario):
    # `them`: Shared (1 Todo) and Private (3 Todo) -> both active; 4 tasks, none completed.
    assert counts(stats(client, scenario.them)) == (2, 2, 4, 0, 4)


def test_dashboard_for_user_with_nothing(client, api_user):
    data = stats(client, api_user("Nobody"))
    assert data == {
        "total_projects": 0,
        "active_projects": 0,
        "total_tasks": 0,
        "completed_tasks": 0,
        "pending_tasks": 0,
        "recent_projects": [],
        "recent_tasks": [],
    }


def test_project_with_only_completed_tasks_becomes_active_when_reopened(client, scenario):
    finished_task = client.get(
        "/api/tasks", params={"project_id": scenario.finished["id"]}, headers=scenario.me.headers
    ).json()["data"]["items"][0]
    patch_task(client, scenario.me, finished_task["id"], status="Todo")
    assert counts(stats(client, scenario.me)) == (4, 3, 6, 2, 4)


def test_losing_membership_updates_dashboard(client, scenario):
    remove_member(client, scenario.them, scenario.shared["id"], scenario.me)
    assert counts(stats(client, scenario.me)) == (3, 1, 5, 3, 2)


def test_recent_projects_are_the_five_newest_with_counts(client, scenario):
    for n in range(3):
        create_project(client, scenario.me, name=f"Later {n}")
    recent = stats(client, scenario.me)["recent_projects"]
    assert [p["name"] for p in recent] == ["Later 2", "Later 1", "Later 0", "Shared", "Empty"]
    by_name = {p["name"]: p for p in recent}
    assert (by_name["Shared"]["member_count"], by_name["Shared"]["task_count"]) == (2, 1)
    assert (by_name["Empty"]["member_count"], by_name["Empty"]["task_count"]) == (1, 0)
    assert "Private" not in by_name


def test_recent_tasks_are_the_five_most_recently_updated(client, scenario):
    data = stats(client, scenario.me)
    recent = data["recent_tasks"]
    assert [t["title"] for t in recent] == ["Shared todo", "Finished 2", "Finished 1", "Mixed done", "Mixed in progress"]
    assert set(recent[0]) == {
        "id", "title", "description", "status", "priority", "due_date",
        "created_at", "updated_at", "project", "creator", "assignee",
    }

    # Touching an old task moves it to the top.
    oldest = client.get(
        "/api/tasks", params={"search": "Mixed todo"}, headers=scenario.me.headers
    ).json()["data"]["items"][0]
    patch_task(client, scenario.me, oldest["id"], priority="High")
    assert stats(client, scenario.me)["recent_tasks"][0]["title"] == "Mixed todo"
    assert all(not t["title"].startswith("Private") for t in stats(client, scenario.me)["recent_tasks"])
