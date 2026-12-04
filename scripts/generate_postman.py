#!/usr/bin/env python3
"""Generate a Postman collection (v2.1) and environment from docs/openapi.json.

    python scripts/generate_postman.py

Writes docs/postman/project-management-platform.postman_collection.json and
docs/postman/project-management-platform.postman_environment.json.

The collection runs top to bottom with no manual steps (Postman Collection Runner or
`npx newman run ... -e ...`): Register creates a unique demo user, Login stores
{{token}} (Bearer auth is set once at the collection level), Create requests store
{{projectId}} / {{taskId}}, Add member registers a throwaway member first, and Delete
project removes a disposable project so the main one stays usable. Standard library only.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPENAPI = ROOT / "docs" / "openapi.json"
OUT_DIR = ROOT / "docs" / "postman"
COLLECTION = OUT_DIR / "project-management-platform.postman_collection.json"
ENVIRONMENT = OUT_DIR / "project-management-platform.postman_environment.json"

SCHEMA = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
DEFAULT_PASSWORD = "Postman-pass-123"

# OpenAPI tag -> Postman folder, in run order.
FOLDERS = [("Health", "Health"), ("Auth", "Auth"), ("Projects", "Projects"), ("Project members", "Members"), ("Tasks", "Tasks"), ("Dashboard", "Dashboard")]

# Run order inside each folder (method, path). Anything not listed is appended after.
ORDER = [
    ("GET", "/health"),
    ("POST", "/api/auth/register"),
    ("POST", "/api/auth/login"),
    ("GET", "/api/auth/me"),
    ("POST", "/api/projects"),
    ("GET", "/api/projects"),
    ("GET", "/api/projects/{project_id}"),
    ("PUT", "/api/projects/{project_id}"),
    ("DELETE", "/api/projects/{project_id}"),
    ("POST", "/api/projects/{project_id}/members"),
    ("GET", "/api/projects/{project_id}/members"),
    ("DELETE", "/api/projects/{project_id}/members/{user_id}"),
    ("POST", "/api/projects/{project_id}/tasks"),
    ("GET", "/api/projects/{project_id}/tasks"),
    ("GET", "/api/tasks"),
    ("GET", "/api/tasks/{task_id}"),
    ("PATCH", "/api/tasks/{task_id}"),
    ("PUT", "/api/tasks/{task_id}"),
    ("DELETE", "/api/tasks/{task_id}"),
    ("GET", "/api/dashboard/stats"),
    # Logout last: it is stateless, but it reads best at the end of a session.
    ("POST", "/api/auth/logout"),
]

# Path parameter -> Postman variable (per-request overrides below).
PATH_VARS = {"project_id": "projectId", "task_id": "taskId", "user_id": "memberUserId"}
PATH_VAR_OVERRIDES = {("DELETE", "/api/projects/{project_id}"): {"project_id": "disposableProjectId"}}

EXAMPLE_BODIES = {
    ("POST", "/api/auth/register"): {"name": "Demo Owner", "email": "{{userEmail}}", "password": "{{userPassword}}"},
    ("POST", "/api/auth/login"): {"email": "{{userEmail}}", "password": "{{userPassword}}"},
    ("POST", "/api/projects"): {"name": "Website Redesign", "description": "Refresh the marketing site before the spring launch."},
    ("PUT", "/api/projects/{project_id}"): {"name": "Website Redesign (phase 2)", "description": "Second phase: blog and documentation pages."},
    ("POST", "/api/projects/{project_id}/members"): {"email": "{{memberEmail}}"},
    ("POST", "/api/projects/{project_id}/tasks"): {
        "title": "Write landing page copy",
        "description": "Headline, three feature blurbs and a call to action.",
        "assignee_id": "{{userId}}",
        "priority": "High",
        "due_date": "2027-03-15T17:00:00Z",
    },
    ("PATCH", "/api/tasks/{task_id}"): {"status": "Completed"},
    ("PUT", "/api/tasks/{task_id}"): {
        "title": "Write landing page copy",
        "description": "Headline, three feature blurbs and a call to action.",
        "assignee_id": "{{userId}}",
        "priority": "Medium",
        "status": "Todo",
        "due_date": None,
    },
}

# Example values for query parameters; only these are enabled by default.
QUERY_EXAMPLES = {"page": "1", "limit": "10", "search": "copy", "status": "Todo", "priority": "High", "sort_by": "due_date", "order": "asc", "assigned_to_me": "true"}
ENABLED_QUERY = {"page", "limit"}

NO_AUTH = {("GET", "/health"), ("POST", "/api/auth/register"), ("POST", "/api/auth/login")}

# Helper available in every script: set a variable on the collection AND on the active
# environment when it defines it (an environment value would otherwise shadow it).
SET_VAR = (
    "function setVar(key, value) {\n"
    "  pm.collectionVariables.set(key, value);\n"
    "  if (pm.environment && pm.environment.has(key)) { pm.environment.set(key, value); }\n"
    "}\n"
)

PRE_REQUEST = {
    ("POST", "/api/auth/register"): SET_VAR
    + "// A unique demo account for every run, so the collection can be re-run safely.\n"
    "setVar('userEmail', 'demo.owner.' + Date.now() + '@example.com');\n",
    ("POST", "/api/projects/{project_id}/members"): SET_VAR
    + "// Register a throwaway user to add as a member.\n"
    "const email = 'demo.member.' + Date.now() + '@example.com';\n"
    "setVar('memberEmail', email);\n"
    "pm.sendRequest({\n"
    "  url: pm.variables.get('baseUrl') + '/api/auth/register',\n"
    "  method: 'POST',\n"
    "  header: { 'Content-Type': 'application/json' },\n"
    "  body: { mode: 'raw', raw: JSON.stringify({ name: 'Demo Member', email: email, password: pm.variables.get('userPassword') }) }\n"
    "}, function (err, res) { if (err || res.code !== 201) { console.log('member registration failed', err || res.code); } });\n",
    ("DELETE", "/api/projects/{project_id}"): SET_VAR
    + "// Delete a disposable project so the main {{projectId}} stays usable for the next folders.\n"
    "pm.sendRequest({\n"
    "  url: pm.variables.get('baseUrl') + '/api/projects',\n"
    "  method: 'POST',\n"
    "  header: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + pm.variables.get('token') },\n"
    "  body: { mode: 'raw', raw: JSON.stringify({ name: 'Disposable project' }) }\n"
    "}, function (err, res) { if (!err && res.code === 201) { setVar('disposableProjectId', res.json().data.id); } });\n",
}

# Variables stored from successful responses: (method, path) -> {variable: js expression}.
STORE = {
    ("POST", "/api/auth/login"): {"token": "body.data.access_token", "userId": "body.data.user.id"},
    ("POST", "/api/projects"): {"projectId": "body.data.id"},
    ("POST", "/api/projects/{project_id}/members"): {"memberUserId": "body.data.id"},
    ("POST", "/api/projects/{project_id}/tasks"): {"taskId": "body.data.id"},
}


def expected_status(method: str, operation: dict) -> int:
    codes = sorted(int(c) for c in operation["responses"] if c.startswith("2"))
    return codes[0] if codes else 200


def test_script(method: str, path: str, status: int) -> list[str]:
    lines = [SET_VAR.rstrip("\n")] if (method, path) in STORE else []
    lines += [
        f"pm.test('status is {status}', function () {{ pm.response.to.have.status({status}); }});",
        "const body = pm.response.json();",
        "pm.test('success envelope', function () {",
        "  pm.expect(body.success).to.eql(true);",
        "  pm.expect(body).to.have.property('message');",
        "  pm.expect(body).to.have.property('data');",
        "});",
    ]
    for variable, expression in STORE.get((method, path), {}).items():
        lines.append(f"if (body.success) {{ setVar('{variable}', {expression}); }}")
    return lines


def build_url(method: str, path: str, operation: dict) -> dict:
    overrides = PATH_VAR_OVERRIDES.get((method, path), {})
    segments, raw_path = [], path
    for segment in path.strip("/").split("/"):
        if segment.startswith("{"):
            name = segment.strip("{}")
            variable = overrides.get(name, PATH_VARS.get(name, name))
            segments.append(f"{{{{{variable}}}}}")
            raw_path = raw_path.replace(segment, f"{{{{{variable}}}}}")
        else:
            segments.append(segment)
    query = [
        {
            "key": p["name"],
            "value": QUERY_EXAMPLES.get(p["name"], ""),
            "description": (p.get("description") or p.get("schema", {}).get("description") or "").strip() or None,
            "disabled": p["name"] not in ENABLED_QUERY,
        }
        for p in operation.get("parameters", [])
        if p["in"] == "query"
    ]
    for q in query:
        if q["description"] is None:
            del q["description"]
    raw = "{{baseUrl}}" + raw_path
    enabled = [q for q in query if not q["disabled"]]
    if enabled:
        raw += "?" + "&".join(f"{q['key']}={q['value']}" for q in enabled)
    url = {"raw": raw, "host": ["{{baseUrl}}"], "path": segments}
    if query:
        url["query"] = query
    return url


def build_item(method: str, path: str, operation: dict) -> dict:
    status = expected_status(method, operation)
    request = {
        "method": method,
        "header": [],
        "url": build_url(method, path, operation),
        "description": (operation.get("description") or operation.get("summary") or "").strip(),
    }
    if (method, path) in NO_AUTH:
        request["auth"] = {"type": "noauth"}
    body = EXAMPLE_BODIES.get((method, path))
    if body is not None:
        request["header"].append({"key": "Content-Type", "value": "application/json"})
        request["body"] = {"mode": "raw", "raw": json.dumps(body, indent=2), "options": {"raw": {"language": "json"}}}
    events = [{"listen": "test", "script": {"type": "text/javascript", "exec": test_script(method, path, status)}}]
    if (method, path) in PRE_REQUEST:
        events.insert(0, {"listen": "prerequest", "script": {"type": "text/javascript", "exec": PRE_REQUEST[(method, path)].rstrip("\n").split("\n")}})
    return {"name": operation.get("summary") or f"{method} {path}", "event": events, "request": request}


def build_collection(spec: dict) -> dict:
    operations = {(m.upper(), p): op for p, methods in spec["paths"].items() for m, op in methods.items()}
    rank = {key: index for index, key in enumerate(ORDER)}
    folders = []
    for tag, folder_name in FOLDERS:
        keys = [k for k, op in operations.items() if tag in op.get("tags", [])]
        keys.sort(key=lambda k: rank.get(k, len(ORDER)))
        folders.append({"name": folder_name, "item": [build_item(m, p, operations[(m, p)]) for m, p in keys]})
    covered = sum(len(f["item"]) for f in folders)
    if covered != len(operations):
        missing = [k for k, op in operations.items() if not any(t in dict(FOLDERS) for t in op.get("tags", []))]
        raise SystemExit(f"Operations without a folder: {missing}")

    variables = ["baseUrl", "token", "userId", "userEmail", "userPassword", "projectId", "taskId", "memberEmail", "memberUserId", "disposableProjectId"]
    defaults = {"baseUrl": "http://localhost:8000", "userPassword": DEFAULT_PASSWORD}
    return {
        "info": {
            "name": "Project Management Platform API",
            "description": (
                "Generated from docs/openapi.json by scripts/generate_postman.py.\n\n"
                "Run the folders in order (Collection Runner or newman). Register creates a unique demo "
                "user, Login stores {{token}}; every other request uses Bearer auth from the collection. "
                "Create requests store {{projectId}} and {{taskId}}. Set {{baseUrl}} to "
                "http://localhost:8000 (API directly) or http://localhost:3000 (through the frontend's nginx)."
            ),
            "schema": SCHEMA,
        },
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}", "type": "string"}]},
        "variable": [{"key": key, "value": defaults.get(key, ""), "type": "string"} for key in variables],
        "item": folders,
    }


def build_environment() -> dict:
    values = [
        ("baseUrl", "http://localhost:8000", "default"),
        ("token", "", "secret"),
        ("userId", "", "default"),
        ("userEmail", "", "default"),
        ("userPassword", DEFAULT_PASSWORD, "secret"),
        ("projectId", "", "default"),
        ("taskId", "", "default"),
        ("memberEmail", "", "default"),
        ("memberUserId", "", "default"),
        ("disposableProjectId", "", "default"),
    ]
    return {
        "name": "Project Management Platform (local Docker)",
        "values": [{"key": k, "value": v, "type": t, "enabled": True} for k, v, t in values],
        "_postman_variable_scope": "environment",
    }


def validate(collection: dict) -> None:
    """Structural checks so a broken collection is never written."""
    assert collection["info"]["schema"] == SCHEMA
    assert collection["auth"]["type"] == "bearer"
    names = [f["name"] for f in collection["item"]]
    assert names == [name for _, name in FOLDERS], names
    variables = {v["key"] for v in collection["variable"]}
    for folder in collection["item"]:
        for item in folder["item"]:
            request = item["request"]
            assert request["method"] in {"GET", "POST", "PUT", "PATCH", "DELETE"}
            assert request["url"]["raw"].startswith("{{baseUrl}}/")
            for segment in request["url"]["path"]:
                if segment.startswith("{{"):
                    assert segment.strip("{}") in variables, f"undefined variable {segment} in {item['name']}"
            if "body" in request:
                json.loads(request["body"]["raw"])  # valid JSON
            assert any(e["listen"] == "test" for e in item["event"])


def main() -> int:
    spec = json.loads(OPENAPI.read_text(encoding="utf-8"))
    collection = build_collection(spec)
    validate(collection)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    COLLECTION.write_text(json.dumps(collection, indent=2) + "\n", encoding="utf-8", newline="\n")
    ENVIRONMENT.write_text(json.dumps(build_environment(), indent=2) + "\n", encoding="utf-8", newline="\n")
    count = sum(len(f["item"]) for f in collection["item"])
    print(f"Wrote {COLLECTION.relative_to(ROOT)} ({count} requests in {len(collection['item'])} folders)")
    print(f"Wrote {ENVIRONMENT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
