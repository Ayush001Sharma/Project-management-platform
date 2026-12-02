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


def setup_logging(settings: Settings) -> None:
    logging.basicConfig(level=resolve_log_level(settings), format=LOG_FORMAT, force=True)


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
