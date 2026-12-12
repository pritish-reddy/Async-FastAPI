import asyncio
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import jwt
from sqlalchemy import select, text, update

PASSWORD = "test account passphrase"
CSRF = {"X-CSRF-Protection": "1"}


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_passwords_and_refresh_session_lifecycle(postgres_api) -> None:
    async def run() -> None:
        from api_course.auth.models import AuthSession, RefreshToken, UserCredential
        from api_course.auth.settings import get_auth_settings

        async with postgres_api() as (client, sessions, _reads):
            async with sessions.begin() as session:
                await session.execute(text("SET LOCAL TIME ZONE 'America/Bogota'"))
            payload = {"email": "Shopper@example.com", "password": PASSWORD}
            registered = await client.post("/auth/register", json=payload)
            assert registered.status_code == 201, registered.text
            buyer_id = registered.json()["id"]
            assert registered.json()["email"] == "shopper@example.com"
            assert "password" not in registered.text
            same = await client.post(
                "/users", json=payload | {"email": "second@example.com"}
            )
            assert same.status_code == 201
            duplicate = await client.post("/auth/register", json=payload)
            assert (
                duplicate.status_code == 409
                and duplicate.json()["error_code"] == "DUPLICATE_EMAIL"
            )
            weak = await client.post(
                "/auth/register", json=payload | {"password": "sensitive!"}
            )
            assert weak.status_code == 422 and "sensitive!" not in weak.text
            invalid_unicode = await client.post(
                "/auth/register",
                content=rb'{"email":"valid@example.com","password":"long-passphrase\ud800"}',
                headers={"Content-Type": "application/json"},
            )
            assert invalid_unicode.status_code == 422
            assert "long-passphrase" not in invalid_unicode.text
            invalid = await client.post("/users", json=payload | {"is_admin": True})
            assert invalid.status_code == 422 and PASSWORD not in invalid.text
            async with sessions() as session:
                hashes = (
                    await session.scalars(select(UserCredential.password_hash))
                ).all()
                assert len(hashes) == len(set(hashes)) == 2
                assert all(value.startswith("$argon2id$") for value in hashes)

            denied = await client.get("/auth/me")
            assert (
                denied.status_code == 401
                and denied.headers["www-authenticate"] == "Bearer"
            )
            assert (await client.post("/auth/login", json=payload)).status_code == 403
            assert (
                await client.post(
                    "/auth/login",
                    json=payload,
                    headers=CSRF | {"Origin": "https://other.example"},
                )
            ).status_code == 403
            wrong = await client.post(
                "/auth/login",
                json=payload | {"password": "wrong password"},
                headers=CSRF,
            )
            unknown = await client.post(
                "/auth/login",
                json=payload | {"email": "missing@example.com"},
                headers=CSRF,
            )
            assert wrong.status_code == unknown.status_code == 401
            assert wrong.json() == unknown.json()

            signed_in = await client.post(
                "/auth/login",
                json=payload,
                headers=CSRF | {"Origin": "https://testserver"},
            )
            assert signed_in.status_code == 200, signed_in.text
            assert signed_in.headers["cache-control"] == "no-store"
            assert signed_in.json()["token_type"] == "bearer"
            assert signed_in.json()["expires_in"] == 600
            assert "refresh_token" not in signed_in.json()
            access = signed_in.json()["access_token"]
            original_refresh = signed_in.cookies["refresh_session"]
            for attribute in ("httponly", "secure", "samesite=strict", "path=/auth"):
                assert attribute in signed_in.headers["set-cookie"].lower()

            profile = await client.get("/auth/me", headers=bearer(access))
            assert profile.status_code == 200 and profile.json()["id"] == buyer_id
            assert (
                await client.get("/auth/me", headers=bearer(original_refresh))
            ).status_code == 401
            assert (await client.get("/auth/me")).status_code == 401
            claims = jwt.decode(access, options={"verify_signature": False})
            assert claims["exp"] - claims["iat"] == 600
            claims["iat"] = datetime.now(UTC) - timedelta(minutes=11)
            claims["exp"] = datetime.now(UTC) - timedelta(minutes=1)
            expired = jwt.encode(
                claims,
                get_auth_settings().jwt_secret.get_secret_value(),
                algorithm="HS256",
            )
            assert (
                await client.get("/auth/me", headers=bearer(expired))
            ).status_code == 401

            assert (await client.post("/auth/refresh")).status_code == 403
            refreshed = await client.post("/auth/refresh", headers=CSRF)
            assert refreshed.status_code == 200, refreshed.text
            replacement = refreshed.cookies["refresh_session"]
            assert (
                replacement != original_refresh
                and refreshed.json()["access_token"] != access
            )
            async with sessions() as session:
                rows = (await session.scalars(select(RefreshToken))).all()
                assert len(rows) == 2 and len({row.session_id for row in rows}) == 1
                assert {row.token_hash for row in rows} == {
                    sha256(original_refresh.encode()).digest(),
                    sha256(replacement.encode()).digest(),
                }
                assert sum(row.used_at is not None for row in rows) == 1

            replay = await client.post(
                "/auth/refresh",
                headers=CSRF | {"Cookie": f"refresh_session={original_refresh}"},
            )
            assert (
                replay.status_code == 401
                and replay.json()["error_code"] == "INVALID_REFRESH_SESSION"
            )
            assert (await client.post("/auth/refresh", headers=CSRF)).status_code == 401
            async with sessions() as session:
                assert await session.scalar(select(AuthSession.revoked_at)) is not None

            fresh_login = await client.post("/auth/login", json=payload, headers=CSRF)
            latest = fresh_login.cookies["refresh_session"]
            logout = await client.post("/auth/logout", headers=CSRF)
            assert logout.status_code == 204 and not logout.content
            assert "max-age=0" in logout.headers["set-cookie"].lower()
            assert (await client.post("/auth/logout", headers=CSRF)).status_code == 204
            assert (
                await client.post(
                    "/auth/refresh",
                    headers=CSRF | {"Cookie": f"refresh_session={latest}"},
                )
            ).status_code == 401

            valid = await client.post("/auth/login", json=payload, headers=CSRF)
            assert valid.status_code == 200
            async with sessions.begin() as session:
                await session.execute(
                    update(AuthSession)
                    .where(AuthSession.revoked_at.is_(None))
                    .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
                )
            assert (await client.post("/auth/refresh", headers=CSRF)).status_code == 401

    asyncio.run(run())


