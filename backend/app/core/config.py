from functools import lru_cache

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Default secret for local development and Docker demos ONLY. It is public (it is in
# this repository), so tokens signed with it are forgeable: production refuses it.
DEV_SECRET_KEY = "dev-only-insecure-secret-key-change-me"
MIN_PRODUCTION_SECRET_LENGTH = 32
# Placeholders that must never be used as a real secret.
INSECURE_SECRET_KEYS = frozenset({DEV_SECRET_KEY, "change-me-to-a-long-random-string", "change-me", "secret"})


class Settings(BaseSettings):
    """Application settings, read from environment variables (and a local .env file)."""

    # hide_input_in_errors: validation errors must never echo SECRET_KEY or DATABASE_URL into logs.
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", case_sensitive=True, hide_input_in_errors=True
    )

    APP_NAME: str = "Project Management Platform"
    ENVIRONMENT: str = "development"
    # Optional override (DEBUG, INFO, ...). Defaults to DEBUG in development, INFO otherwise.
    LOG_LEVEL: str | None = None

    DATABASE_URL: str = Field(
        # Matches `docker compose up -d db` (Postgres published on host port 5433).
        default="postgresql+psycopg2://pmp_user:pmp_password@localhost:5433/pmp_db"
    )

    SECRET_KEY: str = DEV_SECRET_KEY
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # bcrypt cost factor (work factor = 2**rounds). Lower only for tests.
    BCRYPT_ROUNDS: int = Field(default=12, ge=4, le=15)

    # Comma-separated list of allowed origins, parsed by CORS_ORIGINS_LIST.
    CORS_ALLOWED_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
    )

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @model_validator(mode="after")
    def _require_real_secret_in_production(self) -> "Settings":
        if not self.is_production:
            return self
        secret = self.SECRET_KEY.strip()
        if not secret or secret in INSECURE_SECRET_KEYS or len(secret) < MIN_PRODUCTION_SECRET_LENGTH:
            raise ValueError(
                "Refusing to start: ENVIRONMENT=production requires SECRET_KEY to be a unique, "
                f"random value of at least {MIN_PRODUCTION_SECRET_LENGTH} characters (not the "
                "development default). Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def CORS_ORIGINS_LIST(self) -> list[str]:
        return [o.strip() for o in self.CORS_ALLOWED_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
