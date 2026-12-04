import uuid
from types import SimpleNamespace

import pytest

from app.tests.api_helpers import (
    TASKS,
    add_member,
    assert_error,
    create_project,
    create_task,
    list_tasks,
    patch_task,
    project_tasks_url,
    remove_member,
    titles,
)


@pytest.fixture()
def world(client, api_user):
    """`me` belongs to Alpha (owner) and Beta (member). `outsider` owns Secret, which `me`
    cannot see. Tasks are created in a known order."""
    me, teammate, outsider = api_user("Me"), api_user("Teammate"), api_user("Outsider")
    alpha = create_project(client, me, name="Alpha")
    beta = create_project(client, teammate, name="Beta")
    add_member(client, teammate, beta["id"], me)
    add_member(client, me, alpha["id"], teammate)
    secret = create_project(client, outsider, name="Secret")

    t = {}
    t["login"] = create_task(client, me, alpha["id"], "Fix login bug", description="Users cannot sign in", priority="High", assignee_id=me.id)
    t["docs"] = create_task(client, me, alpha["id"], "Write docs", description="Explain the LOGIN flow", priority="Low")
    t["deploy"] = create_task(client, teammate, alpha["id"], "Deploy", priority="Medium", assignee_id=teammate.id)
    t["review"] = create_task(client, teammate, beta["id"], "Review PR", description="Check login tests", priority="High", assignee_id=me.id)
    t["plan"] = create_task(client, teammate, beta["id"], "Plan sprint", priority="Medium")
    t["secret"] = create_task(client, outsider, secret["id"], "Secret login work", description="login login", priority="High", assignee_id=outsider.id)

    patch_task(client, me, t["login"]["id"], status="In Progress")
    patch_task(client, me, t["review"]["id"], status="In Progress")
    return SimpleNamespace(me=me, teammate=teammate, outsider=outsider, alpha=alpha, beta=beta, secret=secret, t=t)


VISIBLE_TO_ME = {"Fix login bug", "Write docs", "Deploy", "Review PR", "Plan sprint"}


# --- scoping / isolation ---------------------------------------------------------------------


def test_list_contains_only_tasks_of_my_projects(client, world):
    page = list_tasks(client, world.me, limit=100)
    assert set(titles(page)) == VISIBLE_TO_ME
    assert page["total"] == 5
    assert "Secret login work" not in titles(list_tasks(client, world.me, search="secret"))
    assert set(titles(list_tasks(client, world.outsider, limit=100))) == {"Secret login work"}


def test_search_never_leaks_other_projects(client, world):
    assert set(titles(list_tasks(client, world.me, search="login"))) == {"Fix login bug", "Write docs", "Review PR"}


def test_project_id_filter_for_non_member_is_403(client, world):
    response = client.get(TASKS, params={"project_id": world.secret["id"]}, headers=world.me.headers)
    assert assert_error(response, 403)["message"] == "You are not a member of this project"
    assert_error(client.get(project_tasks_url(world.secret["id"]), headers=world.me.headers), 403)


def test_project_id_filter_for_missing_project_is_404(client, world):
    response = client.get(TASKS, params={"project_id": str(uuid.uuid4())}, headers=world.me.headers)
    assert assert_error(response, 404)["message"] == "Project not found"
    assert_error(client.get(project_tasks_url(uuid.uuid4()), headers=world.me.headers), 404)


def test_removed_member_no_longer_sees_project_tasks(client, world):
    assert "Review PR" in titles(list_tasks(client, world.me, limit=100))
    remove_member(client, world.teammate, world.beta["id"], world.me)
    page = list_tasks(client, world.me, limit=100)
    assert set(titles(page)) == {"Fix login bug", "Write docs", "Deploy"}
    assert list_tasks(client, world.me, assigned_to_me=True)["total"] == 1


# --- filters ---------------------------------------------------------------------------------


def test_project_id_filter_and_project_endpoint_agree(client, world):
    via_filter = list_tasks(client, world.me, project_id=world.alpha["id"])
    via_endpoint = list_tasks(client, world.me, url=project_tasks_url(world.alpha["id"]))
    assert via_filter == via_endpoint
    assert set(titles(via_filter)) == {"Fix login bug", "Write docs", "Deploy"}


