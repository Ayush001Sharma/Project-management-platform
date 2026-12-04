import pytest
from pydantic import ValidationError

from app.core.config import DEV_SECRET_KEY, Settings

STRONG_SECRET = "s3cure-" + "x" * 40


def make(**values) -> Settings:
    # _env_file=None: ignore any local .env so only the given values count.
    return Settings(_env_file=None, **values)


def test_development_accepts_the_dev_default():
    settings = make(ENVIRONMENT="development")
    assert settings.SECRET_KEY == DEV_SECRET_KEY
    assert settings.is_production is False


@pytest.mark.parametrize(
    "secret",
    [
        DEV_SECRET_KEY,
        "change-me-to-a-long-random-string",
        "",
        "   ",
        "short-secret",
        "y" * 31,
    ],
)
@pytest.mark.parametrize("environment", ["production", "Production", " PRODUCTION "])
def test_production_refuses_missing_default_or_short_secrets(environment, secret):
    with pytest.raises(ValidationError) as exc_info:
        make(ENVIRONMENT=environment, SECRET_KEY=secret)
    assert "requires SECRET_KEY" in str(exc_info.value)


def test_production_refuses_when_secret_is_not_set_at_all():
    with pytest.raises(ValidationError):
        make(ENVIRONMENT="production")


def test_production_accepts_a_long_unique_secret():
    settings = make(ENVIRONMENT="production", SECRET_KEY=STRONG_SECRET)
    assert settings.is_production is True
    assert settings.SECRET_KEY == STRONG_SECRET


def test_exactly_32_characters_is_enough():
    assert make(ENVIRONMENT="production", SECRET_KEY="z" * 32).SECRET_KEY == "z" * 32


def test_cors_origins_are_parsed_from_a_comma_separated_string():
    settings = make(CORS_ALLOWED_ORIGINS=" http://a.test , http://b.test,, ")
    assert settings.CORS_ORIGINS_LIST == ["http://a.test", "http://b.test"]


def test_validation_errors_do_not_echo_the_secret():
    with pytest.raises(ValidationError) as exc_info:
        make(ENVIRONMENT="production", SECRET_KEY="leaky-but-short", DATABASE_URL="postgresql://u:hunter2@db/x")
    message = str(exc_info.value)
    assert "leaky-but-short" not in message
    assert "hunter2" not in message
