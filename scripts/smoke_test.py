#!/usr/bin/env python3
"""End-to-end smoke test for a running stack (standard library only).

    python scripts/smoke_test.py
    python scripts/smoke_test.py --frontend-url http://localhost:3000 --backend-url http://localhost:8000
    python scripts/smoke_test.py --skip-frontend          # API only

URLs can also come from FRONTEND_URL / BACKEND_URL, and the readiness timeout from
SMOKE_TIMEOUT (seconds). Prints PASS/FAIL per step and exits non-zero on the first
failure. It creates its own uniquely named users and data, so it can run repeatedly
against the same database.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

PASSWORD = "Smoke-test-123"


class SmokeFailure(Exception):
    pass


class Client:
    def __init__(self, backend_url: str):
        self.api = backend_url.rstrip("/") + "/api"

    def request(self, method, url, *, token=None, body=None, timeout=15):
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, dict(resp.headers), resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            return err.code, dict(err.headers), err.read().decode("utf-8", "replace")

    def call(self, method, path, *, token=None, body=None, params=None):
        url = self.api + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        status, _, text = self.request(method, url, token=token, body=body)
        try:
            payload = json.loads(text) if text else None
        except json.JSONDecodeError:
            payload = None
        return status, payload


class Smoke:
    def __init__(self):
        self.passed = 0

    def check(self, name, condition, detail=""):
        if condition:
            self.passed += 1
            print(f"PASS  {name}", flush=True)
            return
        print(f"FAIL  {name}" + (f": {detail}" if detail else ""), flush=True)
        raise SmokeFailure(name)

    def expect(self, name, result, status, *, data_check=None):
        got_status, payload = result
        envelope_ok = isinstance(payload, dict) and "success" in payload and "message" in payload
        ok = got_status == status and envelope_ok
        if ok and data_check is not None:
            ok = bool(data_check(payload))
        detail = f"expected {status}, got {got_status}: {json.dumps(payload)[:300]}"
        self.check(name, ok, detail)
        return payload.get("data") if isinstance(payload, dict) else None


def wait_until_ready(client, frontend_url, timeout):
    deadline = time.monotonic() + timeout
    targets = [("backend /health", client.api.removesuffix("/api") + "/health")]
    if frontend_url:
        targets.append(("frontend /", frontend_url.rstrip("/") + "/"))
    for name, url in targets:
        while True:
            try:
                status, _, _ = client.request("GET", url, timeout=5)
                if status == 200:
                    print(f"ready {name}", flush=True)
                    break
            except (urllib.error.URLError, OSError):
                pass
            if time.monotonic() > deadline:
                print(f"FAIL  {name} not ready within {timeout:g}s", flush=True)
                raise SmokeFailure("readiness")
            time.sleep(2)


def run(client: Client, smoke: Smoke, frontend_url: str | None):
    s = smoke
    backend_root = client.api.removesuffix("/api")

    # --- infrastructure ---------------------------------------------------------------
    status, _, text = client.request("GET", backend_root + "/health")
    s.check("GET /health is healthy", status == 200 and '"healthy"' in text, f"{status} {text[:200]}")

    if frontend_url:
        status, headers, text = client.request("GET", frontend_url.rstrip("/") + "/")
        content_type = {k.lower(): v for k, v in headers.items()}.get("content-type", "")
        s.check("frontend root serves the app HTML", status == 200 and "text/html" in content_type and 'id="root"' in text, f"{status} {content_type}")
        status, _, text = client.request("GET", frontend_url.rstrip("/") + "/projects/some-deep-link")
        s.check("frontend falls back to index.html for client routes", status == 200 and 'id="root"' in text, str(status))
        status, _, text = client.request("GET", frontend_url.rstrip("/") + "/api/auth/me")
        s.check(
            "frontend /api proxy reaches the backend (401 envelope)",
            status == 401 and '"success":false' in text.replace(" ", ""),
            f"{status} {text[:200]}",
        )

    # --- users ------------------------------------------------------------------------
    run_id = uuid.uuid4().hex[:8]
    users = {}
    for role in ("owner", "member", "outsider"):
        email = f"smoke-{role}-{run_id}@example.com"
        data = s.expect(
            f"register {role}",
            client.call("POST", "/auth/register", body={"name": f"Smoke {role.title()}", "email": email, "password": PASSWORD}),
            201,
        )
        login = s.expect(
            f"login {role}",
            client.call("POST", "/auth/login", body={"email": email, "password": PASSWORD}),
            200,
            data_check=lambda p: p["data"]["access_token"],
        )
        users[role] = {"id": data["id"], "email": email, "token": login["access_token"]}
    owner, member, outsider = users["owner"]["token"], users["member"]["token"], users["outsider"]["token"]
    member_id = users["member"]["id"]
    s.expect("GET /auth/me with the token", client.call("GET", "/auth/me", token=owner), 200, data_check=lambda p: p["data"]["id"] == users["owner"]["id"])

    # --- project and membership -------------------------------------------------------
    project = s.expect("owner creates a project", client.call("POST", "/projects", token=owner, body={"name": f"Smoke {run_id}", "description": "smoke test"}), 201)
    pid = project["id"]
    s.expect("owner adds member by email", client.call("POST", f"/projects/{pid}/members", token=owner, body={"email": users["member"]["email"]}), 201)

    # --- task lifecycle -----------------------------------------------------------------
    task = s.expect("member creates a task", client.call("POST", f"/projects/{pid}/tasks", token=member, body={"title": "Smoke task"}), 201, data_check=lambda p: p["data"]["status"] == "Todo")
    tid = task["id"]
    status, payload = client.call("PATCH", f"/tasks/{tid}", token=member, body={"status": "Completed"})
    conditions = [e.get("message") for e in (payload or {}).get("errors") or []]
    s.check(
        "completion without assignee/description -> 422 listing every condition",
        status == 422 and "Task must have an assignee" in conditions and "Task must have a description" in conditions,
        f"{status} {conditions}",
    )
    s.expect(
        "add description + assign + complete in one PATCH -> 200",
        client.call("PATCH", f"/tasks/{tid}", token=member, body={"description": "Done properly", "assignee_id": member_id, "status": "Completed"}),
        200,
        data_check=lambda p: p["data"]["status"] == "Completed",
    )
    s.expect("owner cannot update someone else's task (403)", client.call("PATCH", f"/tasks/{tid}", token=owner, body={"title": "hijack"}), 403)
    s.expect("owner cannot delete a Completed task (403)", client.call("DELETE", f"/tasks/{tid}", token=owner), 403)
    s.expect("non-member gets 403 on the project", client.call("GET", f"/projects/{pid}", token=outsider), 403)
    s.expect("non-member gets 403 on the task", client.call("GET", f"/tasks/{tid}", token=outsider), 403)
    s.expect("non-member listing never shows the task", client.call("GET", "/tasks", token=outsider), 200, data_check=lambda p: p["data"]["total"] == 0)

    # --- search, filters, pagination --------------------------------------------------
    # 12 tasks: priority cycles Low/Medium/High; every 4th In Progress; every 5th assigned to the member.
    for n in range(1, 13):
        body = {"title": f"Smoke filter {n:02d}", "description": "alpha" if n % 2 == 0 else None, "priority": ["Low", "Medium", "High"][n % 3]}
        if n % 5 == 0:
            body["assignee_id"] = member_id
        created = s.expect(f"owner creates task {n:02d}", client.call("POST", f"/projects/{pid}/tasks", token=owner, body=body), 201)
        if n % 4 == 0:
            s.expect(f"owner moves task {n:02d} to In Progress", client.call("PATCH", f"/tasks/{created['id']}", token=owner, body={"status": "In Progress"}), 200)

    def total(params):
        return client.call("GET", "/tasks", token=owner, params={"project_id": pid, **params})

    s.expect("search 'Smoke filter 1' -> 3 (10, 11, 12)", total({"search": "smoke FILTER 1"}), 200, data_check=lambda p: p["data"]["total"] == 3)
    s.expect("search matches descriptions ('ALPHA' -> 6)", total({"search": "ALPHA"}), 200, data_check=lambda p: p["data"]["total"] == 6)
    s.expect("status In Progress -> 3", total({"status": "In Progress"}), 200, data_check=lambda p: p["data"]["total"] == 3)
    s.expect("priority High -> 4", total({"priority": "High"}), 200, data_check=lambda p: p["data"]["total"] == 4)
    s.expect("status + priority combine (In Progress + High -> 1)", total({"status": "In Progress", "priority": "High"}), 200, data_check=lambda p: p["data"]["total"] == 1)
    s.expect(
        "pagination: 13 tasks, limit 5 -> 3 pages, last page has 3",
        total({"limit": 5, "page": 3}),
        200,
        data_check=lambda p: (p["data"]["total"], p["data"]["total_pages"], len(p["data"]["items"])) == (13, 3, 3),
    )
    s.expect("invalid status filter -> 422", total({"status": "Done"}), 422)
    s.expect("member's 'assigned to me' -> 3", client.call("GET", "/tasks", token=member, params={"assigned_to_me": "true"}), 200, data_check=lambda p: p["data"]["total"] == 3)

    # --- dashboard ----------------------------------------------------------------------
    expected = {"total_projects": 1, "active_projects": 1, "total_tasks": 13, "completed_tasks": 1, "pending_tasks": 12}
    for role, token in (("owner", owner), ("member", member)):
        s.expect(
            f"dashboard stats for the {role} match",
            client.call("GET", "/dashboard/stats", token=token),
            200,
            data_check=lambda p: all(p["data"][k] == v for k, v in expected.items()),
        )
    s.expect("dashboard stats for an outsider are all zero", client.call("GET", "/dashboard/stats", token=outsider), 200, data_check=lambda p: p["data"]["total_tasks"] == 0 and p["data"]["total_projects"] == 0)

    # --- delete a task (back to Todo first) ---------------------------------------------
    s.expect("member moves the completed task back to Todo", client.call("PATCH", f"/tasks/{tid}", token=member, body={"status": "Todo"}), 200)
    s.expect("owner deletes the Todo task", client.call("DELETE", f"/tasks/{tid}", token=owner), 200)
    s.expect("deleted task is gone (404)", client.call("GET", f"/tasks/{tid}", token=owner), 404)

    # --- remove member ------------------------------------------------------------------
    assigned_before = total({"assignee_id": member_id})[1]["data"]["total"]
    s.check("member still has assigned tasks before removal", assigned_before == 2, str(assigned_before))
    s.expect("owner cannot remove themselves (400)", client.call("DELETE", f"/projects/{pid}/members/{users['owner']['id']}", token=owner), 400)
    s.expect("owner removes the member", client.call("DELETE", f"/projects/{pid}/members/{member_id}", token=owner), 200)
    s.expect("removing the member unassigned their tasks", total({"assignee_id": member_id}), 200, data_check=lambda p: p["data"]["total"] == 0)
    s.expect("removed member loses access (403)", client.call("GET", f"/projects/{pid}", token=member), 403)

    # --- delete project -----------------------------------------------------------------
    s.expect("owner deletes the project", client.call("DELETE", f"/projects/{pid}", token=owner), 200)
    s.expect("deleted project is gone (404)", client.call("GET", f"/projects/{pid}", token=owner), 404)
    s.expect("logout", client.call("POST", "/auth/logout", token=owner), 200)


def main() -> int:
    parser = argparse.ArgumentParser(description="End-to-end smoke test for a running stack.")
    parser.add_argument("--frontend-url", default=os.environ.get("FRONTEND_URL", "http://localhost:3000"))
    parser.add_argument("--backend-url", default=os.environ.get("BACKEND_URL", "http://localhost:8000"))
    parser.add_argument("--timeout", type=float, default=float(os.environ.get("SMOKE_TIMEOUT", "120")), help="readiness timeout in seconds")
    parser.add_argument("--skip-frontend", action="store_true", help="only test the API")
    args = parser.parse_args()

    frontend_url = None if args.skip_frontend else args.frontend_url
    client = Client(args.backend_url)
    smoke = Smoke()
    print(f"Smoke test: backend={args.backend_url} frontend={frontend_url or '(skipped)'}", flush=True)
    started = time.monotonic()
    try:
        wait_until_ready(client, frontend_url, args.timeout)
        run(client, smoke, frontend_url)
    except SmokeFailure:
        print(f"\nSMOKE TEST FAILED after {smoke.passed} passing step(s).", flush=True)
        return 1
    except Exception as exc:  # unexpected error: report, never hang
        print(f"FAIL  unexpected error: {type(exc).__name__}: {exc}", flush=True)
        return 1
    print(f"\nSMOKE TEST PASSED: {smoke.passed} steps in {time.monotonic() - started:.1f}s.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
