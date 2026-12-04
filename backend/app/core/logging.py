import logging
import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import Settings

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"

request_logger = logging.getLogger("app.request")


def resolve_log_level(settings: Settings) -> int:
    if settings.LOG_LEVEL:
        level = logging.getLevelName(settings.LOG_LEVEL.upper())
        if isinstance(level, int):
            return level
    return logging.DEBUG if settings.ENVIRONMENT.lower() == "development" else logging.INFO


_HANDLER_MARKER = "_pmp_app_handler"


def setup_logging(settings: Settings) -> None:
    """Send app logs to stderr without removing anyone else's handlers.

    Handlers already on the root logger (pytest's log capture, Uvicorn's, a platform
    agent's) are kept, so app records, including full tracebacks from the error
    handlers, reach all of them. Calling this twice does not duplicate output.
    """
    root = logging.getLogger()
    root.setLevel(resolve_log_level(settings))
    if not any(getattr(handler, _HANDLER_MARKER, False) for handler in root.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        setattr(handler, _HANDLER_MARKER, True)
        root.addHandler(handler)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs method, path, status and duration for every request.

    Only the path is logged (no query string, headers or body), so passwords
    and tokens never reach the logs.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.perf_counter() - start) * 1000
            request_logger.error("%s %s -> 500 (%.1f ms)", request.method, request.url.path, duration_ms)
            raise
        duration_ms = (time.perf_counter() - start) * 1000
        request_logger.info(
            "%s %s -> %d (%.1f ms)", request.method, request.url.path, response.status_code, duration_ms
        )
        return response
