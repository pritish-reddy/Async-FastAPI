import pytest
from sqlalchemy import text

pytestmark = pytest.mark.anyio
CSRF = {"X-CSRF-Protection": "1"}
SIGNUP = {"email": "shopper@example.com", "password": "test-transaction-passphrase"}


async def test_signup_rolls_back_user_when_credential_insert_fails(
    postgres_api,
) -> None:
    async with postgres_api(raise_app_exceptions=False) as (client, sessions, _reads):
        async with sessions.begin() as session:
            await session.execute(
                text(
                    "ALTER TABLE user_credentials ADD CONSTRAINT test_reject_credentials CHECK (false)"
                )
            )

        rejected = await client.post("/auth/register", json=SIGNUP)
        assert rejected.status_code == 500
        assert SIGNUP["password"] not in rejected.text
        async with sessions.begin() as session:
            assert await session.scalar(text("SELECT count(*) FROM users")) == 0
            assert (
                await session.scalar(text("SELECT count(*) FROM user_credentials")) == 0
            )
            await session.execute(
                text(
                    "ALTER TABLE user_credentials DROP CONSTRAINT test_reject_credentials"
                )
            )

        registered = await client.post("/auth/register", json=SIGNUP)
        assert registered.status_code == 201, registered.text


async def test_failed_rotation_rolls_back_use_and_preserves_absolute_deadline(
    postgres_api,
) -> None:
    async with postgres_api(raise_app_exceptions=False) as (client, sessions, _reads):
        assert (await client.post("/auth/register", json=SIGNUP)).status_code == 201
        signed_in = await client.post("/auth/login", json=SIGNUP, headers=CSRF)
        assert signed_in.status_code == 200, signed_in.text
        initial_cookie = signed_in.cookies["refresh_session"]

        async with sessions.begin() as session:
            original_expiry = await session.scalar(
                text("SELECT expires_at FROM auth_sessions")
            )
            await session.execute(
                text(
                    "ALTER TABLE auth_refresh_tokens ADD CONSTRAINT test_reject_new_token "
                    "CHECK (used_at IS NOT NULL) NOT VALID"
                )
            )

        failed = await client.post("/auth/refresh", headers=CSRF)
        assert failed.status_code == 500
        assert "set-cookie" not in failed.headers
        assert client.cookies["refresh_session"] == initial_cookie
        async with sessions.begin() as session:
            assert (
                await session.scalar(text("SELECT count(*) FROM auth_refresh_tokens"))
                == 1
            )
            assert (
                await session.scalar(text("SELECT used_at FROM auth_refresh_tokens"))
                is None
            )
            assert (
                await session.scalar(text("SELECT revoked_at FROM auth_sessions"))
                is None
            )
            await session.execute(
                text(
                    "ALTER TABLE auth_refresh_tokens DROP CONSTRAINT test_reject_new_token"
                )
            )

        retried = await client.post("/auth/refresh", headers=CSRF)
        assert retried.status_code == 200, retried.text
        assert retried.cookies["refresh_session"] != initial_cookie
        async with sessions() as session:
            assert (
                await session.scalar(text("SELECT expires_at FROM auth_sessions"))
                == original_expiry
            )
            assert (
                await session.scalar(text("SELECT count(*) FROM auth_refresh_tokens"))
                == 2
            )
