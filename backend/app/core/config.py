from functools import cached_property
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "dev_secret_key_change_in_production"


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
    SECRET_KEY: str = DEFAULT_SECRET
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

    # Directory with the built frontend; when set, the API also serves the SPA
    STATIC_DIR: str = ""

    @field_validator("DATABASE_URL")
    @classmethod
    def async_driver(cls, v: str) -> str:
        """Accept plain postgres:// URLs (as given by Render, Heroku, Railway …)."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+asyncpg://" + v[len(prefix):]
        return v

    # Login brute-force protection
    LOGIN_MAX_ATTEMPTS: int = 10
    LOGIN_WINDOW_SECONDS: int = 300

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    def validate_for_production(self) -> None:
        """Refuse to start a production server with unsafe defaults."""
        if not self.is_production:
            return
        problems = []
        if self.SECRET_KEY == DEFAULT_SECRET or len(self.SECRET_KEY) < 32:
            problems.append("SECRET_KEY must be set to a random string of at least 32 characters")
        if self.DEBUG:
            problems.append("DEBUG must be false")
        if "fleetmind_dev" in self.DATABASE_URL:
            problems.append("the default database password must be changed")
        if problems:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


settings = Settings()
