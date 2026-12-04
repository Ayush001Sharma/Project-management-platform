"""Cross-cutting checks: UTC datetime serialization everywhere, and no N+1 queries."""

import importlib
import pkgutil
import re
from datetime import datetime

import pytest
from pydantic import BaseModel
from sqlalchemy import event

import app.schemas
from app.schemas.base import APIModel
from app.tests.api_helpers import (
    DASHBOARD,
    PROJECTS,
    TASKS,
    add_member,
    create_project,
    create_task,
    task_url,
)

ISO_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")
UTC_SUFFIX = re.compile(r"(Z|\+00:00)$")


def datetime_strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from datetime_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from datetime_strings(item)
    elif isinstance(value, str) and ISO_DATETIME.match(value):
        yield value


@pytest.mark.parametrize(
    ("sent", "expected"),
    [
        ("2026-12-03T12:00:00+02:00", "2026-12-03T10:00:00Z"),
        ("2026-12-03T05:30:00-04:30", "2026-12-03T10:00:00Z"),
        ("2026-12-03T10:00:00Z", "2026-12-03T10:00:00Z"),
        ("2026-12-03T10:00:00", "2026-12-03T10:00:00Z"),  # naive -> treated as UTC
    ],
)
def test_due_date_is_converted_to_utc(client, api_user, sent, expected):
    user = api_user()
    project = create_project(client, user)
    task = create_task(client, user, project["id"], due_date=sent)
    assert task["due_date"] == expected
    # And it was stored as that instant, not just echoed back.
    stored = client.get(task_url(task["id"]), headers=user.headers).json()["data"]["due_date"]
    assert stored == expected


def test_every_datetime_in_every_response_has_a_utc_offset(client, api_user):
    owner, member = api_user("Owner"), api_user("Member")
    project = create_project(client, owner, description="d")
    add_member(client, owner, project["id"], member)
    task = create_task(client, owner, project["id"], due_date="2026-12-03T12:00:00+02:00", assignee_id=member.id)

    responses = [
        client.get("/api/auth/me", headers=owner.headers),
        client.get(PROJECTS, headers=owner.headers),
        client.get(f"{PROJECTS}/{project['id']}", headers=owner.headers),
        client.get(f"{PROJECTS}/{project['id']}/members", headers=owner.headers),
        client.put(f"{PROJECTS}/{project['id']}", json={"name": "Renamed"}, headers=owner.headers),
        client.get(TASKS, headers=owner.headers),
        client.get(task_url(task["id"]), headers=owner.headers),
        client.patch(task_url(task["id"]), json={"priority": "High"}, headers=member.headers),
        client.get(DASHBOARD, headers=owner.headers),
    ]
    seen = 0
    for response in responses:
        assert response.status_code == 200, response.text
        for value in datetime_strings(response.json()):
            seen += 1
            assert UTC_SUFFIX.search(value), f"{response.url}: {value!r} has no UTC offset"
    assert seen > 20


def _schema_models():
    for module_info in pkgutil.iter_modules(app.schemas.__path__):
        module = importlib.import_module(f"app.schemas.{module_info.name}")
        for obj in vars(module).values():
            if isinstance(obj, type) and issubclass(obj, BaseModel) and obj.__module__ == module.__name__:
                yield obj


def test_every_schema_with_a_datetime_field_uses_api_model():
    offenders = []
    for model in _schema_models():
        has_datetime = any(
            "datetime" in str(field.annotation) or field.annotation is datetime
            for field in model.model_fields.values()
        )
        if has_datetime and not issubclass(model, APIModel):
            offenders.append(model.__name__)
    assert offenders == []


# --- N+1 guard -------------------------------------------------------------------------------


@pytest.fixture()
def count_queries(engine):
    statements: list[str] = []

    def _record(conn, cursor, statement, *args):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", _record)
    yield statements
    event.remove(engine, "before_cursor_execute", _record)


def _queries_for(client, user, url, statements, **params) -> int:
    statements.clear()
    assert client.get(url, params=params, headers=user.headers).status_code == 200
    return len(statements)


def test_list_endpoints_use_a_constant_number_of_queries(client, api_user, count_queries):
    owner, member = api_user("Owner"), api_user("Member")
    projects = [create_project(client, owner, name=f"P{n}") for n in range(4)]
    for project in projects:
        add_member(client, owner, project["id"], member)
    for n in range(20):
        create_task(client, owner, projects[n % 4]["id"], f"T{n}", assignee_id=member.id)

    few = _queries_for(client, owner, TASKS, count_queries, limit=2)
    many = _queries_for(client, owner, TASKS, count_queries, limit=20)
    assert few == many

    assert _queries_for(client, owner, PROJECTS, count_queries) <= 3
    assert _queries_for(client, owner, DASHBOARD, count_queries) <= 7
