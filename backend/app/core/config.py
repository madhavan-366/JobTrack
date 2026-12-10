"""Environment-driven application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = BACKEND_ROOT / ".env"


class Settings(BaseSettings):
    """Typed runtime settings loaded from environment variables or backend/.env."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH) if ENV_FILE_PATH.exists() else ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_name: str = "JobTrack API"
    app_version: str = "0.1.0"
    debug: bool = False
    log_level: str = "INFO"

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )

    # Supabase PostgreSQL & Auth/Storage
    database_url: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    supabase_resume_bucket: str = "resumes"

    # Google Gemini API (Official Google Gen AI SDK ONLY)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # API Rate Limiting & Redis / Upstash
    rate_limit_requests_per_minute: int = 60
    redis_url: str = ""

    # Background ATS Sync & Cron Security
    ats_sync_boards: str = ""
    ats_sync_interval_minutes: int = 360
    enable_background_scheduler: bool = False
    cron_secret: str = ""

    # Email Notifications (never sends real emails unless verified & configured)
    email_provider: Literal["none", "resend", "smtp"] = "none"
    email_verified: bool = False
    email_from_address: str = ""
    resend_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Support comma-separated CORS origins in environment variables."""
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                parsed = json.loads(stripped)
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    @property
    def parsed_ats_sync_boards(self) -> list[tuple[str, str]]:
        """Parse comma-separated `provider:board_token` entries safely."""
        entries: list[tuple[str, str]] = []
        for raw in self.ats_sync_boards.split(","):
            item = raw.strip()
            if not item or ":" not in item:
                continue
            provider, token = item.split(":", 1)
            provider = provider.strip().lower()
            token = token.strip()
            if provider in {"greenhouse", "lever"} and token:
                entries.append((provider, token))
        return entries

    @property
    def normalized_database_url(self) -> str:
        """Ensure SQLAlchemy uses the installed psycopg v3 driver."""
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def is_database_configured(self) -> bool:
        return bool(self.database_url.strip())

    @property
    def is_supabase_configured(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_anon_key.strip())

    @property
    def is_supabase_admin_configured(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_service_role_key.strip())

    @property
    def is_auth_verifier_configured(self) -> bool:
        return bool(self.supabase_url.strip() or self.supabase_jwt_secret.strip())

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def is_redis_configured(self) -> bool:
        return bool(self.redis_url.strip())

    @property
    def is_email_ready(self) -> bool:
        if not self.email_verified or not self.email_from_address.strip():
            return False
        if self.email_provider == "resend":
            return bool(self.resend_api_key.strip())
        if self.email_provider == "smtp":
            return bool(self.smtp_host.strip())
        return False


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
