"""Test fixtures.

Tests run against an isolated in-memory SQLite database (foreign keys enabled
via PRAGMA). The schema is created from the model metadata *for tests only*;
the application itself never calls create_all (Alembic owns the schema).
"""

import os
from collections.abc import Generator

# Cheap bcrypt cost for tests. Must be set before the settings are first read.
os.environ.setdefault("BCRYPT_ROUNDS", "4")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import models  # noqa: E402, F401  (registers all tables on Base.metadata)
from app.database.base import Base  # noqa: E402
from app.database.connection import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Project, ProjectMember, Task, User  # noqa: E402


@pytest.fixture()
def engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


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


@pytest.fixture()
def client(session_factory: sessionmaker) -> Generator[TestClient, None, None]:
    """TestClient wired to the isolated test database (a fresh session per request).

    raise_server_exceptions=False so unhandled errors return the 500 envelope,
    exactly as a real client would see them.
    """

    def override_get_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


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
