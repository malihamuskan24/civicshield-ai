from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    APP_NAME: str = "CivicShield AI"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+psycopg://civicshield:civicshield_dev@localhost:5433/civicshield"

    JWT_SECRET_KEY: str = "change-this-hackathon-secret-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_MB: int = 10

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_VL_MODEL: str = "qwen3-vl"
    OLLAMA_TIMEOUT_SECONDS: float = 90.0
    OLLAMA_IMAGE_MAX_DIM: int = 768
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
    def upload_path(self) -> Path:
        return Path(self.UPLOAD_DIR)


@lru_cache
def get_settings() -> Settings:
    return Settings()
