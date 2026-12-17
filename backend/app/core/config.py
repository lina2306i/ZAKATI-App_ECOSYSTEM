from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Zakati"
    app_env: str = "development"
    secret_key: str = "change-me-to-a-long-random-string"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    database_url: str = "postgresql+asyncpg://zakati:zakati@localhost:5432/zakati"
    database_url_sync: str = "postgresql://zakati:zakati@localhost:5432/zakati"
    redis_url: str = "redis://localhost:6379/0"

    zakati_api_base_url: str = "https://lina2306i.github.io/zakati-api"
    zakati_default_hijri_year: int = 1448
    zakati_default_country: str = "tn"

    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
