"""Application exceptions and the handlers that turn every failure into the error envelope.

Responses never contain stack traces, SQL or other internals; details are logged instead.
"""

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.common import ErrorResponse

logger = logging.getLogger("app.errors")

GENERIC_SERVER_ERROR = "An unexpected error occurred. Please try again later."


class AppException(Exception):
    """Base class for expected, client-facing errors."""

    def __init__(
        self,
        status_code: int,
        message: str,
        errors: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.errors = errors
        self.headers = headers


class BadRequestError(AppException):
    def __init__(self, message: str = "Bad request", errors: Any | None = None) -> None:
        super().__init__(400, message, errors)


class UnauthorizedError(AppException):
    def __init__(self, message: str = "Not authenticated", errors: Any | None = None) -> None:
        super().__init__(401, message, errors, headers={"WWW-Authenticate": "Bearer"})


class ForbiddenError(AppException):
    def __init__(self, message: str = "Forbidden", errors: Any | None = None) -> None:
        super().__init__(403, message, errors)


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found", errors: Any | None = None) -> None:
        super().__init__(404, message, errors)


class ConflictError(AppException):
    def __init__(self, message: str = "Conflict", errors: Any | None = None) -> None:
        super().__init__(409, message, errors)


class UnprocessableEntityError(AppException):
    """422 for business-rule failures (input is well-formed but not acceptable)."""

    def __init__(self, message: str = "Unprocessable entity", errors: Any | None = None) -> None:
        super().__init__(422, message, errors)


def error_response(
    status_code: int,
    message: str,
    errors: Any | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(message=message, errors=errors).model_dump(mode="json")
    return JSONResponse(status_code=status_code, content=body, headers=headers)


def _format_validation_errors(exc: RequestValidationError) -> list[dict[str, str]]:
    formatted: list[dict[str, str]] = []
    for err in exc.errors():
        loc = err.get("loc", ())
        if err.get("type") == "json_invalid":
            field, message = "body", "Invalid JSON"
        else:
            field = ".".join(str(part) for part in loc[1:]) or (str(loc[0]) if loc else "body")
            message = str(err.get("msg", "Invalid value")).removeprefix("Value error, ")
        formatted.append({"field": field, "message": message})
    return formatted


async def _handle_app_exception(_: Request, exc: AppException) -> JSONResponse:
    return error_response(exc.status_code, exc.message, exc.errors, exc.headers)


async def _handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    try:
        message = HTTPStatus(exc.status_code).phrase
    except ValueError:
        message = "Error"
    return error_response(exc.status_code, message, headers=getattr(exc, "headers", None))


async def _handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(422, "Validation failed", _format_validation_errors(exc))


async def _handle_sqlalchemy_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error(
        "Database error on %s %s", request.method, request.url.path, exc_info=exc
    )
    if isinstance(exc, IntegrityError):
        return error_response(409, "The request conflicts with existing data")
    return error_response(500, GENERIC_SERVER_ERROR)


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Unhandled exception on %s %s", request.method, request.url.path, exc_info=exc
    )
    return error_response(500, GENERIC_SERVER_ERROR)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppException, _handle_app_exception)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(SQLAlchemyError, _handle_sqlalchemy_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
