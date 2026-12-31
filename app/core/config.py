from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DocVault API"
    app_version: str = "0.1.0"
    environment: str = "development"

    database_url: str="postgresql+asyncpg://neondb_owner:npg_Js6TlUKICg7N@ep-plain-bonus-boh356s5-pooler.c-11.us-east-2.aws.neon.tech/docvault_db?ssl=require"
    secret_key: SecretStr="ne68XSk9_vsTNiFzcEaxRn0XS9CjDa69d340Ex_J-VKYwtPQWXNMfQVWPgZJTimv"
    access_token_expire_minutes: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()