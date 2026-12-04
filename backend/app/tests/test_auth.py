import logging
from datetime import timedelta

import pytest
from jose import jwt
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.core.security import create_access_token
from app.main import app
from app.models import User

REGISTER = "/api/auth/register"
LOGIN = "/api/auth/login"
LOGOUT = "/api/auth/logout"
ME = "/api/auth/me"

VALID_USER = {"name": "Ada Lovelace", "email": "ada@example.com", "password": "secret123"}


# --- test-only routes used to prove the catch-all handlers never leak internals -------------


@app.get("/__test__/boom")
def _boom():
    raise RuntimeError("internal detail: password=hunter2 SELECT * FROM users")


@app.get("/__test__/db-error")
def _db_error():
    raise OperationalError("SELECT secret FROM hidden_table", {}, Exception("connection refused host=db"))


# --- helpers ----------------------------------------------------------------------------------


def register(client, **overrides):
    return client.post(REGISTER, json={**VALID_USER, **overrides})


def login_token(client, email=VALID_USER["email"], password=VALID_USER["password"]) -> str:
    response = client.post(LOGIN, json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["data"]["access_token"]


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def assert_error_envelope(response, status_code: int):
    assert response.status_code == status_code, response.text
    body = response.json()
    assert set(body) == {"success", "message", "errors"}
    assert body["success"] is False
    assert isinstance(body["message"], str) and body["message"]
    return body


# --- registration ----------------------------------------------------------------------------


def test_register_success(client):
    response = register(client, name="  Ada  ", email="Ada@Example.COM")
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"success", "message", "data"}
    assert body["success"] is True
    data = body["data"]
    assert data["email"] == "ada@example.com"
    assert data["name"] == "Ada"
    assert {"id", "created_at"} <= set(data)
    assert "password" not in data and "password_hash" not in data
    assert "secret123" not in response.text


def test_register_does_not_store_plain_password(client, db):
    register(client)
    user = db.query(User).one()
    assert user.password_hash != VALID_USER["password"]
    assert user.password_hash.startswith("$2")


def test_register_duplicate_email_returns_409(client):
    assert register(client).status_code == 201
    response = register(client, email="ADA@example.com")  # case-insensitive duplicate
    body = assert_error_envelope(response, 409)
    assert "already registered" in body["message"]


def test_register_invalid_email_returns_422(client):
    body = assert_error_envelope(register(client, email="not-an-email"), 422)
    assert any(e["field"] == "email" for e in body["errors"])


@pytest.mark.parametrize("missing", ["name", "email", "password"])
def test_register_missing_field_returns_422(client, missing):
    payload = {k: v for k, v in VALID_USER.items() if k != missing}
    body = assert_error_envelope(client.post(REGISTER, json=payload), 422)
    assert [e["field"] for e in body["errors"]] == [missing]


def test_register_empty_body_returns_422(client):
    body = assert_error_envelope(client.post(REGISTER, json={}), 422)
    assert {e["field"] for e in body["errors"]} == {"name", "email", "password"}


@pytest.mark.parametrize(
    "password",
    [
        "abc12",  # too short
        "abcdefgh",  # no digit
        "12345678",  # no letter
        "a1" + "x" * 71,  # 73 bytes
        "a1" + "é" * 40,  # 82 bytes but only 42 characters
    ],
)
def test_register_weak_or_oversized_password_returns_422(client, password):
    body = assert_error_envelope(register(client, password=password), 422)
    assert [e["field"] for e in body["errors"]] == ["password"]
    assert password not in client.post(REGISTER, json={**VALID_USER, "password": password}).text


def test_register_password_of_exactly_72_bytes_is_accepted(client):
    assert register(client, password="a1" + "x" * 70).status_code == 201


def test_register_blank_or_overlong_name_returns_422(client):
    assert_error_envelope(register(client, name="   "), 422)
    assert_error_envelope(register(client, name="n" * 101), 422)


