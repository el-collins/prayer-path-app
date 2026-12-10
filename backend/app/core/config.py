from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "PrayerPath"
    api_v1_prefix: str = "/api/v1"
    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://postgres:postgres@localhost:5432/prayerpath"
    )
    redis_url: SecretStr = SecretStr("redis://localhost:6379/0")
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8081"]
    dependency_timeout_seconds: int = Field(default=2, ge=1, le=10)
    firebase_project_id: str = ""
    firebase_service_account_json: SecretStr = SecretStr("")
    r2_account_id: str = ""
    r2_endpoint_url: str = ""
    r2_bucket_name: str = ""
    r2_access_key_id: SecretStr = SecretStr("")
    r2_secret_access_key: SecretStr = SecretStr("")
    max_upload_size_mb: int = Field(default=50, ge=1, le=100)
    programme_max_days: int = Field(default=30, ge=1, le=30)
    programme_max_prayers_per_day: int = Field(default=10, ge=1, le=10)
    programme_batch_size: int = Field(default=5, ge=1, le=30)
    extraction_max_pages: int = Field(default=100, ge=1, le=500)
    ocr_language: str = Field(default="eng", pattern=r"^[a-z]{3}(\+[a-z]{3})*$")
    ai_provider: str = ""
    ai_model: str = ""
    ai_api_key: SecretStr = SecretStr("")
    ai_extraction_endpoint: str = ""
    log_level: str = "INFO"
    rate_limit_enabled: bool = False
    rate_limit_per_minute: int = Field(default=120, ge=1)

    @field_validator("api_v1_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        if not value.startswith("/") or value.endswith("/"):
            raise ValueError("API prefix must start with / and have no trailing slash")
        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must use postgresql+psycopg://")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