def test_status_filter(client, world):
    assert set(titles(list_tasks(client, world.me, status="In Progress"))) == {"Fix login bug", "Review PR"}
    assert set(titles(list_tasks(client, world.me, status="Todo"))) == {"Write docs", "Deploy", "Plan sprint"}
    assert list_tasks(client, world.me, status="Completed")["items"] == []


def test_priority_filter(client, world):
    assert set(titles(list_tasks(client, world.me, priority="High"))) == {"Fix login bug", "Review PR"}
    assert set(titles(list_tasks(client, world.me, priority="Low"))) == {"Write docs"}


def test_combined_filters_use_and(client, world):
    page = list_tasks(
        client, world.me, search="LOGIN", status="In Progress", priority="High", project_id=world.alpha["id"]
    )
    assert titles(page) == ["Fix login bug"]
    assert list_tasks(client, world.me, search="docs", priority="High")["total"] == 0


def test_assigned_to_me(client, world):
    assert set(titles(list_tasks(client, world.me, assigned_to_me=True))) == {"Fix login bug", "Review PR"}
    assert set(titles(list_tasks(client, world.teammate, assigned_to_me=True))) == {"Deploy"}


def test_assignee_id_filter(client, world):
    page = list_tasks(client, world.me, assignee_id=str(world.teammate.id))
    assert titles(page) == ["Deploy"]
    # Filtering by someone outside my projects still never reveals their tasks.
    assert list_tasks(client, world.me, assignee_id=str(world.outsider.id))["total"] == 0


def test_project_endpoint_supports_the_same_filters(client, world):
    page = list_tasks(client, world.me, url=project_tasks_url(world.beta["id"]), status="In Progress")
    assert titles(page) == ["Review PR"]


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"status": "Done"}, "status"),
        ({"status": "todo"}, "status"),
        ({"priority": "Urgent"}, "priority"),
        ({"sort_by": "title"}, "sort_by"),
        ({"order": "up"}, "order"),
        ({"project_id": "nope"}, "project_id"),
        ({"assigned_to_me": "maybe"}, "assigned_to_me"),
    ],
)
def test_invalid_filter_values_are_422(client, world, params, field):
    body = assert_error(client.get(TASKS, params=params, headers=world.me.headers), 422)
    assert [e["field"] for e in body["errors"]] == [field]


def test_invalid_status_lists_allowed_values(client, world):
    body = assert_error(client.get(TASKS, params={"status": "Done"}, headers=world.me.headers), 422)
    message = body["errors"][0]["message"]
    assert all(value in message for value in ("Todo", "In Progress", "Completed"))


# --- search ----------------------------------------------------------------------------------


def test_search_is_case_insensitive_on_title_and_description(client, world):
    # "login" is in a title, in an upper-case description and in a lower-case description.
    assert set(titles(list_tasks(client, world.me, search="LoGiN"))) == {"Fix login bug", "Write docs", "Review PR"}
    assert titles(list_tasks(client, world.me, search="SIGN IN")) == ["Fix login bug"]


def test_blank_search_is_ignored(client, world):
    assert list_tasks(client, world.me, search="   ")["total"] == 5


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("100%", {"100% done"}),
        ("%", {"100% done"}),
        ("snake_case", {"snake_case"}),
        ("_", {"snake_case"}),
        ("wow!", {"wow!"}),
        ("!", {"wow!"}),
        ("\\", {"back\\slash"}),
    ],
)
def test_search_treats_like_wildcards_literally(client, world, search, expected):
    for title in ("100% done", "100 done", "snake_case", "snakeXcase", "wow!", "wow", "back\\slash"):
        create_task(client, world.me, world.alpha["id"], title)
    page = list_tasks(client, world.me, search=search, limit=100)
    assert set(titles(page)) == expected


# --- sorting ---------------------------------------------------------------------------------


def test_default_sort_is_newest_first(client, world):
    assert titles(list_tasks(client, world.me)) == ["Plan sprint", "Review PR", "Deploy", "Write docs", "Fix login bug"]


def test_created_at_ascending(client, world):
    assert titles(list_tasks(client, world.me, order="asc")) == [
        "Fix login bug", "Write docs", "Deploy", "Review PR", "Plan sprint",
    ]


