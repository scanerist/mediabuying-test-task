from functools import lru_cache

from pydantic import BaseModel, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DBSettings(BaseModel):
    host: str = "postgres"
    port: int = 5432
    user: str = "event_processor"
    password: SecretStr = SecretStr("")
    name: str = "event_processor"

    @property
    def dsn(self) -> str:
        return (
            f"postgresql+asyncpg://{self.user}:{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.name}"
        )


class APISettings(BaseModel):
    signing_secret: SecretStr = SecretStr("")
    signature_tolerance_seconds: int = 300


class RabbitSettings(BaseModel):
    url: SecretStr = SecretStr("amqp://guest:guest@rabbitmq:5672/")
    delivery_queue: str = "advantage.delivery"


class AdVantageSettings(BaseModel):
    base_url: str = "https://my.advantage.com/api/v3/click/"
    token: SecretStr = SecretStr("")
    timeout_seconds: float = 10.0


class CurrencySettings(BaseModel):
    click_spend_currency: str = "USD"
    payout_currency: str = "USD"


class WorkerSettings(BaseModel):
    relay_poll_interval_seconds: float = 1.0
    relay_batch_size: int = 100
    reconciler_interval_seconds: float = 60.0
    reconciler_stuck_after_seconds: int = 300
    joinable_batch_size: int = 500
    metrics_interval_seconds: float = 60.0
    alert_after_attempts: int = 10


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="EP_",
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    db: DBSettings = DBSettings()
    api: APISettings = APISettings()
    rabbit: RabbitSettings = RabbitSettings()
    advantage: AdVantageSettings = AdVantageSettings()
    currency: CurrencySettings = CurrencySettings()
    worker: WorkerSettings = WorkerSettings()
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
