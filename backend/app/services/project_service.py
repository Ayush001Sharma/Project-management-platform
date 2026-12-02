"""Project and project-membership business logic.

Every endpoint that targets a project follows: load (404) -> authorize() -> act.
Permission decisions are made only by authorize(); membership rows are managed
through app.authorization.membership_store.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authorization import Action, accessible_project_ids_query, authorize
from app.authorization import membership_store
from app.authorization.membership_store import MemberRow, RemovalResult
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import Project, Task, TaskStatus, User
from app.schemas.project import (
    AddMemberRequest,
    MemberResponse,
    ProjectCreate,
    ProjectDetail,
    ProjectListItem,
    ProjectResponse,
    ProjectUpdate,
    TaskSummary,
    UserSummary,
)
from app.services.auth_service import get_user_by_email

# --- helpers ---------------------------------------------------------------------------------


def get_project_or_404(db: Session, project_id: uuid.UUID) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found")
    return project


def _member_response(row: MemberRow) -> MemberResponse:
    return MemberResponse(
        id=row.user.id,
        name=row.user.name,
        email=row.user.email,
        joined_at=row.joined_at,
        is_owner=row.is_owner,
    )


def _task_summary(db: Session, project: Project) -> TaskSummary:
    counts = dict(
        db.execute(
            select(Task.status, func.count()).where(Task.project_id == project.id).group_by(Task.status)
        ).all()
    )
    by_status = {status.value: counts.get(status, 0) for status in TaskStatus}
    return TaskSummary(total=sum(by_status.values()), by_status=by_status)


# --- projects --------------------------------------------------------------------------------


def create_project(db: Session, user: User, data: ProjectCreate) -> ProjectResponse:
    """Create the project and the owner's membership row in one transaction."""
    project = Project(name=data.name, description=data.description, owner_id=user.id)
    db.add(project)
    db.flush()
    membership_store.add_member(db, project, user.id)
    db.commit()
    return ProjectResponse.model_validate(project)


def list_projects(db: Session, user: User, limit: int | None = None) -> list[ProjectListItem]:
    """Projects the user is a member of, newest first, with counts in a single query."""
    member_counts = membership_store.member_counts_subquery()
    task_counts = (
        select(Task.project_id, func.count().label("task_count")).group_by(Task.project_id).subquery()
    )
    stmt = (
        select(
            Project,
            User,
            func.coalesce(member_counts.c.member_count, 0),
            func.coalesce(task_counts.c.task_count, 0),
        )
        .join(Project.owner)
        .outerjoin(member_counts, member_counts.c.project_id == Project.id)
        .outerjoin(task_counts, task_counts.c.project_id == Project.id)
        .where(Project.id.in_(accessible_project_ids_query(user)))
        .order_by(Project.created_at.desc(), Project.id)
    )
    if limit is not None:
        stmt = stmt.limit(limit)
    return [
        ProjectListItem(
            id=project.id,
            name=project.name,
            description=project.description,
            owner=UserSummary.model_validate(owner),
            created_at=project.created_at,
            updated_at=project.updated_at,
            member_count=member_count,
            task_count=task_count,
        )
        for project, owner, member_count, task_count in db.execute(stmt).all()
    ]


def get_project_detail(db: Session, user: User, project_id: uuid.UUID) -> ProjectDetail:
    project = get_project_or_404(db, project_id)
    authorize(user, Action.PROJECT_VIEW, project, db=db)
    base = ProjectResponse.model_validate(project)
    return ProjectDetail(
        **base.model_dump(),
        members=[_member_response(row) for row in membership_store.list_members(db, project)],
        task_summary=_task_summary(db, project),
    )


def update_project(db: Session, user: User, project_id: uuid.UUID, data: ProjectUpdate) -> ProjectResponse:
    project = get_project_or_404(db, project_id)
    authorize(user, Action.PROJECT_UPDATE, project, db=db)
    project.name = data.name
    project.description = data.description
    db.commit()
    return ProjectResponse.model_validate(project)


def delete_project(db: Session, user: User, project_id: uuid.UUID) -> None:
    """Delete via the ORM; members and tasks go with it through ON DELETE CASCADE."""
    project = get_project_or_404(db, project_id)
    authorize(user, Action.PROJECT_DELETE, project, db=db)
    db.delete(project)
    db.commit()


# --- members ---------------------------------------------------------------------------------


def list_members(db: Session, user: User, project_id: uuid.UUID) -> list[MemberResponse]:
    project = get_project_or_404(db, project_id)
    authorize(user, Action.PROJECT_VIEW, project, db=db)
    return [_member_response(row) for row in membership_store.list_members(db, project)]


def add_member(db: Session, user: User, project_id: uuid.UUID, data: AddMemberRequest) -> MemberResponse:
    project = get_project_or_404(db, project_id)
    authorize(user, Action.PROJECT_MANAGE_MEMBERS, project, db=db)

    target = get_user_by_email(db, data.email) if data.email else db.get(User, data.user_id)
    if target is None:
        raise NotFoundError("User not found")

    if membership_store.add_member(db, project, target.id) is None:
        raise ConflictError("User is already a member of this project")
    db.commit()

    row = membership_store.get_member(db, project, target.id)
    assert row is not None
    return _member_response(row)


def remove_member(db: Session, user: User, project_id: uuid.UUID, member_user_id: uuid.UUID) -> None:
    """Remove a member and unassign their tasks in this project, in one transaction."""
    project = get_project_or_404(db, project_id)
    authorize(user, Action.PROJECT_MANAGE_MEMBERS, project, db=db)

    result = membership_store.remove_member(db, project, member_user_id)
    if result is RemovalResult.IS_OWNER:
        raise BadRequestError("The project owner cannot be removed from the project")
    if result is RemovalResult.NOT_A_MEMBER:
        raise NotFoundError("User is not a member of this project")
    db.commit()
