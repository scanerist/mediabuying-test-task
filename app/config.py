import logging
import os
from functools import lru_cache
from typing import Annotated

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
NonEmptyStr = Annotated[str, Field(min_length=1)]

LOG_LEVELS = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}


class DBSettings(BaseModel):
    host: NonEmptyStr = "postgres"
    port: int = Field(default=5432, ge=1, le=65535)
    user: NonEmptyStr = "event_processor"
    password: SecretStr = SecretStr("")
    name: NonEmptyStr = "event_processor"

    @property
    def dsn(self) -> str:
        return (
            f"postgresql+asyncpg://{self.user}:{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.name}"
        )


class APISettings(BaseModel):
    signing_secret: SecretStr = SecretStr("")
    signature_tolerance_seconds: int = Field(default=300, gt=0)


class RabbitSettings(BaseModel):
    url: SecretStr = SecretStr("amqp://guest:guest@rabbitmq:5672/")
    delivery_queue: NonEmptyStr = "advantage.delivery"


class AdVantageSettings(BaseModel):
    base_url: str = Field(default="https://my.advantage.com/api/v3/click/", pattern=r"^https?://")
    token: SecretStr = SecretStr("")
    timeout_seconds: float = Field(default=10.0, gt=0)


class CurrencySettings(BaseModel):
    click_spend_currency: Currency = "USD"
    payout_currency: Currency = "USD"


class WorkerSettings(BaseModel):
    relay_poll_interval_seconds: float = Field(default=1.0, gt=0)
    relay_batch_size: int = Field(default=100, ge=1)
    reconciler_interval_seconds: float = Field(default=60.0, gt=0)
    reconciler_stuck_after_seconds: int = Field(default=300, ge=1)
    joinable_batch_size: int = Field(default=500, ge=1)
    metrics_interval_seconds: float = Field(default=60.0, gt=0)
    alert_after_attempts: int = Field(default=10, ge=1)


_ENV_GROUPS: dict[str, type[BaseModel]] = {
    "db": DBSettings,
    "api": APISettings,
    "rabbit": RabbitSettings,
    "advantage": AdVantageSettings,
    "currency": CurrencySettings,
    "worker": WorkerSettings,
}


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

    @field_validator("log_level")
    @classmethod
    def _normalize_log_level(cls, value: str) -> str:
        upper = value.upper()
        if upper not in LOG_LEVELS:
            raise ValueError(f"log_level must be one of {sorted(LOG_LEVELS)}, got {value!r}")
        return upper

    @model_validator(mode="after")
    def _reject_unknown_ep_vars(self) -> "Settings":
        # extra='ignore' молча глотает опечатки вроде EP_RABIT__URL;
        # поэтому все EP_-переменные окружения сверяются со схемой явно
        for key in os.environ:
            if not key.upper().startswith("EP_"):
                continue
            rest = key[3:].lower()
            if rest == "log_level":
                continue
            group, sep, field = rest.partition("__")
            model = _ENV_GROUPS.get(group)
            if model is None or not sep or field not in model.model_fields:
                known = ", ".join(f"EP_{g.upper()}__*" for g in _ENV_GROUPS)
                raise ValueError(
                    f"unknown configuration variable {key}; known: {known}, EP_LOG_LEVEL"
                )
        return self

    def require_secrets(self, *paths: str) -> None:
        """Fail fast при старте сервиса, если обязательный секрет пуст."""
        missing = []
        for path in paths:
            obj = self
            *groups, field = path.split(".")
            for group in groups:
                obj = getattr(obj, group)
            value: SecretStr = getattr(obj, field)
            if not value.get_secret_value():
                missing.append(f"EP_{path.upper().replace('.', '__')}")
        if missing:
            raise RuntimeError(f"missing required secrets: {', '.join(missing)}")


def setup_logging() -> None:
    logging.basicConfig(
        level=get_settings().log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
