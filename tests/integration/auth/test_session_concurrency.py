import asyncio

import pytest
from sqlalchemy import text

from tests.support.locks import wait_for_blocked_requests

pytestmark = pytest.mark.anyio


async def test_simultaneous_refreshes_rotate_once_and_revoke_on_replay(api) -> None:
    client, sessions, _reads = api
    payload = {"email": "refresh@example.com", "password": "test-only-long-passphrase"}
    csrf = {"X-CSRF-Protection": "1"}
    assert (await client.post("/auth/register", json=payload)).status_code == 201
    login = await client.post("/auth/login", json=payload, headers=csrf)
    assert login.status_code == 200, login.text
    cookie = login.cookies["refresh_session"]

    async with asyncio.TaskGroup() as requests, sessions.begin() as blocker:
        await blocker.execute(text("SELECT id FROM auth_sessions FOR UPDATE"))
        refreshes = [
            requests.create_task(
                client.post(
                    "/auth/refresh",
                    headers=csrf | {"Cookie": f"refresh_session={cookie}"},
                )
            )
            for _ in range(2)
        ]
        await wait_for_blocked_requests(sessions, "%FOR UPDATE OF auth_sessions%", 2)

    success, replay = sorted(
        (request.result() for request in refreshes),
        key=lambda response: response.status_code,
    )
    assert success.status_code == 200
    assert replay.status_code == 401
    assert replay.json()["error_code"] == "INVALID_REFRESH_SESSION"
    rotated = success.cookies["refresh_session"]
    assert rotated != cookie
    refused = await client.post(
        "/auth/refresh", headers=csrf | {"Cookie": f"refresh_session={rotated}"}
    )
    assert refused.status_code == 401
    async with sessions() as session:
        assert (
            await session.scalar(text("SELECT revoked_at FROM auth_sessions"))
            is not None
        )
        assert (
            await session.scalar(text("SELECT count(*) FROM auth_refresh_tokens")) == 2
        )
        assert (
            await session.scalar(
                text(
                    "SELECT count(*) FROM auth_refresh_tokens WHERE used_at IS NOT NULL"
                )
            )
            == 1
        )


async def test_concurrent_signup_returns_one_duplicate_conflict(api) -> None:
    client, sessions, _reads = api
    credentials = {"email": "one@example.com", "password": "test-only-long-passphrase"}

    async with asyncio.TaskGroup() as requests, sessions.begin() as blocker:
        # Both registrations pass the email check while PostgreSQL holds the inserts.
        await blocker.execute(text("LOCK TABLE users IN SHARE MODE"))
        signups = [
            requests.create_task(client.post("/auth/register", json=credentials))
            for _ in range(2)
        ]
        await wait_for_blocked_requests(sessions, "INSERT INTO users%", 2)

    created, duplicate = sorted(
        (request.result() for request in signups),
        key=lambda response: response.status_code,
    )
    assert [created.status_code, duplicate.status_code] == [201, 409]
    assert duplicate.json()["error_code"] == "DUPLICATE_EMAIL"
    async with sessions() as session:
        assert await session.scalar(text("SELECT count(*) FROM users")) == 1
        assert await session.scalar(text("SELECT count(*) FROM user_credentials")) == 1
