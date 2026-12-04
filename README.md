# Project Management Platform

A Jira/Trello-style project management web app: teams create projects, invite members, and plan and track tasks. Every permission decision is made by a central **policy-based access control (PBAC)** layer on the backend.

**Stack:** FastAPI · SQLAlchemy 2.0 · Alembic · PostgreSQL · React (Vite) · Tailwind CSS · Axios · React Router · Docker Compose · nginx

**Quick start** (needs only Docker):

```bash
docker compose up --build
```

Then open <http://localhost:3000>. API docs: <http://localhost:8000/docs>.

> **Verification status:** the Docker stack is built, started and smoke-tested in CI on Linux (GitHub Actions). It has **not** been tested on Windows Docker Desktop.

---

## Contents

1. [Project overview](#1-project-overview)
2. [Technology choices](#2-technology-choices)
3. [Architecture overview](#3-architecture-overview)
4. [Database schema](#4-database-schema)
5. [Policy-based access control (PBAC)](#5-policy-based-access-control-pbac)
6. [Getting started with Docker](#6-getting-started-with-docker)
7. [Local development without Docker](#7-local-development-without-docker)
8. [Environment variables](#8-environment-variables)
9. [API documentation](#9-api-documentation)
10. [Testing](#10-testing)
11. [Assumptions and decisions](#11-assumptions-and-decisions)
12. [Trade-offs and known limitations](#12-trade-offs-and-known-limitations)
13. [Project structure and Git workflow](#13-project-structure-and-git-workflow)

More detail: [docs/architecture.md](docs/architecture.md) · [docs/pbac.md](docs/pbac.md) · [docs/review-guide.md](docs/review-guide.md)

---

## 1. Project overview

**What it does.** Users register and sign in, create projects, add teammates by email, and manage tasks with a status (Todo, In Progress, Completed), a priority (Low, Medium, High), an assignee and a due date. A dashboard summarises everything they can see, and a My Tasks page lists the work assigned to them across all projects.

**Who it's for.** Small teams that need a shared, permission-aware task board without the weight of a full enterprise tool.

**Key features**

- Email/password accounts with short-lived JWT access tokens.
- Projects with an owner and members. Only the owner edits or deletes the project and manages members.
- Tasks with creator, assignee, priority, status and due date. Completing a task requires an assignee, a title and a description, and every unmet condition is reported at once.
- Search (title and description), status and priority filters, sorting, and pagination, all kept in the URL.
- Dashboard: total/active projects, total/completed/pending tasks, recent projects and tasks.
- Centralised PBAC: one `authorize()` entry point, one policy per action, fail-closed by default.
- Consistent JSON envelope for every response; no stack traces or SQL ever reach the client.
- Responsive, accessible UI (keyboard focus, labelled controls, colour-independent status badges, 40px tap targets; axe-core reported no serious or critical issues on the main pages).

### Screenshots

Captured from the production build (nginx) with obviously fake demo data created by [`scripts/seed_demo_data.py`](scripts/seed_demo_data.py).

| Dashboard | Project details (owner view) |
| --- | --- |
| ![Dashboard with five statistics and recent projects and tasks](docs/screenshots/dashboard.png) | ![Project page with status summary, filtered task table and members](docs/screenshots/project-details-owner.png) |

| Task details | My Tasks |
| --- | --- |
| ![Task page with status control, details and an overdue due date](docs/screenshots/task-details.png) | ![My Tasks with the Assigned to me / All my projects switch, filters and sorting](docs/screenshots/my-tasks.png) |

| Projects | Sign in | Register (validation) |
| --- | --- | --- |
| ![Project cards](docs/screenshots/projects.png) | ![Sign-in page](docs/screenshots/login.png) | ![Registration form showing validation messages](docs/screenshots/register.png) |

| Swagger UI | Dashboard (390px) | Project details (390px) |
| --- | --- | --- |
| ![Interactive API documentation](docs/screenshots/swagger-ui.png) | ![Dashboard on a phone](docs/screenshots/mobile-dashboard.png) | ![Project page on a phone](docs/screenshots/mobile-project-details.png) |

---

## 2. Technology choices

| Technology | Why |
| --- | --- |
| **Python + FastAPI** | Type-hinted request/response models with automatic validation and OpenAPI docs, and a clean dependency-injection system for sessions and the current user. |
| **SQLAlchemy 2.0** | Typed ORM models (`Mapped[...]`) plus a composable query builder for the filter/search/pagination code, without hand-written SQL. |
| **Alembic** | Versioned, reviewable schema migrations; the app never calls `create_all` at startup. |
| **PostgreSQL 16** | Reliable relational database with real foreign keys, `ON DELETE` rules and CHECK constraints that the data model relies on. |
| **JWT + bcrypt** | Stateless access tokens that any API instance can verify; bcrypt is a slow, salted password hash designed for passwords. |
| **React + Vite** | Component model for a stateful single-page app; Vite gives fast dev reloads and an optimised production build. |
| **Tailwind CSS** | Consistent spacing, colour and responsive styling without a separate CSS architecture. |
| **Axios** | One configured HTTP client with interceptors for the bearer token and expired sessions. |
| **React Router** | Nested, protected routes and URL query state (filters and pages survive refresh and Back). |
| **Docker / Compose + nginx** | One command starts the database, API and web app with health-gated ordering; nginx serves the static build and proxies `/api` so the browser sees one origin. |
| **pytest** | Fast unit and API tests with FastAPI's `TestClient` against an isolated database. |
| **Vitest + React Testing Library** | Tests the UI the way a user interacts with it (roles, labels), with the API layer mocked. |
| **GitHub Actions** | Runs every test suite, builds the images and runs an end-to-end smoke test on each push. |

---

## 3. Architecture overview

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

The browser only ever talks to `http://localhost:3000`. nginx serves the built single-page app and forwards `/api/*` unchanged to the backend, whose routes all live under `/api`. Because it is one origin, no CORS is involved under Docker. CORS remains configured for running the Vite dev server (port 5173) against the API directly.

### Backend layering

```
HTTP request
  -> routers/        thin: parse + validate input (Pydantic), call one service function, wrap the result
  -> services/       business logic and transactions: load (404) -> authorize() -> act -> commit
  -> authorization/  the ONLY place that decides permissions (policies) or compares owners/members
  -> models/         SQLAlchemy models; database/ provides the engine, sessions and get_db
```

- **Dependencies** (`app/core/dependencies.py`, `app/database/connection.py`): `get_db` yields a session per request and always closes it; `get_current_user` reads the `Authorization: Bearer` header, verifies the JWT and loads the user, or raises 401.
- **Error handling** (`app/core/exceptions.py`): an `AppException` hierarchy (400/401/403/404/409/422) and global handlers for validation errors (a clean `[{field, message}]` list), HTTP errors, SQLAlchemy errors (logged; a generic 500, or a generic 409 for integrity errors) and any unexpected exception (logged with traceback; a generic 500). Responses never contain stack traces, SQL or internal details.
- **Response envelope** (`app/schemas/common.py`): success `{"success": true, "message", "data"}`, error `{"success": false, "message", "errors"}`.
- **Logging** (`app/core/logging.py`): a middleware logs method, path, status and duration for every request (never query strings, bodies, passwords or tokens); authorization denials are logged at INFO with user, action and resource id.
- **Datetimes** (`app/schemas/base.py`): every schema inherits `APIModel`, which normalises datetimes to UTC, so every timestamp is serialised with an explicit offset (`...Z`) whatever the database returns.

### Frontend architecture

| Folder | Role |
| --- | --- |
| `pages/` | One component per route: Login, Register, Dashboard, Projects, ProjectDetails, TaskDetails, MyTasks, NotFound. |
| `components/` | Shared UI kit (`ui/`: Button, form fields, Modal, ConfirmDialog, Pagination, badges, states), task list pieces (`tasks/`), project pieces (`projects/`), route guards (`routing/`), `ErrorBoundary`. |
| `layouts/` | `AppLayout` (navbar, sidebar, mobile drawer) and `AuthLayout`. |
| `context/` | `AuthProvider` (user, token, session state) and `ToastProvider`. |
| `services/` | Thin Axios wrappers per resource (`authService`, `projectService`, `taskService`, `dashboardService`). |
| `hooks/` | `useApiResource` (loading/error/data with request cancellation), `useTaskListQuery` (URL-synced filters), `useAuth`, `useForm`, `useDebouncedValue`, ... |
| `utils/` | Validators mirroring the backend rules, `getApiError`, date helpers, permission hints. |

- **Routing:** `/login` and `/register` are public-only; everything else sits behind `ProtectedRoute` inside `AppLayout`. Route protection is a UX convenience; the backend authorizes every request.
- **Errors:** `getApiError` turns any Axios error into `{message, fieldErrors, status}`; forms show field errors, actions show the server's message in a toast or alert, pages show "not found or no access" for 403/404, and a top-level `ErrorBoundary` catches rendering bugs.
- **Data loading:** `useApiResource` aborts the previous request and ignores out-of-order responses, so fast filter changes never show stale results.

### Authentication workflow

1. **Register** `POST /api/auth/register` stores a bcrypt hash (passwords over 72 bytes are rejected, not truncated).
2. **Login** `POST /api/auth/login` returns an access token: an HS256 JWT with `sub` (user id), `iat` and `exp` (default 30 minutes, `ACCESS_TOKEN_EXPIRE_MINUTES`).
3. The SPA stores the token in `localStorage` and the Axios interceptor sends `Authorization: Bearer <token>` on every request. On start-up it validates a stored token with `GET /api/auth/me`.
4. **Expiry:** an expired or invalid token gets a 401 from any protected endpoint. The interceptor clears it and the app redirects to `/login` with "Your session has expired, please sign in again", then returns the user to the page they were on after signing in.
5. **Logout** `POST /api/auth/logout` is stateless: the server keeps no session list, so logging out means the client discards the token. A token that was already issued stays valid until it expires; that is why tokens are short-lived.

> **Trade-off:** keeping the token in `localStorage` means any script running in the page (for example through an XSS bug) could read it, which an HttpOnly cookie would prevent. It was chosen for simplicity (no CSRF handling, a plain `Authorization` header) and is mitigated by short token lifetimes and React's default output escaping.

### Authorization workflow (one request)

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

More detail and request flows: [docs/architecture.md](docs/architecture.md).

---

## 4. Database schema

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : "owns"
    USERS ||--o{ PROJECT_MEMBERS : "belongs to projects via"
    PROJECTS ||--o{ PROJECT_MEMBERS : "has members"
    PROJECTS ||--o{ TASKS : "contains"
    USERS ||--o{ TASKS : "creates"
    USERS |o--o{ TASKS : "is assigned"

    USERS {
        uuid id PK
        string name
        string email UK "stored lowercase"
        string password_hash "bcrypt"
        timestamptz created_at
        timestamptz updated_at
    }
    PROJECTS {
        uuid id PK
        string name
        text description "nullable"
        uuid owner_id FK "users.id ON DELETE RESTRICT"
        timestamptz created_at
        timestamptz updated_at
    }
    PROJECT_MEMBERS {
        uuid id PK
        uuid project_id FK "projects.id ON DELETE CASCADE"
        uuid user_id FK "users.id ON DELETE CASCADE"
        timestamptz joined_at
    }
    TASKS {
        uuid id PK
        uuid project_id FK "projects.id ON DELETE CASCADE"
        string title
        text description "nullable"
        uuid created_by FK "users.id ON DELETE RESTRICT"
        uuid assignee_id FK "users.id ON DELETE SET NULL, nullable"
        string priority "Low | Medium | High (CHECK)"
        string status "Todo | In Progress | Completed (CHECK)"
        timestamptz due_date "nullable"
        timestamptz created_at
        timestamptz updated_at
    }
```

All tables use UUID primary keys and timezone-aware timestamps. The schema is created by one Alembic migration (`backend/alembic/versions/0001_create_core_tables.py`) with deterministic constraint names.

| Table | Purpose and constraints | Indexes | Delete behaviour and why |
| --- | --- | --- | --- |
| `users` | Accounts. `email` is unique and normalised to lowercase, so `Ada@x.com` and `ada@x.com` are the same account. | unique `ix_users_email` (login lookups) | Deleting a user is restricted while they own projects or created tasks (`RESTRICT`), so history is never silently lost. |
| `projects` | A project and its owner. | `ix_projects_owner_id` | Owner FK is `RESTRICT`; deleting a project cascades to its members and tasks (requirement). |
| `project_members` | Who belongs to which project. `UNIQUE (project_id, user_id)` makes duplicate membership impossible even under concurrent requests (the API answers 409). | `ix_project_members_project_id`, `ix_project_members_user_id`, plus the unique constraint | `CASCADE` from both sides: deleting a project or a user removes the membership rows. |
| `tasks` | Work items. `priority` and `status` are stored as their display strings with CHECK constraints, which keeps the schema portable (no native PG enum types). | `ix_tasks_project_id`, `ix_tasks_assignee_id`, `ix_tasks_status`, `ix_tasks_priority` (the list filters) | Project `CASCADE`; creator `RESTRICT`; assignee `SET NULL` so deleting an assignee keeps the task, unassigned. |

**Why a separate `project_members` table?** Users and projects are many-to-many: a user is in many projects and a project has many users. A join table is the relational way to model that, gives each membership its own `joined_at`, lets the database enforce uniqueness, and makes "projects I can see" a single indexed query (`accessible_project_ids_query`). The owner is stored on `projects.owner_id` **and** inserted as a member, so every visibility check is a plain membership check.

---

## 5. Policy-based access control (PBAC)

**Why PBAC rather than RBAC.** Role-based access asks "what role does this user have?" (admin, editor, viewer). Almost every rule here depends instead on the user's **relationship to a specific resource** and on the **resource's state**: "update this task" depends on being its creator or assignee; "delete this task" depends on owning *its project* **and** the task still being Todo; "complete this task" depends on the task's own data. Modelling that with roles would need a role per project per user and still could not express state. PBAC expresses each rule as a small function of `(user, resource, context)`, keeps them all in one reviewable table, and makes each one testable on its own.

**How `authorize()` works** (`backend/app/authorization/policy_engine.py`):

1. A missing user is denied.
2. The action string is parsed into the `Action` enum; unknown actions are denied.
3. The policy registered for the action is looked up in the registry (`registry.py`); no policy means denied. There is no per-action `if/else` in the engine.
4. The resource must be the type the policy declares (`Project` or `Task`); `None` or the wrong type is denied.
5. The policy returns a `Decision`. Allowed: `authorize()` returns and the service continues. Denied: the denial is logged and an exception is raised (403, or 422 for business rules).

Every path fails closed. `evaluate()` runs the same steps and returns the `Decision` without raising.

| Action | Resource | Rule | Failure |
| --- | --- | --- | --- |
| `project:view` | Project | User has a membership row in the project | 403 |
| `project:update` | Project | User is the project owner | 403 |
| `project:delete` | Project | User is the project owner | 403 |
| `project:manage_members` | Project | User is the project owner | 403 |
| `task:create` | Project | User is a member of the project | 403 |
| `task:view` | Task | User is a member of the task's project (delegates to `project:view`) | 403 |
| `task:update` | Task | User is a project member **and** the task's creator **or** its assignee | 403 |
| `task:delete` | Task | User owns the task's project **and** the task is in Todo | 403 |
| `task:complete` | Task | After the proposed change, the task has an assignee, a non-blank title and a non-blank description | 422 |

**The seven mandatory policies and where they live**

1. **project:view** (member): `can_view_project` in `authorization/project_policies.py`, using `is_project_member` (`helpers.py`); deliberately no special case for the owner, who is a member like everyone else.
2. **project:update** (owner): `can_update_project` (`project_policies.py`), via `is_project_owner`.
3. **project:delete** (owner): `can_delete_project` (`project_policies.py`).
4. **task:create** (project member): `can_create_task` in `authorization/task_policies.py`; its resource is the *project*.
5. **task:update** (creator or assignee): `can_update_task` (`task_policies.py`). Project membership alone is not enough, and neither is project ownership; membership is still required, so a creator removed from the project loses edit access.
6. **task:delete** (Todo and project owner): `can_delete_task` (`task_policies.py`); both conditions are required, each with its own denial message.
7. **task:complete** (assignee and required fields): `can_complete_task` (`task_policies.py`). It judges the task *as it would be after the change*: values passed in `context` (assignee, title, description) override stored ones. It returns every unmet condition, raised as `TaskCompletionNotAllowed` (422). The task service runs it whenever the resulting status is Completed, including edits to an already-completed task.

**Denials.** `AuthorizationDenied` (403) carries a safe reason as the message, for example `{"success": false, "message": "Only the project owner can delete tasks", "errors": {"action": "task:delete"}}`. Completion failures are 422 and list every condition: `{"message": "Task cannot be marked as Completed", "errors": [{"field": "assignee_id", "message": "Task must have an assignee"}, ...]}`. Both extend the core exceptions, so the global handlers render the standard envelope. Missing resources are 404 **before** authorization runs.

**Keeping authorization centralised.** `backend/app/tests/test_architecture.py` scans `app/routers` and `app/services` and fails the build if they compare `owner_id` / `created_by` / `assignee_id`, query `ProjectMember`, call the membership helpers, or raise `ForbiddenError` / `AuthorizationDenied` themselves. The guard has its own tests proving it catches each pattern. Membership *persistence* (adding/removing rows) lives in `authorization/membership_store.py`, so services need no exemptions; there are none in the codebase. Assignee validation (`ensure_assignee_is_member`, 422) and the "assigned to" list filter also live in the authorization package.

Full design notes: [docs/pbac.md](docs/pbac.md).

---

## 6. Getting started with Docker

**Prerequisites:** Docker with Compose v2 (Docker Desktop on Windows or macOS, or Docker Engine on Linux) and Git. Python 3.10+ only if you want to run the smoke test.

```bash
git clone https://github.com/Ayush001Sharma/Project-management-platform.git
```

```bash
cd Project-management-platform
```

Optional: copy `.env.example` to `.env` to change ports or secrets. Every setting has a development default, so this step is not required.

```bash
docker compose up --build
```

The first build downloads the base images and dependencies; later starts are quick. Startup is health-gated: Postgres becomes healthy, then the backend waits for it, runs `alembic upgrade head` and becomes healthy, then the frontend starts.

| URL | What |
| --- | --- |
| <http://localhost:3000> | Web app (nginx) |
| <http://localhost:8000/docs> | Swagger UI (interactive API docs) |
| <http://localhost:8000/redoc> | ReDoc |
| <http://localhost:8000/health> | Health check |
| `localhost:5433` | PostgreSQL (user `pmp_user`, password `pmp_password`, database `pmp_db`) |

**Optional demo data and smoke test** (in a second terminal, with the stack running):

```bash
python scripts/seed_demo_data.py
```

```bash
python scripts/smoke_test.py
```

The seeder creates four demo users (sign in as `alex.demo@example.com` / `DemoPass123`), three projects and twelve tasks. The smoke test runs a 58-step end-to-end scenario against the running stack and exits non-zero on any failure.

**Stop and clean up**

```bash
docker compose down
```

```bash
docker compose down -v
```

The first keeps the database volume; the second also deletes it (all data).

**Windows notes**

- Shell scripts must keep LF line endings or the container fails to start. `.gitattributes` forces LF on checkout and the backend Dockerfile also strips CRs from `entrypoint.sh` defensively.
- Ports used on the host: 3000 (web), 8000 (API), 5433 (Postgres). Change them with `FRONTEND_PORT`, `BACKEND_PORT` and `DB_PORT` in `.env`.
- **Verification status:** the full Docker stack is built, started and smoke-tested in CI on Linux (GitHub Actions). It has **not yet been tested on Windows Docker Desktop**.

**Troubleshooting**

| Symptom | Fix |
| --- | --- |
| `port is already allocated` | Another program uses 3000, 8000 or 5433: set `FRONTEND_PORT`, `BACKEND_PORT` or `DB_PORT` in `.env`. |
| Backend exits with `password authentication failed` after changing `POSTGRES_*` | The volume was initialised with the old credentials: `docker compose down -v`, then start again. |
| Backend exits with "Refusing to start: ENVIRONMENT=production requires SECRET_KEY..." | Set a real `SECRET_KEY` (32+ characters) or use `ENVIRONMENT=development`. |
| Stale data or a broken schema during development | `docker compose down -v` resets the database. |
| Inspect a service | `docker compose logs backend` (or `db`, `frontend`), `docker compose ps`. |

---

## 7. Local development without Docker

**Backend** (Python 3.13 is what CI and the image use):

```bash
docker compose up -d db
```

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -c constraints.txt   # exact, locked versions
cp .env.example .env             # points at the compose Postgres on localhost:5433
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Windows PowerShell equivalent (only the activation and copy lines differ):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt -c constraints.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

If PowerShell refuses to run `Activate.ps1`, allow local scripts for this session first: `Set-ExecutionPolicy -Scope Process RemoteSigned`.

**Frontend** (Node 22):

```bash
cd frontend
npm ci
cp .env.example .env             # VITE_API_BASE_URL=http://localhost:8000/api
npm run dev                      # http://localhost:5173
```

In PowerShell, replace the `cp` line with `Copy-Item .env.example .env`.

The backend's default `CORS_ALLOWED_ORIGINS` already allows `http://localhost:5173`.

---

## 8. Environment variables

Docker Compose reads them from a root `.env` (all optional; documented in [`.env.example`](.env.example)). Running without Docker, the backend reads `backend/.env` and the frontend reads `frontend/.env`.

| Variable | Used by | Purpose | Default | Required? |
| --- | --- | --- | --- | --- |
| `FRONTEND_PORT` | compose | Host port of the web app | `3000` | no |
| `BACKEND_PORT` | compose | Host port of the API | `8000` | no |
| `DB_PORT` | compose | Host port of Postgres | `5433` | no |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | compose (db + backend URL) | Database credentials and name | `pmp_user` / `pmp_password` / `pmp_db` | no (change for production) |
| `DATABASE_URL` | backend | SQLAlchemy URL (built by compose from the three above) | `postgresql+psycopg2://pmp_user:pmp_password@localhost:5433/pmp_db` | no |
| `ENVIRONMENT` | backend | `development` or `production` | `development` | no |
| `SECRET_KEY` | backend | Signs JWTs | `dev-only-insecure-secret-key-change-me` | **yes in production** |
| `JWT_ALGORITHM` | backend | JWT algorithm | `HS256` | no |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | backend | Token lifetime | `30` | no |
| `BCRYPT_ROUNDS` | backend | bcrypt cost factor (4 to 15) | `12` | no |
| `LOG_LEVEL` | backend | `DEBUG`, `INFO`, `WARNING`, `ERROR` | compose: `INFO`; app: `DEBUG` in development, otherwise `INFO` | no |
| `CORS_ALLOWED_ORIGINS` | backend | Comma-separated browser origins | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000` | no |
| `DB_WAIT_TIMEOUT` | backend entrypoint | Seconds to wait for the database | `60` | no |
| `APP_NAME` | backend | API title | `Project Management Platform` | no |
| `VITE_API_BASE_URL` | frontend build | API base URL seen by the browser | Docker: `/api`; local dev: `http://localhost:8000/api` | no |
| `TEST_DATABASE_URL` | backend tests | Run the suite against this database (wiped) instead of SQLite | unset (SQLite in memory) | no |
| `FRONTEND_URL` / `BACKEND_URL` / `SMOKE_TIMEOUT` | smoke test | Targets and readiness timeout | `http://localhost:3000` / `http://localhost:8000` / `120` | no |

**Production secret rule.** With `ENVIRONMENT=production`, the backend (and its migrations) **refuse to start** unless `SECRET_KEY` is set to a unique value of at least 32 characters that is not the development default or a known placeholder. The error never prints the value. Generate one with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

---

## 9. API documentation

- **Swagger UI:** <http://localhost:8000/docs> (use **Authorize** with the token from `POST /api/auth/login`).
- **ReDoc:** <http://localhost:8000/redoc>
- **OpenAPI file:** [`docs/openapi.json`](docs/openapi.json), regenerated by `python scripts/export_openapi.py` (run with the backend dependencies installed; `--check` verifies it is current).
- **Postman:** [`docs/postman/project-management-platform.postman_collection.json`](docs/postman/project-management-platform.postman_collection.json) and its environment file, generated by `python scripts/generate_postman.py`. Run the folders in order: Register creates a unique user, Login stores the token, Create requests store the ids. It runs cleanly with newman (`npx newman run <collection> -e <environment>`).

| Method | Path | Purpose | Success | Policy |
| --- | --- | --- | --- | --- |
| POST | `/api/auth/register` | Create an account | 201 | public |
| POST | `/api/auth/login` | Get an access token | 200 | public |
| POST | `/api/auth/logout` | Stateless logout | 200 | authenticated |
| GET | `/api/auth/me` | Current user | 200 | authenticated |
| GET | `/api/projects` | My projects (with member/task counts) | 200 | membership-scoped |
| POST | `/api/projects` | Create a project (creator becomes owner and member) | 201 | authenticated |
| GET | `/api/projects/{id}` | Details, members, task summary | 200 | `project:view` |
| PUT | `/api/projects/{id}` | Replace name/description | 200 | `project:update` |
| DELETE | `/api/projects/{id}` | Delete (cascades) | 200 | `project:delete` |
| GET | `/api/projects/{id}/members` | List members (owner flagged) | 200 | `project:view` |
| POST | `/api/projects/{id}/members` | Add by `email` or `user_id` | 201 | `project:manage_members` |
| DELETE | `/api/projects/{id}/members/{user_id}` | Remove (their tasks become unassigned) | 200 | `project:manage_members` |
| POST | `/api/projects/{id}/tasks` | Create a task (starts in Todo) | 201 | `task:create` |
| GET | `/api/projects/{id}/tasks` | List the project's tasks | 200 | `project:view` |
| GET | `/api/tasks` | List/search/filter tasks in my projects | 200 | membership-scoped (`project:view` if `project_id` is given) |
| GET | `/api/tasks/{id}` | Task details | 200 | `task:view` |
| PUT | `/api/tasks/{id}` | Replace all editable fields | 200 | `task:update` (+ `task:complete`) |
| PATCH | `/api/tasks/{id}` | Change only the fields sent | 200 | `task:update` (+ `task:complete`) |
| DELETE | `/api/tasks/{id}` | Delete | 200 | `task:delete` |
| GET | `/api/dashboard/stats` | Statistics and recent items | 200 | membership-scoped |
| GET | `/health` | Liveness | 200 | public |

**Envelope.** Success: `{"success": true, "message": "...", "data": ...}`. Error: `{"success": false, "message": "...", "errors": ...}` where `errors` is a list of `{field, message}` for validation and completion failures, `{"action": ...}` for 403s, or `null`.

**Status codes.** 200 OK, 201 Created, 400 (removing the project owner), 401 (missing/invalid/expired token, with `WWW-Authenticate: Bearer`), 403 (denied by a policy), 404 (not found), 405, 409 (duplicate email or membership, or another integrity conflict), 422 (validation, assignee not a member, completion rules), 500 (generic, details only in the logs).

**List parameters** (`GET /api/tasks`, `GET /api/projects/{id}/tasks`):

| Parameter | Values | Notes |
| --- | --- | --- |
| `search` | text | Case-insensitive substring of title or description; `%`, `_` and `!` match literally |
| `status` | `Todo`, `In Progress`, `Completed` | Invalid values: 422 listing the allowed ones |
| `priority` | `Low`, `Medium`, `High` | |
| `project_id` | UUID | `/api/tasks` only; 404 if missing, 403 if not a member |
| `assigned_to_me` | `true`/`false` | My Tasks |
| `assignee_id` | UUID | |
| `sort_by` | `created_at` (default), `due_date`, `priority` | Ties broken by id; tasks without a due date sort last |
| `order` | `desc` (default), `asc` | |
| `page` | integer >= 1 (default 1) | A page past the end returns no items with correct totals |
| `limit` | 1 to 100 (default 10) | |

Filters combine with AND, and results are always limited to projects the user is a member of. Response: `{"items": [...], "page", "limit", "total", "total_pages"}`.

---

## 10. Testing

**Backend** (pytest + `TestClient`, in-memory SQLite by default):

```bash
cd backend
python -m pytest
```

Against PostgreSQL with the schema built by the Alembic migrations (this database is wiped). The compose Postgres only creates `pmp_db`, so create the test database once (with `docker compose up -d db` running):

```bash
docker compose exec db createdb -U pmp_user pmp_test
```

Then, from `backend/`:

```bash
TEST_DATABASE_URL=postgresql+psycopg2://pmp_user:pmp_password@localhost:5433/pmp_test python -m pytest
```

Windows PowerShell:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg2://pmp_user:pmp_password@localhost:5433/pmp_test"
python -m pytest
Remove-Item Env:TEST_DATABASE_URL
```

**Frontend** (Vitest + React Testing Library + jsdom):

```bash
cd frontend
npm run lint
npm test
npm run build
```

**End to end** against a running stack: `python scripts/smoke_test.py` (see [section 6](#6-getting-started-with-docker)).

**CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml), on every push and pull request): installs the locked backend dependencies and verifies them (`scripts/check_backend_lock.py`, `pip check`); backend tests on SQLite and on a `postgres:16` service; frontend lint, tests and build; then `docker compose build`, `docker compose up -d --wait`, the smoke test, logs on failure, and teardown. A weekly (and on-demand) job also runs the backend tests with the **latest, unlocked** dependencies as an early warning for upstream breakage.

**Dependencies are fully locked.** `backend/requirements.txt` lists the direct dependencies; `backend/constraints.txt` pins every transitive package to an exact version, and CI, the Docker image and the local setup install with `-c constraints.txt`. This was added after an unpinned transitive release (`opentelemetry-api` 1.46.0) broke every request; see the [incident write-up](docs/review-guide.md#11-incident-ci-failure-from-a-transitive-dependency).

**What is covered** (counts from running the suites for this README):

| Suite | Result | Highlights |
| --- | --- | --- |
| Backend, SQLite | **379 passed, 1 skipped** | Every PBAC policy with allow **and** deny cases (78 authorization tests), the architecture guard (18), auth, error handling and logging (43), app wiring regression tests (6), projects (36), members (28), tasks (72), search/filter/sort/pagination (48), dashboard (7), models and constraints (10), UTC datetimes and N+1 query checks (7), production settings validation (24), database wait (2); the skipped test is PostgreSQL-only |
| Backend, PostgreSQL (Alembic schema) | **380 passed** | The same suite on the real database engine, plus a concurrency test (assigning a task while its assignee is removed) that needs real row locks |
| Frontend | **146 passed** (17 files) | Validators, API error mapping, 401 handling, route guards, login/register, dashboard, projects, project details (owner vs member controls, debounced search, URL state, stale responses), task details (permission-aware controls, every completion condition listed), My Tasks, shared task list, modal focus, error boundary |
| Smoke test | **58 steps passed** | Run locally against nginx + backend + PostgreSQL, and in CI against the full Docker stack |
| Postman collection (newman) | **23 requests, 42 assertions, 0 failures** | Against a backend on PostgreSQL |

---

## 11. Assumptions and decisions

**From the requirements**

- The project owner is automatically added as a member when the project is created.
- Only the owner can add or remove members; the owner cannot be removed (400).
- A task assignee must be a member of the task's project (422 "Assignee must be a member of the project"). An unknown user id gets the same answer.
- Removing a member sets their tasks' assignee to null in that project only; their tasks in other projects are untouched.
- Deleting a project deletes its members and tasks (database `ON DELETE CASCADE`).
- **Required task information** to mark a task Completed: an assignee, a non-blank title and a non-blank description (whitespace-only counts as blank).
- **Active project:** a project with at least one task whose status is not Completed (a project with no tasks, or only Completed tasks, is not active). **Pending task:** status is not Completed.
- Task status: Todo, In Progress, Completed. Priority: Low, Medium, High.

**Made during the build**

- New tasks always start in Todo (a status sent on create is ignored) with the current user as creator; any status may move to any other.
- Past due dates are allowed (e.g. recording work that is already late); overdue tasks are highlighted in the UI.
- **PUT** replaces every editable field (omitted nullable fields must be sent as `null`); **PATCH** changes only the fields sent, and an explicit `null` clears `description`, `assignee_id` or `due_date`. Projects only have PUT.
- Completion is checked against the task as it would be after the change, so one PATCH can set the assignee, the description and `Completed` together; editing an already-completed task so that it breaks the rules is rejected.
- Non-members get **403** for a project or task that exists (missing resources are 404, checked first). The UI shows the same "not found or you don't have access" page for both.
- A blank description is stored as `null`.
- `task:update` follows the requirement literally: only the creator or assignee may edit a task, so the project owner cannot edit tasks created and assigned by others (the owner can still delete Todo tasks).
- `task:update` also requires project membership, so a creator who has been removed from a project can no longer update (or read back) their task.
- Logout is client-side: the token is discarded; the server keeps no session state.
- Emails are case-insensitive (stored lowercase); names are trimmed.
- All timestamps are stored and returned in UTC; the browser shows them in the user's time zone.

---

## 12. Trade-offs and known limitations

- **Tokens in localStorage, no server-side revocation.** XSS could read the token, and a token stays valid until it expires even after logout. Mitigated by 30-minute tokens and React's escaping.
- **No refresh tokens.** When the access token expires the user signs in again.
- **Owner cannot edit others' tasks.** Spec-literal `task:update`; a real product would likely let owners edit everything in their project.
- **The architecture guard is regex-based.** It catches the common patterns, not deliberately disguised logic. A legitimate exception would need an explicit `# authz-allow: <reason>` comment (none exist).
- **SQLite for the fast test run.** The suite runs on SQLite locally for speed and on PostgreSQL in CI (both pass); some behaviour can differ between engines, e.g. SQLite's case-insensitive search only folds ASCII letters, while PostgreSQL handles accented characters.
- **Generic 409 for integrity errors.** Any `IntegrityError` that reaches the global handler becomes 409 "The request conflicts with existing data". Expected conflicts (duplicate email or membership) are detected explicitly first with clearer messages.
- **403 reveals existence.** A non-member can tell a project id exists (403 vs 404), as the HTTP mapping requires.
- **Docker setup is single-node and development-oriented.** Postgres credentials have development defaults and the API port is published for `/docs`; there is no TLS, backup or replica setup. nginx proxies `/api` so the browser needs no CORS; the frontend container serves a production build, so there is no hot reload under Docker (use the local dev setup for that).
- **Windows Docker Desktop not yet verified.** Docker is verified in CI on Linux only.
- **Bonus items from the brief.** Implemented: CI/CD with GitHub Actions (tests, image build, end-to-end smoke test; there is no deployment step) and API tests against a real database (the backend suite also runs on PostgreSQL with the Alembic schema, in CI and locally). **Not implemented:** refresh tokens, email notifications, an activity timeline, file attachments, Redis caching, background jobs, WebSockets, configurable PBAC policies (JSON/YAML; the policies are Python functions in a registry), audit logging (authorization denials are written to the application log, which is not an audit trail), and drag-and-drop status changes (status changes use a dropdown).
- **Other gaps:** no token revocation, no rate limiting or account lockout on login/registration, and no browser end-to-end tests in CI (Playwright was used locally during development, not in CI).

**What would come next:** refresh tokens with rotation (or HttpOnly cookies with CSRF protection), configurable PBAC policies stored as data, an activity timeline per project, Playwright end-to-end tests in CI, and a production compose profile (secrets, TLS, backups).

---

## 13. Project structure and Git workflow

```
.
├── backend/
│   ├── alembic/                  # migration environment + versions/0001_create_core_tables.py
│   ├── app/
│   │   ├── authorization/        # PBAC: actions, registry, policy_engine, project/task policies,
│   │   │                         #   errors, helpers, membership_store, validators
│   │   ├── core/                 # config, security (bcrypt/JWT), dependencies, exceptions, logging
│   │   ├── database/             # declarative base, engine/session/get_db, wait_for_db
│   │   ├── models/               # User, Project, ProjectMember, Task, enums
│   │   ├── routers/              # auth, projects, project_members, project_tasks, tasks, dashboard
│   │   ├── schemas/              # Pydantic request/response models (APIModel base, envelope)
│   │   ├── services/             # auth, project, task, dashboard business logic
│   │   ├── tests/                # pytest suite (380 tests)
│   │   └── main.py               # app factory: middleware, handlers, routers, /health
│   ├── Dockerfile, entrypoint.sh, requirements.txt, constraints.txt, alembic.ini, .env.example
├── frontend/
│   ├── src/
│   │   ├── components/           # ui/ kit, tasks/, projects/, routing/, ErrorBoundary, ...
│   │   ├── context/              # AuthProvider, ToastProvider
│   │   ├── hooks/                # useApiResource, useTaskListQuery, useAuth, useForm, ...
│   │   ├── layouts/              # AppLayout, AuthLayout
│   │   ├── pages/                # one component per route (+ tests)
│   │   ├── services/             # Axios client and API wrappers
│   │   ├── test/                 # test helpers and fixtures
│   │   └── utils/                # validators, errors, dates, permissions, ...
│   ├── Dockerfile, nginx.conf, package.json, package-lock.json, .env.example
├── docs/                         # architecture, pbac, review guide, openapi.json, postman/, screenshots/
├── scripts/                      # smoke_test.py, seed_demo_data.py, export_openapi.py, generate_postman.py,
│                                 #   check_backend_lock.py
├── .github/workflows/ci.yml
├── docker-compose.yml, .env.example, CLAUDE.md
```

**Git workflow.** Work happened on a feature branch that was merged into `main` through a pull request; review fixes arrive the same way. The history is not fully phased: the backend foundation (models, migration, auth, the PBAC package and the project/member endpoints, 82 files) landed in one large commit, `efbe0de`, whose message ("Support running tests against PostgreSQL") describes only part of it. From the task API onwards (tasks, search, dashboard, every frontend phase, containerisation, CI, documentation) the work is in focused commits (about 50 in total) with descriptive messages, and bugs found during browser verification were fixed in their own commits that explain the cause. History has not been rewritten.