def test_bearer_role_and_order_ownership(postgres_api) -> None:
    async def run() -> None:
        from api_course.users.models import User

        async with postgres_api() as (client, sessions, _reads):

            async def signup(name: str):
                payload = {"email": f"{name}@example.com", "password": PASSWORD}
                registered = await client.post("/auth/register", json=payload)
                assert registered.status_code == 201, registered.text
                login = await client.post("/auth/login", json=payload, headers=CSRF)
                assert login.status_code == 200
                return registered.json()["id"], bearer(login.json()["access_token"])

            alice_id, alice = await signup("alice")
            bob_id, bob = await signup("bob")
            product = {
                "name": "Desk Lamp",
                "sku": "AUTH-LAMP",
                "price": "29.95",
                "description": None,
            }
            assert (await client.post("/products", json=product)).status_code == 401
            assert (
                await client.post("/products", json=product, headers=alice)
            ).status_code == 403

            async with sessions.begin() as session:
                await session.execute(
                    update(User).where(User.id == alice_id).values(is_admin=True)
                )
            created = await client.post("/products", json=product, headers=alice)
            assert created.status_code == 201
            product_id = created.json()["id"]
            restock = {"product_id": product_id, "available_quantity": 5}
            assert (
                await client.post("/inventory", json=restock, headers=bob)
            ).status_code == 403
            assert (
                await client.post("/inventory", json=restock, headers=alice)
            ).status_code == 201

            order_body = {"items": [{"product_id": product_id, "quantity": 1}]}
            assert (
                await client.post(f"/orders/{bob_id}", json=order_body)
            ).status_code == 401
            assert (
                await client.post(f"/orders/{bob_id}", json=order_body, headers=alice)
            ).status_code == 403
            order = await client.post(f"/orders/{bob_id}", json=order_body, headers=bob)
            assert order.status_code == 201, order.text
            detail = f"/orders/{order.json()['id']}"
            assert (await client.get(detail, headers=bob)).status_code == 200
            assert (await client.get(detail, headers=alice)).status_code == 404
            assert (await client.get("/orders", headers=alice)).json()["items"] == []

            async with sessions.begin() as session:
                await session.execute(
                    update(User).where(User.id == bob_id).values(is_active=False)
                )
            assert (await client.get("/auth/me", headers=bob)).status_code == 401
            inactive = await client.post(
                f"/orders/{bob_id}", json=order_body, headers=bob
            )
            assert inactive.status_code == 404
            assert (await client.post("/auth/refresh", headers=CSRF)).status_code == 401

    asyncio.run(run())
