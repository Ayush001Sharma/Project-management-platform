# Code review study guide

A guide for explaining this implementation in a code review. Every answer points at the code that implements it. Short version first, then the "why".

**Contents**

1. [Reading order](#1-reading-order)
2. [Backend fundamentals](#2-backend-fundamentals)
3. [Data model and database](#3-data-model-and-database)
4. [Authentication](#4-authentication)
5. [Authorization (PBAC)](#5-authorization-pbac)
6. [Frontend](#6-frontend)
7. [Docker and deployment](#7-docker-and-deployment)
8. [Testing and CI](#8-testing-and-ci)
9. [Design decisions, trade-offs and weaknesses](#9-design-decisions-trade-offs-and-weaknesses)
10. [Questions that expose weak spots, with answers](#10-questions-that-expose-weak-spots-with-answers)
11. [Incident: CI failure from a transitive dependency](#11-incident-ci-failure-from-a-transitive-dependency)

---

## 1. Reading order

Read these in order; each builds on the previous one.

1. `CLAUDE.md`: the project rules (layout, policies, decisions) in one page.
2. `backend/app/main.py`: how the app is assembled: middleware, exception handlers, routers, `/health`.
3. `backend/app/models/` (`user.py`, `project.py`, `project_member.py`, `task.py`, `enums.py`) and `backend/alembic/versions/0001_create_core_tables.py`: the data.
4. `backend/app/core/` (`config.py`, `security.py`, `dependencies.py`, `exceptions.py`): settings, hashing/JWT, `get_current_user`, error handling.
5. `backend/app/authorization/` in this order: `actions.py`, `decision.py`, `registry.py`, `policy_engine.py`, `project_policies.py`, `task_policies.py`, `helpers.py`, `membership_store.py`, `validators.py`, `authorization_errors.py`. Then `docs/pbac.md`.
6. One vertical slice end to end: `routers/tasks.py` -> `services/task_service.py` (`update_task`, `delete_task`, `list_tasks`) -> the policies it calls.
7. Tests that prove the rules: `tests/test_authorization.py`, `tests/test_architecture.py`, `tests/test_tasks_api.py`.
8. Frontend entry: `frontend/src/main.jsx`, `App.jsx`, `context/AuthProvider.jsx`, `services/api.js`, `components/routing/ProtectedRoute.jsx`.
9. One page end to end: `pages/TaskDetailsPage.jsx` and `components/tasks/TaskListPanel.jsx` with `hooks/useTaskListQuery.js` and `hooks/useApiResource.js`.
10. Delivery: `docker-compose.yml`, `backend/Dockerfile` + `entrypoint.sh`, `frontend/Dockerfile` + `nginx.conf`, `.github/workflows/ci.yml`, `scripts/smoke_test.py`.

---

## 2. Backend fundamentals

**Why FastAPI?** Request and response bodies are Pydantic models, so validation, serialisation and the OpenAPI docs come from the same type hints. Its dependency injection (`Depends`) gives a clean place for "the database session" and "the current user". It is fast enough for this workload and the interactive `/docs` page makes the API easy to review.

**How is the backend organised?** `routers/` (HTTP), `services/` (business logic), `authorization/` (permissions), `models/` + `database/` (persistence), `schemas/` (Pydantic models), `core/` (config, security, errors, logging). See the layer diagram in [architecture.md](architecture.md#2-backend).

**Router vs service.** A router only declares the HTTP contract and delegates, e.g. `routers/tasks.py#patch_task` calls `task_service.update_task(db, current_user, task_id, payload.changes())` and wraps the result in `success_response`. The service decides everything else: it loads the task, calls `authorize()`, validates the assignee, applies the change and commits. This keeps rules testable without HTTP and keeps routers boring.

**Dependency injection: `get_db` and `get_current_user`.**
- `database/connection.py#get_db` creates a session from `SessionLocal` and `yield`s it; the `finally` block closes it after the response, even on errors. Tests override it (`tests/conftest.py#client`) to point at an isolated database.
- `core/dependencies.py#get_current_user` depends on `HTTPBearer(auto_error=False)` and `get_db`. It raises `UnauthorizedError` (401, `WWW-Authenticate: Bearer`) for a missing header, malformed or invalid token, an expired token, a non-UUID subject, or a user that no longer exists.

**Sessions and transactions.** One session per request. `SessionLocal` uses `autoflush=False` and `expire_on_commit=False` (objects stay readable after commit, which the services use to build responses). Each service operation commits once at the end, so multi-step changes are atomic: `project_service.create_project` inserts the project, `flush()`es to get its id, inserts the owner's membership, then commits once; `remove_member` deletes the membership and unassigns that user's tasks in the same transaction. If anything raises before the commit, closing the session rolls the transaction back.

**Validation.** Pydantic schemas in `schemas/` trim and bound strings (`StringConstraints`), validate emails (`EmailStr`), enums (`TaskStatus`, `TaskPriority`) and UUIDs, and enforce cross-field rules (e.g. `AddMemberRequest` requires exactly one of `email` or `user_id`). Query parameters for lists are a Pydantic model too (`TaskListQuery`), so `page`, `limit` and enum filters are validated before any code runs. Failures become a 422 envelope with `[{field, message}]`.

**Centralised error handling and the envelope.** `core/exceptions.py` defines `AppException` and subclasses (`BadRequestError` 400, `UnauthorizedError` 401, `ForbiddenError` 403, `NotFoundError` 404, `ConflictError` 409, `UnprocessableEntityError` 422). `register_exception_handlers` installs handlers for these, for `RequestValidationError`, for Starlette HTTP errors (404/405 for unknown routes), for `SQLAlchemyError` (logged; generic 500, or generic 409 for `IntegrityError`) and for any other `Exception` (logged with traceback; generic 500). Every response uses `schemas/common.py`'s envelope. A test route raises an exception containing a fake password and SQL, and the test asserts none of it reaches the response (`tests/test_auth.py`).

---

## 3. Data model and database

**Why a `project_members` table?** Users and projects are many-to-many. A join table with one row per (project, user) pair is the standard relational model: it can carry `joined_at`, the database can enforce that a pair appears once, and "projects I can see" is a single indexed subquery (`authorization/helpers.py#accessible_project_ids_query`).

**How the many-to-many works here.** `ProjectMember` has `project_id` and `user_id` foreign keys. Membership checks are `SELECT ... FROM project_members WHERE project_id = ? AND user_id = ?` (`helpers.py#is_project_member`). The owner is stored on `projects.owner_id` and also inserted as a member at creation, so visibility is always a membership check and the owner never needs a special case.

**Foreign keys and cascade choices.**

| FK | Rule | Why |
| --- | --- | --- |
| `project_members.project_id`, `tasks.project_id` | `ON DELETE CASCADE` | Deleting a project must delete its members and tasks (requirement). The ORM relationships use `passive_deletes=True`, so the database does it in one statement. |
| `project_members.user_id` | `ON DELETE CASCADE` | A deleted user has no memberships. |
| `tasks.assignee_id` | `ON DELETE SET NULL` | Deleting a user keeps the task, unassigned. |
| `projects.owner_id`, `tasks.created_by` | `ON DELETE RESTRICT` | Owners and creators are history; deleting them must be a deliberate decision. |

**Preventing duplicate membership.** Two layers: the service checks first (`membership_store.add_member` returns `None` if the row exists, and `project_service.add_member` answers 409 with a clear message), and the database has `UNIQUE (project_id, user_id)` (`uq_project_members_project_id_user_id`) for concurrent requests; a race that gets past the check fails at commit and the global `IntegrityError` handler answers 409.

**Migrations.** Alembic owns the schema; the app never calls `create_all` at startup. `alembic/env.py` reads `DATABASE_URL` from settings, targets `Base.metadata`, and can reuse a connection passed in (used by the PostgreSQL test run). The single revision `0001_create_core_tables.py` was autogenerated against PostgreSQL and then reviewed: `now()` defaults replaced with portable `sa.func.now()`, constraint names made deterministic by the naming convention in `database/base.py`. The container runs `alembic upgrade head` on every start (idempotent).

**Indexes and why.**

| Index | Used by |
| --- | --- |
| unique `ix_users_email` | login and registration lookups; uniqueness of accounts |
| `ix_projects_owner_id` | owner lookups and the RESTRICT check |
| `ix_project_members_project_id`, `ix_project_members_user_id` (+ the unique constraint) | membership checks, member lists, `accessible_project_ids_query` |
| `ix_tasks_project_id` | every task list (scoped by project) and cascades |
| `ix_tasks_assignee_id` | "assigned to me", unassigning on member removal |
| `ix_tasks_status`, `ix_tasks_priority` | list filters and dashboard aggregates |

Status and priority are strings with CHECK constraints (`native_enum=False, create_constraint=True`) so the same migration works on PostgreSQL and SQLite.

---

## 4. Authentication

**JWT creation, validation and expiry.** `core/security.py#create_access_token(subject)` signs `{"sub": user_id, "iat": now, "exp": now + ACCESS_TOKEN_EXPIRE_MINUTES}` with `SECRET_KEY` and `JWT_ALGORITHM` (HS256) using python-jose. `decode_access_token` requires `sub`, `iat` and `exp`, and maps an expired signature to `TokenExpiredError` and anything else (bad signature, malformed, missing claims) to `TokenInvalidError`. `get_current_user` turns both into 401 ("Token has expired" / "Invalid authentication token") and then loads the user by id, so a token for a deleted user is also 401.

**Password hashing and the 72-byte bcrypt limit.** `hash_password` uses the `bcrypt` library directly with a configurable cost (`BCRYPT_ROUNDS`, default 12). bcrypt only uses the first 72 **bytes** of a password; instead of silently truncating, the schema (`schemas/auth.py#RegisterRequest`) rejects passwords over 72 bytes with a 422, and `hash_password` refuses them too. Bytes, not characters: `"é" * 40` is 40 characters but 80 bytes. `verify_password` returns `False` for over-long input or a malformed hash. `auth_service.authenticate_user` compares against a dummy hash when the email is unknown, so "unknown email" and "wrong password" take similar time and return the identical message.

**Logout design.** `POST /api/auth/logout` requires a valid token and returns 200, but the server keeps no sessions, so it cannot revoke anything: the client deletes the token (`AuthProvider.logout` always clears local state, even if the call fails). An already-issued token remains valid until `exp`, which is why tokens live 30 minutes. A denylist or refresh-token rotation would fix that at the cost of server state (see section 9).

**Production secret.** `core/config.py` refuses `ENVIRONMENT=production` with an empty, default, placeholder or short (< 32 characters) `SECRET_KEY`; both the app and Alembic fail to start, and the error hides input values (`hide_input_in_errors=True`).

---

## 5. Authorization (PBAC)

**RBAC vs PBAC.** RBAC grants permissions to roles ("editors can edit tasks"). Our rules depend on the relationship between the user and a specific resource and on its state ("the creator or assignee of *this* task", "the owner of *this task's project* while it is Todo"), which roles cannot express without one role per project per user. PBAC evaluates a policy function per action with the user, the resource and optional context. There are no global roles in this system.

**Where the rules live.** Only in `backend/app/authorization/`:
- `actions.py`: the `Action` enum (`project:view`, ..., `task:complete`).
- `registry.py`: the `@policy(action, resource=..., rule=...)` decorator and the action -> policy table.
- `project_policies.py`, `task_policies.py`: one small function per action returning a `Decision`.
- `policy_engine.py`: `evaluate()` and `authorize()`.
- `authorization_errors.py`: `AuthorizationDenied` (403), `PolicyRuleViolation` / `TaskCompletionNotAllowed` (422).
- `helpers.py`: `is_project_member`, `is_project_owner`, `accessible_project_ids_query`, `tasks_assigned_to`.
- `membership_store.py`: adding/listing/removing membership rows (data management, not decisions).
- `validators.py`: `ensure_assignee_is_member` (422).

**`authorize()` end to end for `task:delete`** (`DELETE /api/tasks/{id}`):
1. `get_current_user` authenticates (401 otherwise).
2. `task_service.delete_task` loads the task; missing -> 404 before any authorization.
3. `authorize(user, Action.TASK_DELETE, task, db=db)`: `evaluate()` checks the user is present, parses the action, finds the registered `Policy`, checks the resource is a `Task`, then calls `task_policies.can_delete_task`.
4. The policy checks `is_project_owner(user.id, task.project)` first ("Only the project owner can delete tasks"), then `task.status == Todo` ("Only tasks in Todo status can be deleted"). Both must hold.
5. Deny: the engine logs `user`, `action`, `resource` id and reason, and raises `AuthorizationDenied` -> 403 envelope. Allow: returns `None`, the service deletes and commits.

**`authorize()` end to end for `task:complete`** (`PATCH /api/tasks/{id}` with `{"status": "Completed"}`):
1. `update_task` loads the task (404) and runs `authorize(..., TASK_UPDATE, task)`: a project member who is the creator or the assignee, else 403.
2. A new non-null `assignee_id` is validated with `ensure_assignee_is_member` (422), which share-locks the membership row until the update commits.
3. Because the resulting status is Completed, it calls `authorize(..., TASK_COMPLETE, task, context={changed assignee_id/title/description})`.
4. `can_complete_task` computes the effective value of each field (context wins, even when it is `None`), and collects **every** failure: "Task must have an assignee", "... a title", "... a description" (whitespace counts as blank).
5. Any failure returns `Decision.rule_violation(...)`; the engine raises `TaskCompletionNotAllowed` -> 422 with the full list. Otherwise the change is applied and committed. The same check runs when an already-Completed task is edited, so it can never end up Completed without the required fields.

**How membership and ownership are checked.** Membership: an indexed `SELECT` on `project_members` (`is_project_member`). Ownership: `project.owner_id == user.id` (`is_project_owner`). Both are called only from policies and the membership store.

**How unauthorized task deletion is prevented.** The only code path that deletes a task is `task_service.delete_task`, which always calls `authorize(... TASK_DELETE ...)` before `db.delete`. The rule is enforced on the server regardless of the UI (the UI only hides the button as a hint). Tests cover every combination: owner + Todo allowed; owner + In Progress / Completed denied; creator, assignee, plain member and outsider denied (`tests/test_authorization.py`, `tests/test_tasks_api.py`).

**Keeping it centralised.** `tests/test_architecture.py` scans routers and services for owner/creator/assignee comparisons, `ProjectMember` queries, membership-helper calls and hand-raised 403s, and fails if it finds any. It has self-tests that feed it bad and good snippets.

---

## 6. Frontend

**How React talks to FastAPI.** All requests go through one Axios instance (`services/api.js`). `baseURL` is `VITE_API_BASE_URL` (`/api` under Docker, same origin through nginx). A request interceptor adds `Authorization: Bearer <token>`. Resource wrappers (`services/projectService.js`, `taskService.js`, `dashboardService.js`, `authService.js`) unwrap the envelope and accept an `AbortSignal`.

**Auth state.** `context/AuthProvider.jsx` holds `user`, `token`, `loading` (while the start-up `/auth/me` check runs) and `sessionEnd`. `login()` stores the token and user; `logout()` calls the API then always clears local state. A 401 on any protected request is caught by the response interceptor, which clears the token and calls the handler `AuthProvider` registered with `setUnauthorizedHandler`; that records `sessionEnd = expired`.

**Protected routes.** `components/routing/ProtectedRoute.jsx` shows a loader while `loading`, renders the page if authenticated, otherwise redirects to `/login` with state built by `context/sessionEnd.js#loginRedirectState` (the "session expired" or "signed out" message and the page to return to). The provider never navigates itself: React Router applies navigations as transitions, so a second imperative `navigate()` raced the guard's redirect and lost the message (a bug found in browser testing). This is UX only; the server authorizes every call.

**Error display.** `utils/errors.js#getApiError` maps any error to `{message, fieldErrors, status}` (network failures: "Cannot reach the server", 5xx: a generic message). Forms put `fieldErrors` under each field and show the message in an alert; actions show the server's 403 message in a toast/alert without breaking the page; 403/404 on a page load shows `NoAccessState`; `getErrorDetails` lists every unmet completion condition (`components/ApiErrorAlert.jsx`). `components/ErrorBoundary.jsx` catches rendering bugs.

**Search, filter and pagination.**
- `hooks/useTaskListQuery.js` keeps `search`, `status`, `priority`, `sort_by`, `order`, `page` (and My Tasks' `scope`) in the URL, so refresh and Back work. The search box is debounced (400 ms) before it reaches the URL. Defaults are left out of the URL.
- Because React Router applies navigations as transitions, two quick changes could both start from the old query string and the first would be lost. Updates therefore build on the latest *requested* query and track pending navigations (a regression test reproduces the race).
- `hooks/useApiResource.js` fetches for the current parameters, aborts the previous request and ignores any response that is not for the latest request key, so out-of-order responses never show.
- `components/tasks/TaskListPanel.jsx` renders loading / error (Retry) / "No tasks yet" / "No tasks match your filters" / list + `Pagination`. `TaskList.jsx` renders a real `<table>` on wide screens and cards on narrow ones from one column definition.

**How the dashboard gets stats.** `pages/DashboardPage.jsx` calls `dashboardService.getStats()` (`GET /api/dashboard/stats`) once through `useApiResource`; the backend computes everything with aggregate queries scoped to the user's projects (`services/dashboard_service.py`).

---

## 7. Docker and deployment

**Dockerfile vs Compose.** A Dockerfile describes how to build **one image** (`backend/Dockerfile`, `frontend/Dockerfile`). `docker-compose.yml` describes how to **run several containers together**: which images, environment, ports, volumes, health checks and start order.

**Why separate containers?** Each service has its own lifecycle, dependencies and scaling needs (Postgres, a Python API, a static web server). Separate containers keep images small and focused, let one restart without the others, and mirror how they would be deployed.

**How the backend reaches Postgres.** Compose puts all services on one network where each service name is a DNS name. The backend's `DATABASE_URL` is built from the `POSTGRES_*` variables and points to `db:5432`. The host port 5433 is only for tools on your machine.

**Volumes.** `pgdata` is a named volume mounted at Postgres's data directory, so data survives `docker compose down`/`up`. `docker compose down -v` deletes it. Postgres only reads `POSTGRES_USER`/`POSTGRES_PASSWORD` when the volume is first initialised.

**Environment variables in containers.** Compose substitutes `${VAR:-default}` from a root `.env` (optional) or the shell, then passes them as environment variables. The backend reads them with pydantic-settings. `VITE_API_BASE_URL` is a **build argument**, because Vite bakes it into the static JavaScript at build time.

**Why nginx proxies `/api`.** The browser loads the app and calls the API on the same origin (`localhost:3000`), so no CORS preflight is needed and the frontend build doesn't need to know the backend's address. nginx resolves `backend` through Docker's DNS per request, so it starts even before the backend exists and follows a restarted backend.

**Entrypoint.** `backend/entrypoint.sh` waits for the database (`python -m app.database.wait_for_db`, bounded by `DB_WAIT_TIMEOUT`), runs `alembic upgrade head`, then `exec`s Uvicorn (so it receives stop signals). Any failure exits with a clear message; `restart: on-failure:5` stops a crash loop.

---

## 8. Testing and CI

**Unit vs API tests.** Unit-level tests call code directly: models and constraints (`test_models.py`), policies through `authorize()`/`evaluate()` with real rows (`test_authorization.py`), settings (`test_config.py`). API tests go through HTTP with `TestClient` and real tokens (`test_auth.py`, `test_projects_api.py`, `test_members_api.py`, `test_tasks_api.py`, `test_task_search.py`, `test_dashboard_api.py`).

**How PBAC is tested.** `test_authorization.py` builds a "world" (owner, member, creator, assignee, outsider, a project and a task) and runs a parametrised matrix with an allow and a deny case for every action, plus engine behaviour (unknown action, missing policy, `None` user, wrong resource type), exact denial messages, logging, and edge cases (removed creator, owner who is also creator). A guard test fails if an `Action` has no policy.

**How unauthorized requests are tested.** Every endpoint is called without a token (401), with malformed, wrongly signed and expired tokens, and with a token for a deleted user (`test_auth.py`); each project/task endpoint is called as non-members (403), plain members (403 for owner actions) and the owner who is neither creator nor assignee (403 on update); listings and the dashboard are checked never to include other projects' data.

**Databases in tests.** `tests/conftest.py` uses in-memory SQLite with foreign keys enabled by default (fast), or PostgreSQL when `TEST_DATABASE_URL` is set; then the schema is built by the Alembic migrations, not `create_all`, and tables are truncated after each test. Both modes pass (379 tests plus 1 skipped on SQLite; 380 on PostgreSQL, where a concurrency test also runs). The `client` fixture re-raises any exception that escapes the app, so an unexpected failure shows its real traceback in pytest; `client_500` exists only for the tests that check the generic 500 envelope.

**Frontend tests.** Vitest + React Testing Library with the services mocked: validators, error mapping, the 401 interceptor, route guards, every page's states, permission-aware controls, URL sync, debounce, stale responses, modal focus. 146 tests.

**CI.** `.github/workflows/ci.yml`: backend tests on SQLite and on a `postgres:16` service; frontend lint/test/build; then `docker compose build`, `docker compose up -d --wait`, `scripts/smoke_test.py` (58 steps), logs on failure, teardown.

---

## 9. Design decisions, trade-offs and weaknesses

| Decision | Why | Weakness / how to improve |
| --- | --- | --- |
| Token in `localStorage` | Simple; no CSRF handling; plain `Authorization` header | Readable by XSS. Improve: HttpOnly, SameSite cookie plus CSRF protection, or short access token + refresh token rotation. |
| Stateless logout, no refresh tokens | No server session store | Tokens can't be revoked before `exp`. Improve: refresh tokens with rotation and a revocation list. |
| `task:update` = creator or assignee only (spec-literal) | Matches the requirement exactly | Owners can't fix others' tasks. Improve: add "or project owner" to the policy (one line) if the product wants it. |
| 403 (not 404) for non-members | Required HTTP mapping | Reveals that an id exists. Improve: return 404 for non-members. |
| Regex architecture guard | Cheap, fast, readable | Can be bypassed deliberately. Improve: an AST-based check or import-linter rules. |
| SQLite for the default test run | Fast feedback | Engine differences (e.g. ASCII-only case folding). Mitigated by running the same suite on PostgreSQL in CI. |
| Generic 409 for any `IntegrityError` | Never leak SQL; covers races | Can mislabel a programming error as a conflict. Improve: map by constraint name. |
| Policies as code, not data | Type-checked, testable, reviewable | Changing a rule needs a deploy. Improve: configurable policies if the product needs per-tenant rules. |
| Single migration | Schema built in one phase | Later changes need new revisions; never edit `0001`. |
| Docker verified on Linux CI only | No Windows machine in the build environment | Must be checked on Windows Docker Desktop. |

---

## 10. Questions that expose weak spots, with answers

**"Logout doesn't actually invalidate the token, does it?"** Correct. JWTs are stateless; logout deletes the token on the client. A stolen token works until it expires (30 minutes by default). That is a documented trade-off; the fix is refresh-token rotation or a server-side denylist keyed by token id.

**"Why can't the project owner edit a task in their own project?"** The requirement defines `task:update` as creator or assignee, and the code follows it literally; it is tested explicitly. The owner can still delete Todo tasks and manage members. Allowing owners would be a one-line change in `task_policies.can_update_task`.

**"What stops a developer adding `if project.owner_id == user.id` in a service?"** `tests/test_architecture.py` fails the build. It is a regex scan, so it catches honest mistakes, not deliberate obfuscation; code review covers the rest.

**"Two people add the same member at the same moment. What happens?"** Both pass the service check; one insert succeeds and the other violates `UNIQUE (project_id, user_id)` at commit. The global handler turns the `IntegrityError` into a 409. No duplicate row can exist.

**"What if a member is removed while someone assigns them a task?"** `ensure_assignee_is_member` reads the membership row with `SELECT ... FOR SHARE`, held until the task update commits. If the removal comes second, its `DELETE` waits for the update to commit and its `UPDATE tasks SET assignee_id = NULL` then sees and clears the new assignment; if the removal comes first, the check finds no row and answers 422. Before this lock, parallel requests left the task assigned to a non-member in most trials. `tests/test_assignment_race.py` reproduces the interleaving (PostgreSQL only).

**"Can a removed member still change their old task?"** No. `task:update` requires project membership in addition to creator-or-assignee, so a removed creator gets 403 on `PUT`/`PATCH` (earlier versions allowed it, which also let them read the task back through the update response). Their assignments are cleared on removal. Covered by `test_creator_removed_from_project_cannot_update_or_read_the_task`.

**"How do you know the tests aren't passing by accident?"** During development, deliberate mutations were made on scratch copies (e.g. removing the Todo check, allowing unknown actions, disabling the debounce or the stale-response guard) and the relevant tests failed each time. The PostgreSQL run in CI uses the real migrations.

**"Isn't the dashboard slow with many tasks?"** It uses a fixed number of aggregate queries (counts, `SUM(CASE ...)`, `COUNT(DISTINCT ...)`) on indexed columns, not Python loops; a test asserts list endpoints use a constant number of queries.

**"Why does search on SQLite miss 'É' vs 'é'?"** SQLite's `LOWER`/`LIKE` only fold ASCII letters. PostgreSQL's `ILIKE` handles them. Production and CI use PostgreSQL.

**"What happens if the database is down when the backend starts?"** `wait_for_db` retries for `DB_WAIT_TIMEOUT` seconds, then the container exits with a clear message (password masked); Compose restarts it at most five times. A failed migration also stops the container instead of serving a half-migrated schema.

**"Has this been run on Windows?"** Not yet. The Docker stack is built, started and smoke-tested in CI on Linux; line endings are forced to LF by `.gitattributes` and stripped defensively in the backend image. It still needs a manual run on Windows Docker Desktop.

---

## 11. Incident: CI failure from a transitive dependency

**What happened.** The pull-request CI run for the finished branch failed in the backend job: every test that made an HTTP request got a 500 (70 failed, 168 errors, 131 passed), even validation tests that should return 422, with no traceback in the log. The push run of the *same commit* had passed eight minutes earlier.

**How it was diagnosed.**
1. The failing run was a `pull_request` run, which tests a merge commit; `git diff` showed it was identical to the branch, so the code was not the cause.
2. Both runs used the same runner image and Python. Diffing pip's "Successfully installed" lines showed exactly one change: `opentelemetry-api` 1.45.3 -> 1.46.0. Nothing in `requirements.txt` mentioned it: FastAPI 0.165.0 requires `opentelemetry-api>=1.44.0`, unbounded.
3. A fresh venv from `requirements.txt` reproduced it locally. Calling the app with `TestClient(raise_server_exceptions=True)` showed the real error: `TypeError: get_logger() takes 1 positional argument but 3 positional arguments ... were given`, raised in `fastapi/telemetry/_asgi.py` inside `FastAPI.__call__`.

**Root cause.** FastAPI 0.165 has built-in OpenTelemetry instrumentation that wraps every request *outside* the app's middleware and exception handlers. It switches itself on when the global OpenTelemetry providers do not look "unconfigured". In `opentelemetry-api` 1.46.0 the default logger provider no longer passed FastAPI's check, so the instrumentation turned on, and its call `_logs.get_logger("fastapi", version, ...)` hit the new keyword-only signature: a `TypeError` on every HTTP request. Because the failure happened outside our handlers, our logging never saw it, and the test client (then `raise_server_exceptions=False`) turned it into a silent 500. FastAPI 0.165.1 has the same problem. A production image built that day would have been broken the same way.

**Fixes.**
- `app/main.py` disables FastAPI's native telemetry (`telemetry={"tracing": False, "metrics": False, "logs": False}`): the app does not use OpenTelemetry, so this code no longer runs on the request path whatever version is installed.
- `backend/constraints.txt` locks every transitive dependency; CI, the Dockerfile and the local setup install with `-c constraints.txt`, and `scripts/check_backend_lock.py` plus `pip check` verify the environment in CI.
- Diagnosability: the test `client` now re-raises exceptions that escape the app (the real traceback appears in pytest output); `setup_logging` no longer removes other handlers (pytest's, Uvicorn's), and `alembic/env.py` no longer replaces the root logger's handlers when migrations run in-process for the PostgreSQL test run. The catch-all handler logs the exception object with its traceback (tested).

**Regression protection.** `tests/test_app_wiring.py` simulates "OpenTelemetry looks configured" (the 1.46.0 behaviour) and asserts the instrumentation stays off and that `/health`, a 422 and a 201 work end to end; without the fix it fails on both 1.45.3 and 1.46.0. A weekly CI job runs the suite with the latest unlocked dependencies, so the next upstream break shows up as a scheduled failure rather than a broken pull request.

**Lesson.** Pinning direct dependencies is not enough; lock the whole graph, keep a separate early-warning job for upgrades, and make tests surface exceptions from every layer.
