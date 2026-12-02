"""Test fixtures.

Tests run against an isolated in-memory SQLite database (foreign keys enabled
via PRAGMA). The schema is created from the model metadata *for tests only*;
the application itself never calls create_all (Alembic owns the schema).
"""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (registers all tables on Base.metadata)
from app.database.base import Base
from app.models import Project, ProjectMember, Task, User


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
def db(engine: Engine) -> Generator[Session, None, None]:
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()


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
        task = Task(project_id=project.id, created_by=creator.id, title="A task", **kwargs)
        db.add(task)
        db.commit()
        return task

    return _make
