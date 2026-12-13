import os
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    if os.environ.get("VERCEL") and url.startswith("sqlite:///./"):
        url = "sqlite:////tmp/productivity_os.db"
    return url


DEFAULT_MASTER_TIMETABLE = str(Path(__file__).resolve().parent.parent / "data" / "master_timetable.xlsx")


class Settings(BaseSettings):
    app_name: str = "Personal Productivity OS"
    database_url: str = "sqlite:///./productivity_os.db"
    master_timetable_path: str = DEFAULT_MASTER_TIMETABLE
    missed_grace_minutes: int = 15
    secret_key: str = "dev-secret-key-change-in-production-min-32-chars"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days
    cors_origins: str = "*"
    owner_email: str = ""
    owner_password: str = ""
    owner_name: str = "Manish"
    owner_timezone: str = "Asia/Kolkata"
    cron_secret: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def effective_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
