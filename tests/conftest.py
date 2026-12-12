import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import event, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.schema import CreateSchema


@pytest.fixture
def postgres_api(monkeypatch: pytest.MonkeyPatch):
    url = os.environ.get("API_COURSE_TEST_DATABASE_URL")
    if not url:
        pytest.skip(
            "Set API_COURSE_TEST_DATABASE_URL to a disposable PostgreSQL database"
        )
    assert make_url(url).drivername == "postgresql+psycopg"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv(
        "AUTH_JWT_SECRET", "test-only-jwt-signing-key-for-postgres-fixtures"
    )
    monkeypatch.setenv(
        "AUTH_PASSWORD_PEPPER", "test-only-password-pepper-for-postgres-fixtures"
    )
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "true")

    @asynccontextmanager
    async def connect() -> AsyncIterator[
        tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession], list[str]]
    ]:
        from api_course.auth.settings import get_auth_settings
        from api_course.db import Base, get_session
        from api_course.main import app

        get_auth_settings.cache_clear()
        engine = create_async_engine(url, hide_parameters=True)
        reads: list[str] = []

        @event.listens_for(engine.sync_engine, "before_cursor_execute")
        def record_read(_conn, _cursor, statement, _params, _context, _many):
            if statement.lstrip().upper().startswith(("SELECT", "WITH")):
                reads.append(statement)

        try:
            async with engine.connect() as connection:
                transaction = await connection.begin()
                try:
                    schema = f"api_course_test_{uuid4().hex}"
                    await connection.execute(CreateSchema(schema))
                    await connection.execute(
                        select(
                            func.set_config("search_path", f"{schema}, public", True)
                        )
                    )
                    await connection.exec_driver_sql(
                        f"CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA {schema}"
                    )
                    await connection.run_sync(
                        Base.metadata.create_all, checkfirst=False
                    )
                    sessions = async_sessionmaker(
                        connection,
                        expire_on_commit=False,
                        join_transaction_mode="create_savepoint",
                    )

                    async def test_session():
                        async with sessions() as session:
                            yield session

                    monkeypatch.setitem(
                        app.dependency_overrides, get_session, test_session
                    )
                    transport = httpx.ASGITransport(app=app)
                    async with httpx.AsyncClient(
                        transport=transport, base_url="https://testserver"
                    ) as client:
                        yield client, sessions, reads
                finally:
                    await transaction.rollback()
        finally:
            get_auth_settings.cache_clear()
            await engine.dispose()

    return connect
