from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models import User
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest
from app.schemas.common import ApiResponse, ErrorResponse, success_response
from app.schemas.user import UserResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])

_UNAUTHORIZED = {401: {"model": ErrorResponse, "description": "Missing, invalid or expired token"}}


@router.post(
    "/register",
    response_model=ApiResponse[UserResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    responses={409: {"model": ErrorResponse, "description": "Email is already registered"}},
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user = auth_service.register_user(db, payload)
    return success_response(UserResponse.model_validate(user), "User registered successfully")


@router.post(
    "/login",
    response_model=ApiResponse[LoginResponse],
    summary="Log in and obtain an access token",
    responses={401: {"model": ErrorResponse, "description": "Invalid email or password"}},
)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = auth_service.authenticate_user(db, payload.email, payload.password)
    token = auth_service.create_access_token_for(user)
    data = LoginResponse(access_token=token, user=UserResponse.model_validate(user))
    return success_response(data, "Login successful")


@router.post(
    "/logout",
    response_model=ApiResponse[None],
    summary="Log out (stateless)",
    description=(
        "Requires a valid access token. Authentication is stateless: the server keeps no "
        "session and does not revoke tokens, so logging out means the **client discards the "
        "token**. A token that was already issued stays valid until it expires "
        "(`ACCESS_TOKEN_EXPIRE_MINUTES`); this is why access tokens are short-lived."
    ),
    responses=_UNAUTHORIZED,
)
def logout(_: User = Depends(get_current_user)):
    return success_response(None, "Logged out. Discard the access token on the client.")


@router.get(
    "/me",
    response_model=ApiResponse[UserResponse],
    summary="Get the current user",
    responses=_UNAUTHORIZED,
)
def me(current_user: User = Depends(get_current_user)):
    return success_response(UserResponse.model_validate(current_user), "Current user retrieved")
