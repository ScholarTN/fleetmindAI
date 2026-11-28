from functools import cached_property
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App
    APP_NAME: str = "FleetMind AI"
    VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "production", "testing"] = "development"
    DEBUG: bool = False
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://fleetmind:fleetmind_dev@localhost:5433/fleetmind"

    # Redis (optional — an in-memory cache is used when unreachable)
    REDIS_URL: str = "redis://localhost:6379"
    CACHE_TTL_SECONDS: int = 30

    # Auth
    SECRET_KEY: str = "dev_secret_key_change_in_production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # AI provider. "auto" picks the first provider that has credentials,
    # falling back to the built-in offline engine so demos never break.
    LLM_PROVIDER: Literal["auto", "groq", "openai", "ollama", "offline"] = "auto"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"
    LLM_TIMEOUT_SECONDS: float = 45.0

    # Knowledge base
    KNOWLEDGE_DIR: str = "data/knowledge"
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 20

    # Live fleet simulation (moves in-transit trucks along their routes)
    SIMULATION_ENABLED: bool = True
    SIMULATION_INTERVAL_SECONDS: float = 5.0
    SIMULATION_SPEED_MULTIPLIER: float = 60.0  # 1 real second = 60 simulated seconds

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    @cached_property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


settings = Settings()
