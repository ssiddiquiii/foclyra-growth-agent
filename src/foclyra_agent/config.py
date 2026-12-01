"""Centralized, type-safe application configuration."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    search_provider: str = "duckduckgo"
    brave_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    classifier_model: str = "qwen3.5:4b"
    drafting_model: str = "qwen3.5:4b"
    database_path: Path = Path("data/leads.db")
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so .env is only parsed once."""
    return Settings()
