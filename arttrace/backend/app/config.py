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

    # TODO: For production, restrict CORS to the actual frontend domain
    # e.g., "https://arttrace.example.com"
    cors_origins: str = "*"

    # API server host and port (used when running via __main__ or scripts)
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Security and Authentication
    secret_key: str
    encryption_key: str
    access_token_expire_minutes: int = 30
    algorithm: str = "HS256"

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
