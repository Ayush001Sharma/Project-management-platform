import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.core.security import TokenExpiredError, TokenInvalidError, decode_access_token
from app.database.connection import get_db
from app.models import User

# auto_error=False so a missing/malformed header goes through our 401 envelope.
bearer_scheme = HTTPBearer(auto_error=False, description="JWT access token from POST /api/auth/login")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Not authenticated")

    try:
        claims = decode_access_token(credentials.credentials)
    except TokenExpiredError:
        raise UnauthorizedError("Token has expired") from None
    except TokenInvalidError:
        raise UnauthorizedError("Invalid authentication token") from None

    try:
        user_id = uuid.UUID(str(claims["sub"]))
    except ValueError:
        raise UnauthorizedError("Invalid authentication token") from None

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("Invalid authentication token")
    return user
