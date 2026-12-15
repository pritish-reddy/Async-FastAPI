import pytest
from pydantic import SecretStr

from api_course.auth.security import hash_password, verify_password
from api_course.config import Settings

pytestmark = pytest.mark.anyio
PASSWORD = "náïve long passphrase 🔒"


@pytest.fixture(autouse=True)
def run_hashing_inline(monkeypatch: pytest.MonkeyPatch) -> None:
    async def run_sync(operation, *args, **_options):
        return operation(*args)

    monkeypatch.setattr("api_course.auth.security.to_thread.run_sync", run_sync)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url=SecretStr("postgresql+psycopg:///unit_tests"),
        auth_jwt_secret=SecretStr("test-only-separate-signing-secret-long"),
        auth_password_pepper=SecretStr("test-only-application-password-pepper"),
        auth_cookie_secure=True,
    )


async def test_equal_passwords_are_salted_and_both_hashes_verify(
    settings: Settings,
) -> None:
    first = await hash_password(PASSWORD, settings)
    second = await hash_password(PASSWORD, settings)
    assert first.startswith("$argon2id$")
    assert second.startswith("$argon2id$")
    assert first != second
    assert PASSWORD not in first and PASSWORD not in second
    assert await verify_password(PASSWORD, first, settings)
    assert await verify_password(PASSWORD, second, settings)


async def test_verification_requires_the_same_pepper_and_password(
    settings: Settings,
) -> None:
    digest = await hash_password(PASSWORD, settings)
    other_pepper = settings.model_copy(
        update={
            "auth_password_pepper": SecretStr("test-only-different-password-pepper")
        }
    )
    assert not await verify_password(PASSWORD, digest, other_pepper)
    assert not await verify_password(PASSWORD + "!", digest, settings)
    assert not await verify_password(PASSWORD, None, settings)
