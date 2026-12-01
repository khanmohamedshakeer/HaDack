"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for the HaDack API."""

    APP_NAME: str = "HaDack API"
    APP_VERSION: str = "1.0.0"
    APP_TAGLINE: str = "Advanced Android Cybersecurity Research Platform"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # Database connection string; defaults to local SQLite only if unset,
    # while .env.example and docker-compose configure PostgreSQL.
    DATABASE_URL: str = "sqlite:///./hadack_dev.db"

    # Security settings
    SECRET_KEY: str = "dev-only-insecure-change-me-in-production-env"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    INVITATION_TOKEN_EXPIRE_MINUTES: int = 10
    DEVICE_TOKEN_EXPIRE_MINUTES: int = 120

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://hadack.hadack-lab.workers.dev",
    ]

    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 60
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    AUTH_RATE_LIMIT_REQUESTS: int = 15
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Optional initial operator bootstrap
    BOOTSTRAP_ADMIN_EMAIL: str = ""
    BOOTSTRAP_ADMIN_PASSWORD: str = ""
    BOOTSTRAP_ADMIN_NAME: str = "Lead Operator"

    # Public URL for invitation links
    PUBLIC_BASE_URL: str = "http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
