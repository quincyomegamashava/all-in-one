from functools import lru_cache
from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    secret_key: str = "change-me-to-a-long-random-string"
    database_url: str = "postgresql+psycopg://allinone:allinone@localhost:5432/allinone"
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:3000"
    app_base_url: str = "http://localhost:3000"

    organisation_name: str = "Simone"
    admin_email: str = ""
    admin_name: str = "Quincy Mashava"
    admin_password: str = ""
    seed_demo: bool = False

    ai_provider: str = "mock"
    caimex_api_key: str = ""
    caimex_base_url: str = "https://api.caimex.ai/v1"
    caimex_model: str = "caimex/auto"
    ai_fallback_provider: str = ""
    openai_compatible_base_url: str = ""
    openai_compatible_api_key: str = ""
    openai_compatible_model: str = ""
    ai_monthly_budget_usd: Decimal = Decimal("25")
    ai_daily_request_limit: int = 200

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_tls: bool = True

    session_idle_minutes: int = 720
    session_days: int = 14

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
