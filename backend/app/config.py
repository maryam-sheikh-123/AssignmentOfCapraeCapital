"""Application configuration with environment overrides."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Runtime settings supporting SQLite locally and PostgreSQL/Redis in production."""

    app_name: str = "DealScout AI — Lead Verification & Intelligence"
    app_version: str = "1.0.0"
    database_url: str = f"sqlite:///{(BASE_DIR / 'dealscout.db').as_posix()}"
    redis_url: str | None = None
    cache_ttl_seconds: int = 3600
    scrape_timeout_seconds: float = 8.0
    max_concurrent_scrapes: int = 5
    sample_csv_path: str = str(PROJECT_ROOT / "data" / "sample_leads.csv")
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
