"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def normalize_database_url(raw_url: str) -> str:
    """Ensure PostgreSQL URLs default to the psycopg v3 driver when driver is omitted."""
    cleaned = raw_url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    """Runtime settings for the EnquiryOS API."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"
    default_timezone: str = "Asia/Dubai"
    enable_external_sends: bool = False

    model_provider: Literal["mock", "groq"] = "mock"
    model_timeout_seconds: float = Field(default=20.0, gt=0.0)
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"

    database_url: str = "postgresql+psycopg://enquiryos:enquiryos@localhost:5432/enquiryos"

    auth_secret_key: str = "change-me-in-local-dev"
    session_cookie_name: str = "enquiryos_session"
    session_cookie_secure: bool = False
    access_token_ttl_minutes: int = Field(default=60, ge=5, le=10080)

    s3_endpoint_url: str = "http://localhost:9000"
    s3_bucket_name: str = "enquiryos-private"
    local_storage_dir: Path = PROJECT_ROOT / ".local_storage"
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    embedding_model_name: str = "BAAI/bge-m3"
    embedding_dimension: int = Field(default=1024, ge=64, le=2000)
    reranker_model_name: str = "BAAI/bge-reranker-v2-m3"
    rag_backend: Literal["deterministic", "local_bge"] = "deterministic"

    # Module 06 multimodal STT, channels, and worker settings
    stt_backend: Literal["mock", "faster_whisper"] = "mock"
    whisper_model_size: str = "small"
    whisper_compute_type: str = "int8"
    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    gmail_refresh_token: str = ""
    gmail_mailbox_address: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_access_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_phone_number_id: str = ""
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    celery_task_always_eager: bool = True

    products_csv_path: Path = PROJECT_ROOT / "fixtures" / "products.csv"
    enquiries_fixture_path: Path = PROJECT_ROOT / "fixtures" / "enquiries.json"
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_db_url(cls, value: object) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("database_url must be a non-empty connection string.")
        return normalize_database_url(value)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()
