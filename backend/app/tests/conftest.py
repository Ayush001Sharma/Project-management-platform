"""Test fixtures.

By default tests run against an isolated in-memory SQLite database (foreign
keys enabled via PRAGMA), with the schema created from the model metadata *for
tests only*; the application itself never calls create_all.

Set TEST_DATABASE_URL to a PostgreSQL URL to run the suite against Postgres
instead. The schema is then built by the Alembic migrations (downgrade to base,
upgrade to head, once per session) and every table is truncated after each test.
That database is wiped, so never point it at real data.
"""

import os
import uuid
from collections.abc import Generator
from pathlib import Path
from types import SimpleNamespace

# Cheap bcrypt cost for tests. Must be set before the settings are first read.
os.environ.setdefault("BCRYPT_ROUNDS", "4")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event, text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import models  # noqa: E402, F401  (registers all tables on Base.metadata)
from app.database.base import Base  # noqa: E402
from app.database.connection import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Project, ProjectMember, Task, User  # noqa: E402

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")
USING_SQLITE = TEST_DATABASE_URL.startswith("sqlite")
BACKEND_DIR = Path(__file__).resolve().parents[2]


def _sqlite_engine() -> Engine:
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


@pytest.fixture(scope="session")
def migrated_engine() -> Generator[Engine, None, None]:
    """Non-SQLite test database with the schema built by Alembic (once per session)."""
    engine = create_engine(TEST_DATABASE_URL)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
        command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture()
def engine(request) -> Generator[Engine, None, None]:
    if USING_SQLITE:
        engine = _sqlite_engine()
        Base.metadata.create_all(engine)
        yield engine
        Base.metadata.drop_all(engine)
        engine.dispose()
        return

    engine = request.getfixturevalue("migrated_engine")
    yield engine
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} CASCADE"))


@pytest.fixture()
def session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def db(session_factory: sessionmaker) -> Generator[Session, None, None]:
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def _make_client(session_factory: sessionmaker, *, raise_server_exceptions: bool):
    def override_get_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app, raise_server_exceptions=raise_server_exceptions) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def client(session_factory: sessionmaker) -> Generator[TestClient, None, None]:
    """TestClient wired to the isolated test database (a fresh session per request).

    raise_server_exceptions=True: any exception that escapes the app (a bug, or a
    broken dependency in a layer outside our handlers) fails the test WITH its real
    traceback instead of turning into an opaque 500. Use `client_500` to test the
    generic 500 envelope on purpose.
    """
    yield from _make_client(session_factory, raise_server_exceptions=True)


@pytest.fixture()
def client_500(session_factory: sessionmaker) -> Generator[TestClient, None, None]:
    """Like `client`, but returns the 500 envelope as a real HTTP client would see it."""
    yield from _make_client(session_factory, raise_server_exceptions=False)


@pytest.fixture()
def api_user(client: TestClient):
    """Register + log in a real user through the API.

    Returns a namespace with id, name, email and auth `headers`.
    """
    counter = {"n": 0}

    def _make(name: str | None = None) -> SimpleNamespace:
        counter["n"] += 1
        n = counter["n"]
        name = name or f"Api User {n}"
        email = f"api.user{n}@example.com"
        password = "password123"
        registered = client.post(
            "/api/auth/register", json={"name": name, "email": email, "password": password}
        )
        assert registered.status_code == 201, registered.text
        login = client.post("/api/auth/login", json={"email": email, "password": password})
        assert login.status_code == 200, login.text
        token = login.json()["data"]["access_token"]
        return SimpleNamespace(
            id=uuid.UUID(registered.json()["data"]["id"]),
            name=name,
            email=email,
            headers={"Authorization": f"Bearer {token}"},
        )

    return _make


@pytest.fixture()
def make_user(db: Session):
    counter = {"n": 0}

    def _make(email: str | None = None, name: str = "Test User") -> User:
        counter["n"] += 1
        user = User(
            name=name,
            email=email or f"user{counter['n']}@example.com",
            password_hash="not-a-real-hash",
        )
        db.add(user)
        db.commit()
        return user

    return _make


@pytest.fixture()
def make_project(db: Session):
    def _make(owner: User, name: str = "Project") -> Project:
        project = Project(name=name, description="desc", owner_id=owner.id)
        db.add(project)
        db.flush()
        db.add(ProjectMember(project_id=project.id, user_id=owner.id))
        db.commit()
        return project

    return _make


@pytest.fixture()
def make_task(db: Session):
    def _make(project: Project, creator: User, **kwargs) -> Task:
        kwargs.setdefault("title", "A task")
        task = Task(project_id=project.id, created_by=creator.id, **kwargs)
        db.add(task)
        db.commit()
        return task

    return _make
