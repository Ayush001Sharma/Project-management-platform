from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Success envelope: {"success": true, "message": str, "data": ...}."""

    success: bool = True
    message: str
    data: T | None = None


class ErrorResponse(BaseModel):
    """Error envelope: {"success": false, "message": str, "errors": ...}."""

    success: bool = False
    message: str
    errors: Any | None = None


def success_response(data: T | None = None, message: str = "Success") -> ApiResponse[T]:
    return ApiResponse[T](message=message, data=data)
