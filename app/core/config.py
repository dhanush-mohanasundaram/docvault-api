from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DocVault API"
    app_version: str = "0.1.0"
    environment: str = "development"

    database_url: str
    secret_key: SecretStr
    access_token_expire_minutes: int = 30

    # NVIDIA NIM configuration
    nvidia_api_key: SecretStr | None = None
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_model: str = "nvidia/nemotron-3-super-120b-a12b"
    nvidia_timeout_seconds: float = 60.0
    nvidia_max_retries: int = 2

    # AI document processing limits
    ai_max_document_chars: int = 100_000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()