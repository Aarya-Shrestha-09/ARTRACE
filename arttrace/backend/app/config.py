"""
ArtTrace application configuration.

Loads settings from environment variables with sensible defaults for development.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # SQLite database URL (relative to the backend/ working directory)
    database_url: str = "sqlite:///./arttrace.db"

    # Directory for uploaded images (relative to backend/ working directory)
    upload_dir: str = "uploads"

    # Maximum upload file size in megabytes
    max_upload_mb: int = 25

    # Websites allowed to call the API from a browser, comma separated. Defaults to
    # local development servers only; set your real frontend's origin in production.
    # "*" (any website) is accepted but not recommended.
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Largest image accepted, in pixels (blocks small files that decode huge)
    max_image_pixels: int = 40_000_000

    # Analyses allowed to run at once, and per-IP uploads per minute
    max_concurrent_analyses: int = 2
    # Uploads allowed to wait for a slot; more get "busy" at once instead of
    # tying up the worker threads every other route needs
    max_queued_analyses: int = 16
    rate_limit_per_minute: int = 10
    # Accounts: new sign-ups per IP, and FAILED sign-ins per email and per IP, a minute.
    # Successful sign-ins are not counted, so a class sharing one network isn't locked out.
    register_per_minute: int = 20
    login_failures_per_email: int = 10
    login_failures_per_ip: int = 30

    # Admin key for listing all reports and managing legacy reports.
    # Empty disables admin access entirely.
    admin_api_key: str = ""

    # Deleted reports are kept here this long so they can be restored
    trash_dir: str = "uploads_trash"
    delete_retention_days: int = 30

    # Private vault: saved images live here, outside the public static folder
    vault_dir: str = "vault"
    session_days: int = 30

    # Interactive API docs (/docs, /redoc, /openapi.json). Off by default so the
    # public site doesn't hand out a map of every route; turn on for local development.
    enable_docs: bool = False

    # API server host and port (used when running via __main__ or scripts)
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    @property
    def max_upload_bytes(self) -> int:
        """Maximum upload size in bytes."""
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse CORS origins into a list."""
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


# Singleton settings instance
settings = Settings()
