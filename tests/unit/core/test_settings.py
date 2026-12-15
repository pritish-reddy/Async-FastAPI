from pathlib import Path

import pytest
from pydantic import ValidationError

from api_course.config import get_settings

DATABASE_URL = "postgresql+psycopg://shop:test-db-password@localhost/shop"
JWT_SECRET = "test-only-environment-signing-secret"
PASSWORD_PEPPER = "test-only-environment-password-pepper"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.chdir(tmp_path)
    for name in (
        "DATABASE_URL",
        "DB_SLOW_QUERY_MS",
        "BACKEND_CORS_ORIGINS",
        "AUTH_JWT_SECRET",
        "AUTH_PASSWORD_PEPPER",
        "AUTH_COOKIE_SECURE",
    ):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_dotenv_loads_database_auth_cors_and_logging_settings(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        f"DATABASE_URL={DATABASE_URL}\n"
        f"AUTH_JWT_SECRET={JWT_SECRET}\n"
        f"AUTH_PASSWORD_PEPPER={PASSWORD_PEPPER}\n"
        "AUTH_COOKIE_SECURE=false\n"
        'BACKEND_CORS_ORIGINS=["https://shop.example"]\n'
        "DB_SLOW_QUERY_MS=12.5\n"
        "UNRELATED_TOOL_SETTING=ignored\n",
        encoding="utf-8",
    )

    settings = get_settings()
    signing_key, pepper = settings.auth_secrets()
    assert signing_key.get_secret_value() == JWT_SECRET
    assert pepper.get_secret_value() == PASSWORD_PEPPER
    assert settings.database_url.get_secret_value() == DATABASE_URL
    assert settings.auth_cookie_secure is False
    assert settings.backend_cors_origins == ("https://shop.example",)
    assert settings.db_slow_query_ms == 12.5
    assert get_settings() is settings
    for secret in ("test-db-password", JWT_SECRET, PASSWORD_PEPPER):
        assert secret not in repr(settings)


def test_process_environment_overrides_dotenv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").write_text(
        f"DATABASE_URL={DATABASE_URL}\nAUTH_COOKIE_SECURE=false\n",
        encoding="utf-8",
    )
    url = "postgresql+psycopg://shop:runtime-password@db:5432/shop"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "true")
    settings = get_settings()
    assert settings.database_url.get_secret_value() == url
    assert settings.auth_cookie_secure is True


def test_database_only_settings_are_available_to_migrations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    settings = get_settings()
    assert settings.auth_cookie_secure is True
    assert settings.database_url.get_secret_value() == DATABASE_URL
    with pytest.raises(RuntimeError, match="AUTH_JWT_SECRET and AUTH_PASSWORD_PEPPER"):
        settings.auth_secrets()


def test_database_url_is_required() -> None:
    with pytest.raises(ValidationError) as error:
        get_settings()
    assert error.value.errors(include_input=False)[0]["loc"] == ("database_url",)


@pytest.mark.parametrize(
    "url",
    [
        "not-a-database-url",
        "sqlite+aiosqlite:///shop.sqlite",
        "postgresql+psycopg://shop:bad-port-password@localhost:wrong/shop",
    ],
)
def test_invalid_database_urls_do_not_expose_credentials(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises(ValidationError) as error:
        get_settings()
    assert error.value.errors(include_input=False)[0]["loc"] == ("database_url",)
    assert url not in str(error.value)


@pytest.mark.parametrize("threshold", ["-1", "nan", "inf"])
def test_invalid_slow_query_thresholds_fail_configuration(
    monkeypatch: pytest.MonkeyPatch, threshold: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("DB_SLOW_QUERY_MS", threshold)
    with pytest.raises(ValidationError) as error:
        get_settings()
    assert error.value.errors(include_input=False)[0]["loc"] == ("db_slow_query_ms",)


def test_short_auth_secret_does_not_expose_its_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("AUTH_JWT_SECRET", "short-secret")
    with pytest.raises(ValidationError) as error:
        get_settings()
    assert error.value.errors(include_input=False)[0]["loc"] == ("auth_jwt_secret",)
    assert "short-secret" not in str(error.value)
