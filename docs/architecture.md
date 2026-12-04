# Architecture

A deeper companion to the [README](../README.md#3-architecture-overview). Diagrams here are the same as in the README where they overlap; this document adds the request flows step by step. Authorization design is covered in [pbac.md](pbac.md).

## 1. System overview

```mermaid
flowchart LR
    Browser["Browser<br/>React SPA"]
    subgraph Docker Compose
        Nginx["frontend<br/>nginx :80 (host :3000)"]
        API["backend<br/>FastAPI + Uvicorn :8000"]
        DB[("db<br/>PostgreSQL 16 :5432 (host :5433)")]
    end
    Browser -- "GET /, /assets/*" --> Nginx
    Browser -- "/api/* (same origin)" --> Nginx
    Nginx -- "proxy /api/* to backend:8000" --> API
    API -- "SQLAlchemy / psycopg2" --> DB
```

| Service | Image | Responsibility |
| --- | --- | --- |
| `frontend` | `node:22-alpine` (build) then `nginx:1.27-alpine` | Serves the built SPA; falls back to `index.html` for client routes; proxies `/api/` to `http://backend:8000` (resolved per request via Docker DNS); gzip; one-year immutable cache for hashed `/assets/`, `no-cache` for the HTML shell. |
| `backend` | `python:3.13-slim`, non-root | FastAPI app. `entrypoint.sh` waits for the database (`DB_WAIT_TIMEOUT`), runs `alembic upgrade head`, then `exec`s Uvicorn. HEALTHCHECK on `/health`. |
| `db` | `postgres:16` | Data in the named volume `pgdata`; `pg_isready` healthcheck. |

Startup order is health-gated in `docker-compose.yml`: `db` healthy, then `backend` starts and becomes healthy, then `frontend` starts. Inside the Compose network the backend reaches Postgres at `db:5432` and nginx reaches the backend at `backend:8000`; the host only sees the published ports 3000, 8000 and 5433.

## 2. Backend

### Layers

```mermaid
flowchart TB
    R["routers/<br/>HTTP shape: path, params, Pydantic bodies, response models"]
    S["services/<br/>business logic + transactions"]
    A["authorization/<br/>authorize(), policies, membership helpers"]
    M["models/ + database/<br/>SQLAlchemy models, sessions"]
    C["core/<br/>config, security, dependencies, exceptions, logging"]
    R --> S
    S --> A
    S --> M
    A --> M
    R -. "Depends(get_current_user), Depends(get_db)" .-> C
```

- **Routers** (`app/routers/*.py`) do three things: declare the HTTP contract (validated by Pydantic), call one service function, and wrap the result with `success_response(...)`. They contain no business rules and no permission checks.
- **Services** (`app/services/*.py`) own the logic and the transaction. Every operation on an existing resource follows **load (404) -> `authorize()` (403/422) -> act -> commit**.
- **Authorization** (`app/authorization/`) is the only package that compares owners/creators/assignees or queries memberships. An architecture test enforces this.
- **Models** (`app/models/`) are SQLAlchemy 2.0 typed models; `app/database/connection.py` builds the engine and `SessionLocal`, and `get_db` yields one session per request and always closes it.

### Cross-cutting concerns

| Concern | Where | Behaviour |
| --- | --- | --- |
| Configuration | `core/config.py` | `pydantic-settings`, environment variables only, cached `get_settings()`. Refuses to start in production with a weak `SECRET_KEY`; validation errors never echo values. |
| Authentication | `core/security.py`, `core/dependencies.py` | bcrypt hashing (72-byte limit enforced), HS256 JWT with `sub`/`iat`/`exp`; `get_current_user` maps missing/malformed/invalid/expired tokens and deleted users to 401. |
| Errors | `core/exceptions.py` | `AppException` subclasses map to 400/401/403/404/409/422; global handlers for validation, HTTP, SQLAlchemy and unexpected errors produce the error envelope; details go to the logs only. |
| Envelope | `schemas/common.py` | `ApiResponse[T]` and `ErrorResponse`. |
| Datetimes | `schemas/base.py` | `APIModel` normalises every datetime to UTC (naive values are treated as UTC). |
| Logging | `core/logging.py` | Request middleware logs method, path, status, duration; denials are logged by the policy engine. |
| CORS | `main.py` | Origins from `CORS_ALLOWED_ORIGINS` (needed for the Vite dev server; Docker uses one origin). |

## 3. Request flows

### 3.1 Sign in and use the API

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant SPA as React SPA
    participant API as FastAPI
    participant DB as PostgreSQL
    U->>SPA: email + password
    SPA->>SPA: validateLogin (format only)
    SPA->>API: POST /api/auth/login
    API->>DB: SELECT user by lowercase email
    API->>API: bcrypt.checkpw (dummy hash if unknown email)
    alt wrong email or password
        API-->>SPA: 401 "Invalid email or password"
    else ok
        API-->>SPA: 200 {access_token, user}
        SPA->>SPA: store token (localStorage), set user
        SPA->>API: GET /api/projects (Authorization: Bearer)
        API->>API: get_current_user: decode JWT, load user
        API-->>SPA: 200 envelope
    end
```

Unknown emails are checked against a dummy bcrypt hash so both failure cases take similar time and return the identical message. On a 401 from any protected endpoint (not login/register/logout), the Axios interceptor in `frontend/src/services/api.js` clears the token and calls a handler registered by `AuthProvider`, which records that the session expired; `ProtectedRoute` then makes the single redirect to `/login` with the "session expired" message and the page to return to.

### 3.2 Delete a task (authorization)

```mermaid
sequenceDiagram
    autonumber
    actor U as User (browser)
    participant R as routers/tasks.py
    participant S as task_service.delete_task
    participant E as policy_engine.authorize
    participant P as task_policies.can_delete_task
    participant DB as PostgreSQL
    U->>R: DELETE /api/tasks/{id} (Bearer token)
    R->>R: get_current_user verifies JWT (401 if invalid)
    R->>S: delete_task(db, user, task_id)
    S->>DB: load task
    alt task does not exist
        S-->>U: 404 "Task not found"
    end
    S->>E: authorize(user, TASK_DELETE, task)
    E->>E: user present? known action? policy registered? resource is a Task?
    E->>P: evaluate policy
    P->>DB: task.project (owner id)
    alt not owner, or status is not Todo
        P-->>E: Decision.forbid(reason)
        E-->>U: AuthorizationDenied -> 403 envelope (denial logged)
    else allowed
        P-->>E: Decision.allow
        E-->>S: return None
        S->>DB: DELETE task, COMMIT
        S-->>U: 200 "Task deleted"
    end
```

### 3.3 Change a task's status to Completed

`PATCH /api/tasks/{id}` and `PUT` share `task_service.update_task(db, user, task_id, changes)`:

1. `get_task_or_404` (404).
2. `authorize(user, TASK_UPDATE, task)`: a project member who is the creator or the assignee, else 403.
3. If the change sets a non-null assignee: `ensure_assignee_is_member` (422 "Assignee must be a member of the project"). It share-locks the membership row (`SELECT ... FOR SHARE` on PostgreSQL) until the update commits, so removing that member at the same moment waits and then unassigns the task instead of leaving it assigned to a non-member.
4. If the **resulting** status is Completed (newly set, or already Completed and being edited): `authorize(user, TASK_COMPLETE, task, context=...)` with the changed `assignee_id` / `title` / `description`. The policy evaluates the task as it would be after the change and returns **every** unmet condition, raised as 422 `TaskCompletionNotAllowed`.
5. Apply the changes, commit, refresh, return the task.

PATCH sends only the fields present in the request (`model_fields_set`), so "absent" and "explicit null" are different. The task details page sends only the status for a status change and only the changed fields from the edit form, and updates the UI only after the server accepts the change.

### 3.4 List, search and paginate tasks

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant Q as useTaskListQuery (URL state)
    participant L as TaskListPanel + useApiResource
    participant API as task_service.list_tasks
    participant DB as PostgreSQL
    U->>Q: types "login", picks status, page 2
    Q->>Q: debounce search 400 ms, write ?search=&status=&page= to the URL
    Q->>L: apiParams
    L->>L: abort the previous request, only the latest may update state
    L->>API: GET /api/tasks?search=login&status=Todo&page=2&limit=10
    API->>API: if project_id: load project (404) + authorize PROJECT_VIEW (403)
    API->>DB: COUNT(*) with the same WHERE
    API->>DB: SELECT tasks JOIN project, creator, assignee ORDER BY ..., id LIMIT 10 OFFSET 10
    API-->>L: {items, page, limit, total, total_pages}
    L-->>U: table (desktop) or cards (mobile), pagination
```

- **Scoping:** every query includes `Task.project_id IN accessible_project_ids_query(user)` (membership subquery), so tasks from other projects can never appear, whatever the filters.
- **Search:** case-insensitive `ILIKE` on title and description; `%`, `_` and the escape character `!` are escaped so they match literally.
- **Sorting:** `created_at`, `due_date` (tasks without a due date always last) or `priority` (by rank Low < Medium < High), then `id` as a deterministic tiebreak.
- **No N+1:** the relations are joined in the same query; a test asserts the number of queries does not grow with the page size.
- **Frontend state:** filters, sort and page live in the URL, so refresh and Back restore them. Updates build on the latest *requested* query (React Router applies navigations as transitions), so quick successive changes never overwrite each other; out-of-order responses are discarded by `useApiResource`.

### 3.5 Dashboard statistics

`dashboard_service.get_stats` runs a handful of aggregate queries, all scoped by `accessible_project_ids_query(user)`: project count; task count and completed count (`SUM(CASE ...)`); active projects as `COUNT(DISTINCT project_id)` over tasks whose status is not Completed; the five newest projects (reusing the project list query with member/task counts) and the five most recently updated tasks. Pending = total - completed.

### 3.6 Container startup

```mermaid
sequenceDiagram
    autonumber
    participant C as docker compose
    participant DB as db (postgres:16)
    participant B as backend
    participant F as frontend (nginx)
    C->>DB: start
    DB-->>C: healthy (pg_isready)
    C->>B: start entrypoint.sh
    B->>DB: wait_for_db (retry up to DB_WAIT_TIMEOUT)
    B->>DB: alembic upgrade head
    alt database unreachable or migration fails
        B-->>C: exit 1 with a clear message (restart: on-failure, max 5)
    else ok
        B->>B: exec uvicorn
        B-->>C: healthy (/health)
        C->>F: start nginx
        F-->>C: healthy
    end
```

## 4. Frontend

```mermaid
flowchart TB
    Main["main.jsx<br/>ErrorBoundary > BrowserRouter > ToastProvider > AuthProvider"]
    App["App.jsx routes"]
    Public["PublicOnlyRoute<br/>/login, /register"]
    Protected["ProtectedRoute > AppLayout<br/>/dashboard, /projects, /projects/:id, /tasks, /tasks/:id"]
    Pages["pages/*"]
    Hooks["hooks/<br/>useApiResource, useTaskListQuery, useAuth, useForm"]
    Services["services/<br/>api.js (Axios + interceptors), *Service.js"]
    Main --> App
    App --> Public
    App --> Protected
    Public --> Pages
    Protected --> Pages
    Pages --> Hooks
    Hooks --> Services
    Pages --> Services
```

- **Auth state** (`context/AuthProvider.jsx`): user, token, `loading` during the start-up `/auth/me` check, and `sessionEnd` (expired or signed out) used by `ProtectedRoute` to choose the message on `/login`.
- **Data views** use `useApiResource(fetcher, deps)`: loading / error / data, previous data kept while refetching, previous request aborted, stale responses ignored. Every view has loading, empty, error (with Retry) and success states.
- **Permission hints** (`utils/permissions.js`): owner-only and creator/assignee-only controls are hidden or read-only, but the UI still handles a 403 from any action by showing the server's message.
- **Errors**: `utils/errors.js#getApiError` maps the envelope to `{message, fieldErrors, status}`; `getErrorDetails` returns every message in an `errors` list (used to show all unmet completion conditions).
- **Task lists**: one shared implementation (`components/tasks/TaskListPanel.jsx`, `TaskList.jsx`) renders a real `<table>` on wide screens and cards on narrow ones from the same column definition; the project page and My Tasks both use it.

## 5. Data model

See the ER diagram and table notes in the [README](../README.md#4-database-schema). Key points: UUID primary keys; `project_members` join table with `UNIQUE (project_id, user_id)`; `ON DELETE CASCADE` from projects to members and tasks; `SET NULL` for a deleted assignee; `RESTRICT` for owners and creators; CHECK constraints for status and priority; indexes on every foreign key used for filtering and on status/priority.

## 6. Testing and delivery

| Layer | Tooling | Runs where |
| --- | --- | --- |
| Backend unit + API tests (380; one is PostgreSQL-only) | pytest, FastAPI `TestClient` | locally on SQLite; CI on SQLite and PostgreSQL 16 (schema from Alembic) |
| Frontend tests (146) | Vitest, React Testing Library, jsdom | locally and CI |
| End-to-end smoke test (58 steps) | `scripts/smoke_test.py` (standard library) | against a running stack; CI runs it against `docker compose up --wait` |
| API collection | Postman / newman | `docs/postman/` |

CI (`.github/workflows/ci.yml`) runs backend and frontend jobs in parallel, then the Docker job (build, `up -d --wait`, smoke test, logs on failure, teardown).
