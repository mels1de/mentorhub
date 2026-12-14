import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings, get_settings

STRONG_SECRET = "x" * 32


def make_settings(**kwargs: object) -> Settings:
    # _env_file=None: tests must not depend on a developer's local .env.
    return Settings(_env_file=None, **kwargs)  # type: ignore[arg-type]


def test_defaults_are_usable_locally() -> None:
    settings = make_settings()

    assert settings.environment == "local"
    assert settings.postgres_port == 15432


def test_env_var_overrides_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_PORT", "5432")

    settings = make_settings()

    assert settings.postgres_host == "db"
    assert settings.postgres_port == 5432


def test_invalid_port_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_PORT", "70000")

    with pytest.raises(ValidationError, match="postgres_port"):
        make_settings()


def test_secrets_are_hidden_in_repr_and_dump() -> None:
    settings = make_settings(postgres_password=SecretStr("p4ss-w0rd"))

    assert "p4ss-w0rd" not in repr(settings)
    assert "p4ss-w0rd" not in str(settings.model_dump())


def test_database_url_escapes_special_characters() -> None:
    settings = make_settings(postgres_password=SecretStr("p@ss:w/rd"))

    assert settings.database_url == (
        "postgresql+asyncpg://mentorhub:p%40ss%3Aw%2Frd@localhost:15432/mentorhub"
    )


def test_production_refuses_default_secret_key() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        make_settings(environment="production")


def test_production_refuses_debug() -> None:
    with pytest.raises(ValidationError, match="DEBUG"):
        make_settings(environment="production", secret_key=SecretStr(STRONG_SECRET), debug=True)


def test_production_accepts_secure_config() -> None:
    settings = make_settings(environment="production", secret_key=SecretStr(STRONG_SECRET))

    assert settings.environment == "production"


def test_get_settings_is_cached() -> None:
    get_settings.cache_clear()

    assert get_settings() is get_settings()


def test_broker_url_escapes_special_characters() -> None:
    settings = make_settings(rabbitmq_password=SecretStr("p@ss/w:rd"))

    assert settings.celery_broker_url == "amqp://mentorhub:p%40ss%2Fw%3Ard@localhost:15672//"


def test_cache_and_task_results_use_separate_redis_dbs() -> None:
    settings = make_settings(redis_host="redis", redis_port=6379)

    assert settings.redis_url == "redis://redis:6379/0"
    assert settings.celery_result_backend_url == "redis://redis:6379/1"


def test_captcha_provider_without_keys_fails_fast() -> None:
    with pytest.raises(ValidationError, match="CAPTCHA_SITE_KEY"):
        make_settings(captcha_provider="recaptcha", captcha_site_key="only-the-site-key")


def test_production_refuses_turnstile_test_keys() -> None:
    keys = {
        "captcha_provider": "turnstile",
        "captcha_site_key": "1x00000000000000000000AA",
        "captcha_secret_key": SecretStr("1x0000000000000000000000000000000AA"),
    }

    assert make_settings(**keys).captcha_uses_test_keys
    with pytest.raises(ValidationError, match="test keys"):
        make_settings(environment="production", secret_key=SecretStr(STRONG_SECRET), **keys)
