from functools import lru_cache

from pydantic import field_validator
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

    # Notifications (Sprint 9 — valeurs par défaut sûres, aucun appel réseau au démarrage)
    smtp_host: str = ""
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_tls: bool = False
    mail_from: str = ""

    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    telegram_mode: str = "polling"
    telegram_webhook_secret: str = ""
 
    whatsapp_mode: str = "simulated"
    whatsapp_token: str = ""
    whatsapp_phone_id: str = ""
    whatsapp_template_name: str = ""

    notifications_enabled: bool = False
    reminder_check_interval_minutes: int = 60

    # Connecteur Claude MCP (Sprint 11 — valeurs par défaut sûres)
    mcp_enabled: bool = False
    mcp_public_base_url: str = ""
    mcp_oauth_issuer: str = ""
    mcp_token_ttl_minutes: int = 60
    mcp_rate_limit_per_minute: int = 30

    @field_validator("telegram_bot_token", mode="before")
    @classmethod
    def _strip_telegram_token(cls, v: object) -> str:
        return str(v).strip() if v is not None else ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
