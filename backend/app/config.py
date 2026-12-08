"""
Typed settings (env vars / .env). In production the app refuses to start with unsafe
values ("fail closed") instead of silently running with a weak secret or demo settings.
"""
from functools import cached_property
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-secret-change-me-in-production-please-32b"
DEMO_DOMAIN = "demo.edu"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "production"] = "development"
    database_url: str = "sqlite:///./campusconnect.db"

    jwt_secret: str = DEV_JWT_SECRET
    jwt_expire_hours: int = 24
    jwt_issuer: str = "campusconnect"

    university_name: str = "Demo University"
    university_domain: str = DEMO_DOMAIN

    # console: codes are printed to the server log (local dev only). smtp: real email.
    email_backend: Literal["console", "smtp"] = "console"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = ""

    verify_code_ttl_minutes: int = 10
    verify_max_attempts: int = 5
    resend_cooldown_seconds: int = 60
    resend_max_per_hour: int = 5
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    rate_limit_enabled: bool = True

    cors_origins: str = "http://localhost:5173"
    ai_mode: str = "auto"
    app_timezone: str = "Asia/Kolkata"   # used for deadlines ("today" at the university)
    # Moderators: comma-separated emails. Config, not a DB flag, so no API bug can make
    # someone an admin; an admin only sees their own university's reports.
    admin_emails: str = ""
    github_token: str = ""                # optional; raises GitHub's limit from 60 to 5,000 req/h

    def is_admin_email(self, email: str) -> bool:
        return email.lower() in {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @field_validator("app_timezone")
    @classmethod
    def _valid_tz(cls, v: str) -> str:
        from zoneinfo import ZoneInfo
        ZoneInfo(v)  # raises for unknown zones -> clear startup error
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @cached_property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @cached_property
    def sqlalchemy_url(self) -> str:
        # Neon/Heroku-style URLs default to psycopg2, which we don't install; use psycopg 3.
        url = self.database_url
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @model_validator(mode="after")
    def _production_must_be_safe(self):
        if not self.is_production:
            return self
        problems = []
        if self.jwt_secret == DEV_JWT_SECRET or len(self.jwt_secret) < 32:
            problems.append("JWT_SECRET must be set to a random string of at least 32 characters")
        if self.email_backend != "smtp":
            problems.append("EMAIL_BACKEND must be 'smtp' (console mode would let anyone verify any email)")
        elif not (self.smtp_user and self.smtp_password and self.email_from):
            problems.append("SMTP_USER, SMTP_PASSWORD and EMAIL_FROM are required for EMAIL_BACKEND=smtp")
        origins = self.cors_origin_list
        if not origins or any(o == "*" or "localhost" in o or "127.0.0.1" in o for o in origins):
            problems.append("CORS_ORIGINS must list your real frontend URL(s), without localhost or *")
        if not self.university_domain or self.university_domain == DEMO_DOMAIN:
            problems.append("UNIVERSITY_DOMAIN must be your real university email domain, not demo.edu")
        if self.sqlalchemy_url.startswith("sqlite"):
            problems.append("DATABASE_URL must point to PostgreSQL (SQLite files are wiped on free hosts)")
        if problems:
            raise ValueError("Unsafe production configuration:\n  - " + "\n  - ".join(problems))
        return self


settings = Settings()

# Short aliases used around the codebase
DATABASE_URL = settings.sqlalchemy_url
CORS_ORIGINS = settings.cors_origin_list
AI_MODE = settings.ai_mode
