import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models import User
from app.routers.projects import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.schemas.common import ApiResponse, ErrorResponse, success_response
from app.schemas.project import AddMemberRequest, MemberResponse
from app.services import project_service

router = APIRouter(prefix="/projects/{project_id}/members", tags=["Project members"])


@router.get(
    "",
    response_model=ApiResponse[list[MemberResponse]],
    summary="List project members",
    description="Members of the project, owner first and flagged. Requires membership (`project:view`).",
    responses={**UNAUTHORIZED, **FORBIDDEN, **NOT_FOUND},
)
def list_members(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return success_response(project_service.list_members(db, current_user, project_id), "Members retrieved")


@router.post(
    "",
    response_model=ApiResponse[MemberResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Add a project member",
    description=(
        "Adds an existing user, identified by exactly one of `email` or `user_id`. "
        "Owner only (`project:manage_members`)."
    ),
    responses={
        **UNAUTHORIZED,
        **FORBIDDEN,
        404: {"model": ErrorResponse, "description": "Project or user not found"},
        409: {"model": ErrorResponse, "description": "User is already a member"},
    },
)
def add_member(
    project_id: uuid.UUID,
    payload: AddMemberRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    member = project_service.add_member(db, current_user, project_id, payload)
    return success_response(member, "Member added")


@router.delete(
    "/{user_id}",
    response_model=ApiResponse[None],
    summary="Remove a project member",
    description=(
        "Removes the member and unassigns them from this project's tasks. The owner cannot be "
        "removed. Owner only (`project:manage_members`)."
    ),
    responses={
        **UNAUTHORIZED,
        **FORBIDDEN,
        400: {"model": ErrorResponse, "description": "The owner cannot be removed"},
        404: {"model": ErrorResponse, "description": "Project not found or user is not a member"},
    },
)
def remove_member(
    project_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project_service.remove_member(db, current_user, project_id, user_id)
    return success_response(None, "Member removed")
