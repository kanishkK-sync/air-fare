"""Application settings loaded from environment variables."""

import json
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = (PROJECT_ROOT / "backend" / "vayuindex.db").as_posix()


def normalize_database_url(raw_url: str | None) -> str:
    """Normalize local SQLite fallback and postgres:// -> postgresql+psycopg:// for Neon/SQLAlchemy."""
    url = (raw_url or "").strip()
    if not url:
        return f"sqlite:///{DEFAULT_DB_PATH}"
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def parse_cors_origins(raw_origins: str | list[str]) -> list[str]:
    """Parse CORS_ORIGINS from comma-separated string or JSON list."""
    if isinstance(raw_origins, list):
        return [o.strip() for o in raw_origins if str(o).strip()]
    text = (raw_origins or "").strip()
    if not text:
        return ["http://127.0.0.1:5173", "http://localhost:5173"]
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(o).strip() for o in parsed if str(o).strip()]
        except json.JSONDecodeError:
            pass
    return [o.strip() for o in text.split(",") if o.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = f"sqlite:///{DEFAULT_DB_PATH}"
    scraper_mode: str = "replay"
    scrape_interval_minutes: int = 360
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    cron_secret: str = ""
    serpapi_api_key: str = ""
    serpapi_max_routes: int = 4
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "gemma3:4b"

    @property
    def effective_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def cors_origins_list(self) -> list[str]:
        return parse_cors_origins(self.cors_origins)


settings = Settings()
