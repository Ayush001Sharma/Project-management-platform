from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, field_validator


def to_utc(value: datetime) -> datetime:
    """Naive datetimes are taken to be UTC; aware ones are converted to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class APIModel(BaseModel):
    """Base for every request/response schema.

    Every datetime field is normalised to an aware UTC datetime, so responses always
    serialise as ISO-8601 with an explicit offset ("...Z") whatever the database
    returns (SQLite returns naive values), and incoming datetimes are stored as UTC.
    """

    @field_validator("*", mode="after")
    @classmethod
    def _normalise_datetimes_to_utc(cls, value: Any) -> Any:
        return to_utc(value) if isinstance(value, datetime) else value