def test_register_invalid_json_returns_422_envelope(client):
    response = client.post(REGISTER, content="{not json", headers={"Content-Type": "application/json"})
    body = assert_error_envelope(response, 422)
    assert body["errors"] == [{"field": "body", "message": "Invalid JSON"}]


# --- login -----------------------------------------------------------------------------------


def test_login_success(client):
    register(client)
    response = client.post(LOGIN, json={"email": "ADA@example.com", "password": VALID_USER["password"]})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["email"] == "ada@example.com"
    assert "password_hash" not in data["user"]

    claims = jwt.decode(
        data["access_token"], get_settings().SECRET_KEY, algorithms=[get_settings().JWT_ALGORITHM]
    )
    assert claims["sub"] == data["user"]["id"]
    assert {"sub", "iat", "exp"} <= set(claims)


def test_login_wrong_password_and_unknown_email_are_indistinguishable(client):
    register(client)
    wrong_password = client.post(LOGIN, json={"email": VALID_USER["email"], "password": "wrong-pass1"})
    unknown_email = client.post(LOGIN, json={"email": "nobody@example.com", "password": "wrong-pass1"})

    body_a = assert_error_envelope(wrong_password, 401)
    body_b = assert_error_envelope(unknown_email, 401)
    assert body_a == body_b
    assert body_a["message"] == "Invalid email or password"
    assert wrong_password.headers["www-authenticate"] == "Bearer"


def test_login_with_overlong_password_returns_generic_401(client):
    register(client)
    response = client.post(LOGIN, json={"email": VALID_USER["email"], "password": "a1" + "x" * 100})
    assert assert_error_envelope(response, 401)["message"] == "Invalid email or password"


def test_login_invalid_payload_returns_422(client):
    assert_error_envelope(client.post(LOGIN, json={"email": "bad", "password": ""}), 422)


# --- /me and the auth dependency -------------------------------------------------------------


def test_me_with_valid_token(client):
    user_id = register(client).json()["data"]["id"]
    response = client.get(ME, headers=auth_header(login_token(client)))
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["id"] == user_id
    assert body["data"]["email"] == "ada@example.com"
    assert "password_hash" not in body["data"]


