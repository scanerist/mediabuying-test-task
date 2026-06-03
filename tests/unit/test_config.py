from app.config import Settings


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
