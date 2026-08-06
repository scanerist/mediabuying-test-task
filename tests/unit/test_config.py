import pytest
from pydantic import ValidationError

from app.config import (
    AdVantageSettings,
    APISettings,
    CurrencySettings,
    DBSettings,
    Settings,
    WorkerSettings,
)


def test_settings_reads_nested_env(monkeypatch):
    monkeypatch.setenv("EP_DB__HOST", "db-host")
    monkeypatch.setenv("EP_DB__PASSWORD", "secret")
    monkeypatch.setenv("EP_ADVANTAGE__TOKEN", "tok")
    monkeypatch.setenv("EP_CURRENCY__CLICK_SPEND_CURRENCY", "EUR")

    s = Settings()

    assert s.db.host == "db-host"
    assert s.db.password.get_secret_value() == "secret"
    assert s.advantage.token.get_secret_value() == "tok"
    assert s.currency.click_spend_currency == "EUR"
    assert "asyncpg" in s.db.dsn
    assert "secret" in s.db.dsn


def test_secret_not_leaked_in_repr(monkeypatch):
    monkeypatch.setenv("EP_ADVANTAGE__TOKEN", "supersecret")
    s = Settings()
    assert "supersecret" not in repr(s.advantage)


def test_db_port_out_of_range_rejected():
    with pytest.raises(ValidationError):
        DBSettings(port=0)
    with pytest.raises(ValidationError):
        DBSettings(port=70000)


def test_empty_db_identifiers_rejected():
    with pytest.raises(ValidationError):
        DBSettings(host="")
    with pytest.raises(ValidationError):
        DBSettings(user="")


def test_non_positive_intervals_rejected():
    with pytest.raises(ValidationError):
        WorkerSettings(relay_poll_interval_seconds=0)
    with pytest.raises(ValidationError):
        WorkerSettings(relay_batch_size=0)
    with pytest.raises(ValidationError):
        AdVantageSettings(timeout_seconds=-1)
    with pytest.raises(ValidationError):
        APISettings(signature_tolerance_seconds=0)


def test_invalid_currency_rejected():
    with pytest.raises(ValidationError):
        CurrencySettings(click_spend_currency="usd")
    with pytest.raises(ValidationError):
        CurrencySettings(payout_currency="EURO")


def test_advantage_base_url_must_be_http():
    with pytest.raises(ValidationError):
        AdVantageSettings(base_url="ftp://x")


def test_log_level_normalized_and_validated(monkeypatch):
    monkeypatch.setenv("EP_LOG_LEVEL", "debug")
    assert Settings().log_level == "DEBUG"

    monkeypatch.setenv("EP_LOG_LEVEL", "LOUD")
    with pytest.raises(ValidationError):
        Settings()


def test_unknown_ep_variable_rejected(monkeypatch):
    monkeypatch.setenv("EP_RABIT__URL", "amqp://typo")
    with pytest.raises(ValidationError, match="EP_RABIT__URL"):
        Settings()


def test_unknown_ep_field_rejected(monkeypatch):
    monkeypatch.setenv("EP_DB__HSOT", "typo")
    with pytest.raises(ValidationError, match="EP_DB__HSOT"):
        Settings()


def test_require_secrets_lists_missing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # локальный .env не должен подмешивать секреты
    s = Settings()
    with pytest.raises(RuntimeError) as e:
        s.require_secrets("db.password", "api.signing_secret")
    assert "EP_DB__PASSWORD" in str(e.value)
    assert "EP_API__SIGNING_SECRET" in str(e.value)


def test_require_secrets_passes_when_set(monkeypatch):
    monkeypatch.setenv("EP_DB__PASSWORD", "x")
    monkeypatch.setenv("EP_API__SIGNING_SECRET", "y")
    Settings().require_secrets("db.password", "api.signing_secret")
