from functools import lru_cache
from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    APP_NAME: str = "CivicShield AI"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Legacy DATABASE_URL remains supported for existing deployments. New
    # configuration should use the DB_* variables below.
    DATABASE_URL: str | None = None
    DB_HOST: str = "localhost"
    DB_PORT: int = 5433
    DB_NAME: str = "civicshield"
    DB_USER: str = "civicshield"
    DB_PASSWORD: str = "civicshield_dev"

    JWT_SECRET_KEY: str = "change-this-hackathon-secret-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720

    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174"
    )
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_MB: int = 10

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_VL_MODEL: str = "qwen3-vl"
    OLLAMA_TIMEOUT_SECONDS: float = 90.0
    OLLAMA_IMAGE_MAX_DIM: int = 768
    AI_PROVIDER: str = "ollama"
    AI_FALLBACK_ENABLED: bool = True
    AI_CLOUD_CONSENT_ENABLED: bool = False
    AI_REQUEST_RETRIES: int = 1
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = ""
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta"
    E5_MODEL_NAME: str = "intfloat/multilingual-e5-small"

    DUPLICATE_RADIUS_METERS: float = 300.0
    DUPLICATE_SIMILARITY_THRESHOLD: float = 0.80

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        from sqlalchemy.engine import URL

        return URL.create(
            "postgresql+psycopg",
            username=self.DB_USER,
            password=self.DB_PASSWORD,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        ).render_as_string(hide_password=False)

    @property
    def upload_path(self) -> Path:
        return Path(self.UPLOAD_DIR)

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            if (
                self.JWT_SECRET_KEY in {"change-this-hackathon-secret-key", "replace-with-a-random-secret-at-least-32-characters"}
                or "replace-with" in self.JWT_SECRET_KEY.lower()
                or len(self.JWT_SECRET_KEY) < 32
            ):
                raise ValueError("A strong JWT_SECRET_KEY of at least 32 characters is required in production.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
