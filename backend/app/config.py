"""Application settings, read from environment variables (and an optional .env file).

Every setting has a safe default so the app runs locally with zero configuration:
writes and the admin console stay disabled until API_KEY / ADMIN_PASSWORD are set,
and the AI assistant answers from retrieval alone until ANTHROPIC_API_KEY is set.
"""

from __future__ import annotations

import secrets
from functools import cached_property
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent

VERSION = "3.0.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = "development"

    # --- storage -----------------------------------------------------------
    database_url: str = ""
    db_path: Path | None = Field(default=None, description="Legacy: path to a SQLite file")
    content_dir: Path = BACKEND_DIR / "content"
    frontend_dist: Path = REPO_DIR / "frontend" / "dist"

    # --- auth --------------------------------------------------------------
    api_key: str | None = Field(default=None, description="X-API-Key for scripts and automations")
    admin_password: str | None = Field(default=None, description="Password for the admin console")
    secret_key: str | None = Field(default=None, description="JWT signing key")
    token_ttl_minutes: int = 12 * 60

    # --- integrations ------------------------------------------------------
    github_token: str | None = None
    github_username: str | None = None

    anthropic_api_key: str | None = None
    assistant_model: str = "claude-opus-5-5"
    assistant_max_tokens: int = 4096
    assistant_enabled: bool = True

    # --- http --------------------------------------------------------------
    cors_origins: str = "*"

    # --- rate limits (requests per window, per client IP) ------------------
    contact_limit_per_hour: int = 5
    chat_limit_per_hour: int = 30
    login_limit_per_15min: int = 10
    view_limit_per_minute: int = 60

    @model_validator(mode="after")
    def _derive(self) -> Settings:
        if not self.database_url:
            path = self.db_path or (BACKEND_DIR / "data" / "personal.db")
            self.database_url = f"sqlite:///{Path(path).resolve().as_posix()}"
        if self.database_url.startswith("postgres://"):
            # Heroku/Render style URLs; SQLAlchemy wants the explicit driver.
            self.database_url = "postgresql+psycopg://" + self.database_url[len("postgres://") :]
        elif self.database_url.startswith("postgresql://"):
            self.database_url = "postgresql+psycopg://" + self.database_url[len("postgresql://") :]
        return self

    @cached_property
    def jwt_secret(self) -> str:
        # Without SECRET_KEY a random key is used: admin sessions end on restart.
        return self.secret_key or secrets.token_urlsafe(48)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def assistant_uses_llm(self) -> bool:
        return bool(self.assistant_enabled and self.anthropic_api_key)

    @property
    def admin_configured(self) -> bool:
        return bool(self.admin_password or self.api_key)