def test_sort_by_priority_both_directions(client, world):
    desc = list_tasks(client, world.me, sort_by="priority", order="desc")["items"]
    asc = list_tasks(client, world.me, sort_by="priority", order="asc")["items"]
    assert [i["priority"] for i in desc] == ["High", "High", "Medium", "Medium", "Low"]
    assert [i["priority"] for i in asc] == ["Low", "Medium", "Medium", "High", "High"]


def test_ties_are_broken_by_id_deterministically(client, world):
    first = list_tasks(client, world.me, sort_by="priority", order="desc")
    second = list_tasks(client, world.me, sort_by="priority", order="desc")
    assert first == second
    for priority in ("High", "Medium"):
        ids = [i["id"] for i in first["items"] if i["priority"] == priority]
        assert ids == sorted(ids, key=uuid.UUID)


def test_sort_by_due_date_puts_missing_dates_last_both_ways(client, world):
    patch_task(client, world.me, world.t["docs"]["id"], due_date="2030-01-01T00:00:00Z")
    patch_task(client, world.me, world.t["login"]["id"], due_date="2029-01-01T00:00:00Z")
    patch_task(client, world.teammate, world.t["deploy"]["id"], due_date="2031-01-01T00:00:00Z")
    asc = titles(list_tasks(client, world.me, sort_by="due_date", order="asc"))
    desc = titles(list_tasks(client, world.me, sort_by="due_date", order="desc"))
    assert asc[:3] == ["Fix login bug", "Write docs", "Deploy"]
    assert desc[:3] == ["Deploy", "Write docs", "Fix login bug"]
    assert set(asc[3:]) == set(desc[3:]) == {"Review PR", "Plan sprint"}


# --- pagination ------------------------------------------------------------------------------


@pytest.fixture()
def many(client, api_user):
    user = api_user("Pager")
    project = create_project(client, user, name="Big")
    for n in range(23):
        create_task(client, user, project["id"], f"Task {n:02d}")
    return user


def test_pagination_math(client, many):
    page1 = list_tasks(client, many, order="asc")
    assert (page1["page"], page1["limit"], page1["total"], page1["total_pages"]) == (1, 10, 23, 3)
    assert titles(page1) == [f"Task {n:02d}" for n in range(10)]

    page2 = list_tasks(client, many, order="asc", page=2)
    assert titles(page2) == [f"Task {n:02d}" for n in range(10, 20)]

    page3 = list_tasks(client, many, order="asc", page=3)
    assert titles(page3) == ["Task 20", "Task 21", "Task 22"]


def test_page_past_the_end_is_empty_with_correct_totals(client, many):
    page = list_tasks(client, many, page=9)
    assert page["items"] == []
    assert (page["page"], page["total"], page["total_pages"]) == (9, 23, 3)


@pytest.mark.parametrize(("limit", "pages"), [(1, 23), (23, 1), (100, 1), (5, 5)])
def test_limit_bounds(client, many, limit, pages):
    page = list_tasks(client, many, limit=limit)
    assert len(page["items"]) == min(limit, 23)
    assert page["total_pages"] == pages


def test_no_tasks_means_zero_pages(client, api_user):
    page = list_tasks(client, api_user("Empty"))
    assert page == {"items": [], "page": 1, "limit": 10, "total": 0, "total_pages": 0}


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"page": 0}, "page"),
        ({"page": -1}, "page"),
        ({"page": "abc"}, "page"),
        ({"limit": 0}, "limit"),
        ({"limit": 101}, "limit"),
        ({"limit": "ten"}, "limit"),
    ],
)
def test_invalid_page_or_limit_is_422(client, many, params, field):
    body = assert_error(client.get(TASKS, params=params, headers=many.headers), 422)
    assert [e["field"] for e in body["errors"]] == [field]


def test_list_items_have_the_full_shape(client, world):
    item = list_tasks(client, world.me, search="Fix login")["items"][0]
    assert set(item) == {
        "id", "title", "description", "status", "priority", "due_date",
        "created_at", "updated_at", "project", "creator", "assignee",
    }
    assert item["project"] == {"id": world.alpha["id"], "name": "Alpha"}
    assert item["creator"] == {"id": str(world.me.id), "name": "Me"}
    assert item["assignee"] == {"id": str(world.me.id), "name": "Me"}
