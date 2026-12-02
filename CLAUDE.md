# Project Management Platform: project rules

A Jira/Trello-style project management platform.
Stack: FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL (backend); React (JavaScript) + Vite + Tailwind + Axios + React Router (frontend); Docker + Docker Compose.
Do not reference any company name in code. Work in small phases, commit with meaningful messages, and push to the working branch after every phase.

## Architecture

- Backend layout: `backend/app/{core,database,models,schemas,routers,services,authorization,tests}`, `backend/alembic`
- Frontend layout: `frontend/src/{components,pages,layouts,services,context,hooks,utils}`
- Routers are thin: validate input, call a service, return a response. Business logic lives in services.
- No ownership/membership checks inside routers or services. ALL authorization goes through `authorize(user, action, resource)` in `backend/app/authorization` (`policy_engine.py`, `project_policies.py`, `task_policies.py`, `authorization_errors.py`). RBAC is forbidden; PBAC only.
- Config via environment variables only (pydantic-settings). No hardcoded secrets. Never commit real `.env` files.
- Centralized exception handling; never leak stack traces or DB errors. Log details internally.
- Response envelope:
  - success: `{"success": true, "message": str, "data": ...}`
  - error: `{"success": false, "message": str, "errors": ...}`
- UUID primary keys, `created_at`/`updated_at` timestamps, Alembic migrations (no `create_all` at startup).
- Auth: short-lived JWT access tokens, bcrypt password hashing, logout = client discards the token (document this trade-off in the README).

## Decisions (document in README "Assumptions")

- Project owner is auto-added as a member on project creation.
- Only the owner can add/remove members; the owner cannot be removed.
- A task assignee must be a member of the task's project.
- Removing a member sets their tasks' assignee to null.
- Deleting a project cascades to its members and tasks.
- "Completed" requires: assignee set, non-empty title, non-empty description.
- Active project = at least one task not Completed. Pending task = status != Completed.
- Task status: Todo | In Progress | Completed. Priority: Low | Medium | High.

## Policies (all in the central authorization layer)

1. `project:view`: user is a member
2. `project:update`: user is owner
3. `project:delete`: user is owner
4. `task:create`: user is a project member
5. `task:update`: user is task creator OR task assignee
6. `task:delete`: task.status == Todo AND user is project owner
7. `task:complete`: task has assignee AND required fields complete

HTTP mapping: unauthorized -> 403, missing resource -> 404, unauthenticated -> 401, conflict -> 409, validation -> 422.

## Endpoints

- `/api/auth/{register,login,logout,me}`
- `/api/projects` (+ `/{id}`, `/{id}/members`, `/{id}/members/{user_id}`, `/{id}/tasks`)
- `/api/tasks` (+ `/{id}`) with `search`, `status`, `priority`, `project_id`, `page`, `limit`
- `/api/dashboard/stats`

## Testing

- pytest + FastAPI TestClient.
- If Postgres isn't available in the sandbox, tests may run on SQLite, but models and migrations must stay PostgreSQL-compatible.
- Every PBAC policy gets both an allow test and a deny test.

## Environment

- The final project must run on a Windows machine with Docker Desktop via `docker compose up --build`.
- No OS-specific scripts or paths. All shell scripts must be LF-only (enforced by `.gitattributes`).
