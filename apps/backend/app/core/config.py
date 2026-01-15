"""Application configuration."""

import json
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = (
        "postgresql+asyncpg://agentmon:agentmon_secret@localhost:5432/agentmon"
    )

    # Security
    secret_key: str = "your-super-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 24 hours

    # CORS
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    # LLM Provider Configuration (optional for augmentation)
    # OpenRouter (recommended - access to multiple models)
    openrouter_api_key: str | None = None
    # OpenAI (alternative)
    openai_api_key: str | None = None
    openai_base_url: str | None = None

    # Search API Configuration
    # Brave Search API (recommended for web search)
    # Get your API key at: https://brave.com/search/api/
    brave_api_key: str | None = None

    # Augmentation settings
    summary_max_length: int = 500
    summary_use_llm: bool = False  # Set to True to use LLM for summaries

    class Config:
        env_file = ".env"
        extra = "ignore"

        @classmethod
        def parse_env_var(cls, field_name: str, raw_val: str):
            if field_name == "cors_origins":
                try:
                    return json.loads(raw_val)
                except json.JSONDecodeError:
                    return [s.strip() for s in raw_val.split(",")]
            return raw_val


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
