import re
from typing import Annotated

from pydantic import EmailStr, Field, StringConstraints, field_validator

from app.core.security import BCRYPT_MAX_PASSWORD_BYTES, password_too_long
from app.schemas.base import APIModel
from app.schemas.user import UserResponse

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def _lowercase_email(value: str) -> str:
    return value.strip().lower()


class RegisterRequest(APIModel):
    name: Name
    email: EmailStr
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _lowercase_email(value)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if password_too_long(value):
            raise ValueError(f"Password must be at most {BCRYPT_MAX_PASSWORD_BYTES} bytes")
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("Password must contain at least one letter and one digit")
        return value


class LoginRequest(APIModel):
    email: EmailStr
    # Bounded only to avoid huge payloads; over-long passwords simply fail verification.
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _lowercase_email(value)


class LoginResponse(APIModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
