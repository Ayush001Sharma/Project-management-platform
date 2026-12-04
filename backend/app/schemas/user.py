import uuid
from datetime import datetime

from pydantic import ConfigDict

from app.schemas.base import APIModel


class UserResponse(APIModel):
    """Public representation of a user. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    created_at: datetime
