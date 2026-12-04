"""Regression tests for the outermost request path (outside our middleware and handlers).

Incident: opentelemetry-api 1.46.0 (a transitive dependency of FastAPI) changed so that
FastAPI 0.165's built-in OpenTelemetry instrumentation switched itself on, then crashed
with a TypeError on every request, before any of our code ran. Every endpoint returned
500 and nothing was logged by the app. The app now turns that instrumentation off
explicitly (app/main.py) and the dependency set is locked (backend/constraints.txt).
"""

import fastapi.telemetry._asgi as fastapi_telemetry
import pytest

from app.main import NATIVE_TELEMETRY_OFF, app


@pytest.fixture()
def otel_looks_configured(monkeypatch):
    """Simulate what opentelemetry-api 1.46.0 did: global providers no longer look
    'unconfigured', which is FastAPI's trigger for enabling its instrumentation."""
    monkeypatch.setattr(fastapi_telemetry, "_unconfigured", lambda provider: False)


def test_native_telemetry_is_configured_off():
    assert NATIVE_TELEMETRY_OFF == {"tracing": False, "metrics": False, "logs": False}


def test_native_telemetry_stays_off_even_if_opentelemetry_looks_configured(otel_looks_configured):
    # Relies on FastAPI internals (pinned version); if this breaks after an upgrade,
    # re-check how FastAPI decides to enable its instrumentation.
    assert app._native_telemetry.enabled() is False


@pytest.mark.parametrize(
    ("method", "path", "body", "expected"),
    [
        ("GET", "/health", None, 200),
        ("POST", "/api/auth/register", {}, 422),  # validation error, NOT 500
        ("POST", "/api/auth/register", {"name": "Wire Check", "email": "wire@example.com", "password": "secret123"}, 201),
    ],
)
def test_requests_work_end_to_end_when_opentelemetry_looks_configured(otel_looks_configured, client, method, path, body, expected):
    # `client` re-raises anything that escapes the app, so a crash in an outer layer
    # fails here with its real traceback.
    response = client.request(method, path, json=body)
    assert response.status_code == expected, response.text
    assert response.json()["success"] is (expected < 400)


def test_app_log_handler_survives_the_test_setup():
    """Migrations run in-process for the PostgreSQL test run; they must not strip the
    root logger's handlers (alembic/env.py skips fileConfig when given a connection)."""
    import logging

    assert any(getattr(h, "_pmp_app_handler", False) for h in logging.getLogger().handlers)
