"""Application configuration loaded from .env file (takes priority over OS env vars)."""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
import json
from pathlib import Path

# Resolve .env path relative to this file's parent (project root)
_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=True,
        # .env file values take priority over OS environment variables
        extra="ignore",
    )

    # Application
    APP_NAME: str = "VideoGPT"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Database
    DATABASE_URL: str = "postgresql://videogpt:videogpt_password@localhost:5432/videogpt"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT
    JWT_SECRET_KEY: str = "your-super-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-3.5-turbo"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-ada-002"

    # ChromaDB
    CHROMA_PERSIST_DIRECTORY: str = "./chroma_data"

    # Celery - set to False to use thread-based fallback (recommended on Windows)
    USE_CELERY: bool = False

    # Whisper
    WHISPER_MODEL: str = "base"

    # CORS
    CORS_ORIGINS: str = '["http://localhost:3000","http://localhost:8000"]'

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from JSON string."""
        try:
            return json.loads(self.CORS_ORIGINS)
        except (json.JSONDecodeError, TypeError):
            return ["http://localhost:3000", "http://localhost:8000"]


# Load settings, explicitly reading .env to override any stale OS env vars
def _load_settings() -> Settings:
    """Load settings from .env file, giving .env values priority."""
    from dotenv import dotenv_values

    env_overrides = dotenv_values(str(_ENV_FILE))
    return Settings(**{k: v for k, v in env_overrides.items() if v is not None})


settings = _load_settings()
