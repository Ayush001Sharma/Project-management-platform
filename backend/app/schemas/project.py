import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator, model_validator

ProjectName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class ProjectWrite(BaseModel):
    name: ProjectName
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("description")
    @classmethod
    def blank_description_is_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ProjectCreate(ProjectWrite):
    pass


class ProjectUpdate(ProjectWrite):
    """Full replacement (PUT): an omitted description clears it."""


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class MemberResponse(BaseModel):
    id: uuid.UUID  # the member's user id
    name: str
    email: str
    joined_at: datetime
    is_owner: bool


class TaskSummary(BaseModel):
    total: int
    by_status: dict[str, int]


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    owner: UserSummary
    created_at: datetime
    updated_at: datetime


class ProjectListItem(ProjectResponse):
    member_count: int
    task_count: int


class ProjectDetail(ProjectResponse):
    members: list[MemberResponse]
    task_summary: TaskSummary


class AddMemberRequest(BaseModel):
    """Identify the user to add by exactly one of email or user_id."""

    email: EmailStr | None = None
    user_id: uuid.UUID | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        return value.strip().lower() if value else value

    @model_validator(mode="after")
    def exactly_one_identifier(self) -> "AddMemberRequest":
        if (self.email is None) == (self.user_id is None):
            raise ValueError("Provide exactly one of email or user_id")
        return self
