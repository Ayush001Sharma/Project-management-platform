"""Small helpers for API tests: build state through the real endpoints."""

PROJECTS = "/api/projects"
TASKS = "/api/tasks"
DASHBOARD = "/api/dashboard/stats"


def project_tasks_url(project_id) -> str:
    return f"{PROJECTS}/{project_id}/tasks"


def task_url(task_id) -> str:
    return f"{TASKS}/{task_id}"


def create_project(client, user, name="Project", description=None) -> dict:
    response = client.post(PROJECTS, json={"name": name, "description": description}, headers=user.headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def add_member(client, owner, project_id, user) -> None:
    response = client.post(
        f"{PROJECTS}/{project_id}/members", json={"user_id": str(user.id)}, headers=owner.headers
    )
    assert response.status_code == 201, response.text


def remove_member(client, owner, project_id, user) -> None:
    response = client.delete(f"{PROJECTS}/{project_id}/members/{user.id}", headers=owner.headers)
    assert response.status_code == 200, response.text


def create_task(client, user, project_id, title="Task", **fields) -> dict:
    body = {"title": title, **fields}
    for key in ("assignee_id",):
        if key in body and body[key] is not None:
            body[key] = str(body[key])
    response = client.post(project_tasks_url(project_id), json=body, headers=user.headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def patch_task(client, user, task_id, **fields):
    body = {k: (str(v) if k == "assignee_id" and v is not None else v) for k, v in fields.items()}
    return client.patch(task_url(task_id), json=body, headers=user.headers)


def list_tasks(client, user, url=TASKS, **params) -> dict:
    response = client.get(url, params=params, headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def titles(page: dict) -> list[str]:
    return [item["title"] for item in page["items"]]


def assert_error(response, status_code: int) -> dict:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["success"] is False
    assert set(body) == {"success", "message", "errors"}
    return body
