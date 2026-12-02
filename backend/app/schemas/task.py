import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import ConfigDict, Field, StringConstraints, field_validator

from app.models import TaskPriority, TaskStatus
from app.schemas.base import APIModel
from app.schemas.project import UserSummary

TaskTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
DESCRIPTION_MAX = 5000

EDITABLE_FIELDS = ("title", "description", "assignee_id", "priority", "status", "due_date")


class _TaskWriteBase(APIModel):
    @field_validator("description", check_fields=False)
    @classmethod
    def blank_description_is_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class TaskCreate(_TaskWriteBase):
    """New tasks always start in Todo, created by the current user. Past due dates are allowed."""

    title: TaskTitle
    description: str | None = Field(default=None, max_length=DESCRIPTION_MAX)
    assignee_id: uuid.UUID | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: datetime | None = None


class TaskReplace(_TaskWriteBase):
    """PUT: every editable field is required; description, assignee_id and due_date may be null."""

    title: TaskTitle
    description: str | None = Field(max_length=DESCRIPTION_MAX)
    assignee_id: uuid.UUID | None
    priority: TaskPriority
    status: TaskStatus
    due_date: datetime | None

    def changes(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in EDITABLE_FIELDS}


class TaskPatch(_TaskWriteBase):
    """PATCH: any subset of fields. An absent field is kept; an explicit null clears it
    (only description, assignee_id and due_date may be null)."""

    title: TaskTitle | None = None
    description: str | None = Field(default=None, max_length=DESCRIPTION_MAX)
    assignee_id: uuid.UUID | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    due_date: datetime | None = None

    @field_validator("title", "priority", "status")
    @classmethod
    def not_null(cls, value: Any) -> Any:
        # Only runs for values actually sent (defaults are not validated).
        if value is None:
            raise ValueError("This field cannot be null")
        return value

    def changes(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in self.model_fields_set}


class ProjectRef(APIModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class TaskResponse(APIModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: datetime | None
    created_at: datetime
    updated_at: datetime
    project: ProjectRef
    creator: UserSummary
    assignee: UserSummary | None


class TaskPage(APIModel):
    items: list[TaskResponse]
    page: int
    limit: int
    total: int
    total_pages: int


class TaskListFilters(APIModel):
    """Query parameters shared by GET /api/tasks and GET /api/projects/{id}/tasks."""

    search: str | None = Field(
        default=None, max_length=200, description="Case-insensitive substring of title or description"
    )
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assigned_to_me: bool = Field(default=False, description="Only tasks assigned to the current user")
    assignee_id: uuid.UUID | None = None
    sort_by: Literal["created_at", "due_date", "priority"] = Field(
        default="created_at", description="Tasks without a due date sort last when sorting by due_date"
    )
    order: Literal["asc", "desc"] = "desc"
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=10, ge=1, le=100)

    @field_validator("search")
    @classmethod
    def blank_search_is_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class TaskListQuery(TaskListFilters):
    project_id: uuid.UUID | None = None
