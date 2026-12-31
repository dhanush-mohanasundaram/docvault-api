from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DocVault API"
    app_version: str = "0.1.0"
    environment: str = "development"
    database_url: str="postgresql://neondb_owner:npg_Js6TlUKICg7N@ep-plain-bonus-boh356s5-pooler.c-11.us-east-2.aws.neon.tech/docvault_db?sslmode=require&channel_binding=require"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()