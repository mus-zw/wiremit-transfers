"""Application settings, read from environment variables (or a .env file)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # e.g. postgresql://user:password@host:5432/dbname
    # Defaults to empty instead of being required, so a missing setting does
    # not crash the app on import: it still starts, /docs works, and /health
    # reports 503 "database unreachable" (the pool simply cannot connect).
    database_url: str = ""


settings = Settings()
