from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    app_name: str = "InBody RPG"
    debug: bool = True
    database_url: str = "sqlite:///./inbody_rpg.db"
    timezone: str = "Asia/Seoul"
    rules_path: str = "rules.yaml"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


@lru_cache
def load_rules(rules_path: str | None = None) -> dict[str, Any]:
    """Load game balance and rule definitions from rules.yaml."""
    path = Path(rules_path or get_settings().rules_path)
    if not path.exists():
        raise FileNotFoundError(f"Rules file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid rules format in {path}")
    return data
