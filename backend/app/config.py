from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./monitor.db"
    redis_url: str = "redis://localhost:6379/0"
    admin_api_token: SecretStr = SecretStr("")
    whale_alert_api_key: SecretStr = SecretStr("")
    whale_alert_hourly_limit: int = Field(100, ge=1, le=100000)
    whale_alert_min_usd: int = Field(1000000, ge=100000)
    whale_alert_symbols: str = "btc,eth,usdt,usdc,xrp,trx"
    telegram_enabled: bool = False
    telegram_bot_token: SecretStr = SecretStr("")
    telegram_chat_id: str = ""
    notification_max_attempts: int = Field(8, ge=1, le=30)
    replay_window_seconds: int = Field(300, ge=0, le=300)
    notification_lease_seconds: int = Field(90, ge=45)
    worker_lease_seconds: int = Field(45, ge=30)

    @field_validator("whale_alert_symbols")
    @classmethod
    def validate_symbols(cls, value: str) -> str:
        symbols = [part.strip().lower() for part in value.split(",") if part.strip()]
        if not symbols or any(not s.isalnum() or len(s) > 16 for s in symbols):
            raise ValueError("Provide comma-separated asset symbols")
        return ",".join(dict.fromkeys(symbols))

    @property
    def symbols(self) -> list[str]:
        return self.whale_alert_symbols.split(",")


@lru_cache
def get_settings() -> Settings:
    return Settings()