def test_me_without_token_returns_401(client):
    response = client.get(ME)
    assert_error_envelope(response, 401)
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "header",
    [
        "Bearer not.a.jwt",
        "Bearer ",
        "Bearer",
        "Basic dXNlcjpwYXNz",
        "totally-wrong",
    ],
)
def test_me_with_malformed_token_returns_401(client, header):
    response = client.get(ME, headers={"Authorization": header})
    assert_error_envelope(response, 401)
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_with_token_signed_by_wrong_secret_returns_401(client):
    user_id = register(client).json()["data"]["id"]
    settings = get_settings()
    forged = jwt.encode(
        {"sub": user_id, "iat": 1, "exp": 9999999999},
        "some-other-secret",
        algorithm=settings.JWT_ALGORITHM,
    )
    response = client.get(ME, headers=auth_header(forged))
    body = assert_error_envelope(response, 401)
    assert body["message"] == "Invalid authentication token"
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_with_expired_token_returns_401(client):
    user_id = register(client).json()["data"]["id"]
    expired = create_access_token(user_id, expires_delta=timedelta(minutes=-1))
    response = client.get(ME, headers=auth_header(expired))
    body = assert_error_envelope(response, 401)
    assert body["message"] == "Token has expired"
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_with_token_missing_required_claims_returns_401(client):
    settings = get_settings()
    token = jwt.encode({"foo": "bar"}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert_error_envelope(client.get(ME, headers=auth_header(token)), 401)


def test_me_with_non_uuid_subject_returns_401(client):
    token = create_access_token("not-a-uuid")
    assert_error_envelope(client.get(ME, headers=auth_header(token)), 401)


def test_me_for_deleted_user_returns_401(client, db):
    register(client)
    token = login_token(client)
    db.delete(db.query(User).one())
    db.commit()
    response = client.get(ME, headers=auth_header(token))
    body = assert_error_envelope(response, 401)
    assert body["message"] == "Invalid authentication token"


# --- logout ----------------------------------------------------------------------------------


def test_logout_requires_authentication(client):
    response = client.post(LOGOUT)
    assert_error_envelope(response, 401)
    assert response.headers["www-authenticate"] == "Bearer"


def test_logout_with_valid_token_returns_200(client):
    register(client)
    response = client.post(LOGOUT, headers=auth_header(login_token(client)))
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"] is None


def test_logout_is_documented_as_stateless(client):
    operation = client.get("/openapi.json").json()["paths"]["/api/auth/logout"]["post"]
    assert "stateless" in operation["description"].lower()
    assert "discards" in operation["description"].lower()


def test_openapi_declares_bearer_security_scheme(client):
    schemes = client.get("/openapi.json").json()["components"]["securitySchemes"]
    assert any(s.get("type") == "http" and s.get("scheme") == "bearer" for s in schemes.values())


# --- centralized error handling --------------------------------------------------------------


def test_unexpected_exception_returns_generic_500_without_internals(client_500, caplog):
    with caplog.at_level(logging.ERROR, logger="app.errors"):
        response = client_500.get("/__test__/boom")
    body = assert_error_envelope(response, 500)
    assert body["errors"] is None
    for leaked in ("hunter2", "RuntimeError", "Traceback", "SELECT", "internal detail", "boom"):
        assert leaked not in response.text
    # ...but the full details were logged internally: the exception object itself (so any
    # log handler, pytest's included, can render it) and a traceback naming the raiser.
    [record] = [r for r in caplog.records if r.name == "app.errors"]
    assert record.levelno == logging.ERROR
    assert record.exc_info and isinstance(record.exc_info[1], RuntimeError)
    assert "hunter2" in caplog.text
    assert "Traceback" in caplog.text
    assert "in _boom" in caplog.text  # the frame that raised


def test_unhandled_exceptions_surface_with_their_traceback_in_tests(client):
    """The default test client re-raises anything that escapes the app, so a failure in a
    layer outside our handlers shows its real traceback instead of an opaque 500."""
    with pytest.raises(RuntimeError, match="internal detail"):
        client.get("/__test__/boom")


def test_database_error_returns_generic_500_without_internals(client, caplog):
    with caplog.at_level(logging.ERROR, logger="app.errors"):
        response = client.get("/__test__/db-error")
    assert_error_envelope(response, 500)
    for leaked in ("SELECT", "hidden_table", "connection refused", "OperationalError", "host=db"):
        assert leaked not in response.text
    assert "hidden_table" in caplog.text


def test_unknown_route_and_wrong_method_use_the_envelope(client):
    assert_error_envelope(client.get("/api/does-not-exist"), 404)
    assert_error_envelope(client.get(REGISTER), 405)


def test_health_uses_the_success_envelope(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"success": True, "message": "OK", "data": {"status": "healthy"}}


def test_requests_are_logged_without_passwords_or_tokens(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.request"):
        register(client)
        token = login_token(client)
        client.get(ME, headers=auth_header(token))
    assert "POST /api/auth/login -> 200" in caplog.text
    assert "GET /api/auth/me -> 200" in caplog.text
    assert VALID_USER["password"] not in caplog.text
    assert token not in caplog.text
    assert "Bearer" not in caplog.text


def test_setup_logging_keeps_existing_handlers_and_is_idempotent():
    from app.core.config import get_settings
    from app.core.logging import setup_logging

    root = logging.getLogger()
    sentinel = logging.NullHandler()
    root.addHandler(sentinel)
    try:
        setup_logging(get_settings())
        setup_logging(get_settings())
        assert sentinel in root.handlers  # e.g. pytest's or Uvicorn's handler survives
        ours = [h for h in root.handlers if getattr(h, "_pmp_app_handler", False)]
        assert len(ours) == 1  # present exactly once, however often setup runs
    finally:
        root.removeHandler(sentinel)
