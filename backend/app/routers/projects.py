import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models import User
from app.schemas.common import ApiResponse, ErrorResponse, success_response
from app.schemas.project import ProjectCreate, ProjectDetail, ProjectListItem, ProjectResponse, ProjectUpdate
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["Projects"])

UNAUTHORIZED = {401: {"model": ErrorResponse, "description": "Missing, invalid or expired token"}}
FORBIDDEN = {403: {"model": ErrorResponse, "description": "Denied by an access policy"}}
NOT_FOUND = {404: {"model": ErrorResponse, "description": "Project not found"}}


@router.post(
    "",
    response_model=ApiResponse[ProjectResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a project",
    description="Creates the project with the current user as owner and adds them as a member.",
    responses=UNAUTHORIZED,
)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = project_service.create_project(db, current_user, payload)
    return success_response(project, "Project created")


@router.get(
    "",
    response_model=ApiResponse[list[ProjectListItem]],
    summary="List my projects",
    description="Projects the current user is a member of, newest first, with member and task counts.",
    responses=UNAUTHORIZED,
)
def list_projects(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return success_response(project_service.list_projects(db, current_user), "Projects retrieved")


@router.get(
    "/{project_id}",
    response_model=ApiResponse[ProjectDetail],
    summary="Get a project",
    description="Project details, members and a task summary. Requires membership (`project:view`).",
    responses={**UNAUTHORIZED, **FORBIDDEN, **NOT_FOUND},
)
def get_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return success_response(
        project_service.get_project_detail(db, current_user, project_id), "Project retrieved"
    )


@router.put(
    "/{project_id}",
    response_model=ApiResponse[ProjectResponse],
    summary="Update a project",
    description="Replaces name and description. Owner only (`project:update`).",
    responses={**UNAUTHORIZED, **FORBIDDEN, **NOT_FOUND},
)
def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = project_service.update_project(db, current_user, project_id, payload)
    return success_response(project, "Project updated")


@router.delete(
    "/{project_id}",
    response_model=ApiResponse[None],
    summary="Delete a project",
    description="Deletes the project with its members and tasks. Owner only (`project:delete`).",
    responses={**UNAUTHORIZED, **FORBIDDEN, **NOT_FOUND},
)
def delete_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project_service.delete_project(db, current_user, project_id)
    return success_response(None, "Project deleted")
