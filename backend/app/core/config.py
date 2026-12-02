from functools import lru_cache

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables (and a local .env file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=True)

    APP_NAME: str = "Project Management Platform"
    ENVIRONMENT: str = "development"
    # Optional override (DEBUG, INFO, ...). Defaults to DEBUG in development, INFO otherwise.
    LOG_LEVEL: str | None = None

    DATABASE_URL: str = Field(
        default="postgresql+psycopg2://pmp_user:pmp_password@localhost:5432/pmp_db"
    )

    SECRET_KEY: str = "change-me-to-a-long-random-string"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # bcrypt cost factor (work factor = 2**rounds). Lower only for tests.
    BCRYPT_ROUNDS: int = Field(default=12, ge=4, le=15)

    # Comma-separated list of allowed origins, parsed by CORS_ORIGINS_LIST.
    CORS_ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def CORS_ORIGINS_LIST(self) -> list[str]:
        return [o.strip() for o in self.CORS_ALLOWED_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
