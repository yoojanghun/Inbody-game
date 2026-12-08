from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.domain.rules_config import RulesConfig


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    app_name: str = "InBody RPG"
    environment: str = "development"
    debug: bool = True
    database_url: str = "sqlite:///./inbody_rpg.db"
    timezone: str = "Asia/Seoul"
    rules_path: str = "rules.yaml"

    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8501"]
    scheduler_enabled: bool = False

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
def get_rules(rules_path: str | None = None) -> RulesConfig:
    """Load and validate rules.yaml into a typed RulesConfig."""
    path = Path(rules_path or get_settings().rules_path)
    if not path.exists():
        raise FileNotFoundError(f"Rules file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return RulesConfig.from_dict(raw)
