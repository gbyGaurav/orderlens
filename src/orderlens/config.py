"""OrderLens configuration via pydantic-settings."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server settings
    host: str = "0.0.0.0"
    port: int = 8000
    env: str = "development"

    # Factory identity
    factory_name: str = "Sample Factory"

    # Database and seed storage
    db_path: str = "orderlens.db"
    seed_dir: str = "data/seed"

    # Optional LLM settings
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    llm_timeout_seconds: float = 15.0
    llm_max_retries: int = 2

    # Rate limiting middleware
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60

    @property
    def seed_dir_path(self) -> Path:
        return Path(self.seed_dir)

    @property
    def db_path_obj(self) -> Path:
        return Path(self.db_path)


# Cached global settings instance
settings = Settings()
