from pathlib import Path

import pytest
from pydantic import ValidationError

from api_course.auth.settings import get_auth_settings


@pytest.fixture
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.chdir(tmp_path)
    for name in ("AUTH_JWT_SECRET", "AUTH_PASSWORD_PEPPER", "AUTH_COOKIE_SECURE"):
        monkeypatch.delenv(name, raising=False)
    get_auth_settings.cache_clear()
    yield
    get_auth_settings.cache_clear()


def test_auth_settings_load_environment_with_secure_cookie_default(
    isolated_environment, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-only-environment-signing-secret")
    monkeypatch.setenv("AUTH_PASSWORD_PEPPER", "test-only-environment-password-pepper")
    settings = get_auth_settings()
    assert settings.cookie_secure is True
    assert (
        settings.jwt_secret.get_secret_value() == "test-only-environment-signing-secret"
    )
    assert "test-only-environment-signing-secret" not in repr(settings)


def test_auth_settings_reject_missing_or_short_production_secrets(
    isolated_environment, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AUTH_JWT_SECRET", "short-secret")
    with pytest.raises(ValidationError) as error:
        get_auth_settings()
    assert {entry["loc"] for entry in error.value.errors()} == {
        ("jwt_secret",),
        ("password_pepper",),
    }
    assert "short-secret" not in str(error.value)
