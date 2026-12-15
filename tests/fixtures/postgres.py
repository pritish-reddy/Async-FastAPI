import os
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
import pytest
from psycopg import sql
from sqlalchemy import event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[2]
TEST_DATABASE_ENV = "API_COURSE_TEST_DATABASE_URL"


@pytest.fixture(scope="session")
def postgres_url() -> URL:
    raw_url = os.getenv(TEST_DATABASE_ENV)
    if not raw_url:
        pytest.skip(f"Set {TEST_DATABASE_ENV} to run PostgreSQL integration tests.")
    url = make_url(raw_url)
    if url.drivername != "postgresql+psycopg":
        raise pytest.UsageError(f"{TEST_DATABASE_ENV} must use postgresql+psycopg.")
    return url


def _run_alembic(url: URL, *args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=ROOT,
        env={**os.environ, "DATABASE_URL": url.render_as_string(hide_password=False)},
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    if url.password:
        # Reports can be uploaded as CI artifacts.
        from urllib.parse import quote

        for secret in (quote(url.password, safe=""), url.password):
            result.stdout = result.stdout.replace(secret, "[redacted]")
            result.stderr = result.stderr.replace(secret, "[redacted]")
    return result


@pytest.fixture(scope="session")
def run_alembic():
    return _run_alembic


@contextmanager
def _database(server: URL, template: str) -> Iterator[URL]:
    name = f"api_course_test_{uuid4().hex}"
    conninfo = server.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(conninfo, autocommit=True, connect_timeout=5) as admin:
        admin.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
                sql.Identifier(name), sql.Identifier(template)
            )
        )
        try:
            yield server.set(database=name)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


@pytest.fixture(scope="session")
def migrated_template(postgres_url: URL) -> Iterator[URL]:
    with _database(postgres_url, "template0") as url:
        migrated = _run_alembic(url, "upgrade", "head")
        assert migrated.returncode == 0, migrated.stderr
        yield url


@pytest.fixture
def empty_postgres_database(postgres_url: URL) -> Iterator[URL]:
    with _database(postgres_url, "template0") as url:
        yield url


@pytest.fixture
def postgres_api(
    migrated_template: URL, postgres_url: URL, monkeypatch: pytest.MonkeyPatch
):
    @asynccontextmanager
    async def connect(
        *, raise_app_exceptions: bool = True
    ) -> AsyncIterator[
        tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession], list[str]]
    ]:
        assert migrated_template.database is not None
        with (
            _database(postgres_url, migrated_template.database) as url,
            monkeypatch.context() as patch,
        ):
            patch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
            patch.setenv(
                "AUTH_JWT_SECRET", "test-only-jwt-signing-key-for-postgres-fixtures"
            )
            patch.setenv(
                "AUTH_PASSWORD_PEPPER",
                "test-only-password-pepper-for-postgres-fixtures",
            )
            patch.setenv("AUTH_COOKIE_SECURE", "true")

            from api_course import db
            from api_course.config import get_settings

            get_settings.cache_clear()
            from api_course.main import app

            engine = create_async_engine(
                url,
                hide_parameters=True,
                connect_args={
                    "connect_timeout": 5,
                    "options": "-c timezone=America/Bogota -c lock_timeout=10000 -c statement_timeout=20000",
                },
            )
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            patch.setattr(db, "get_session_factory", lambda: sessions)
            patch.setattr("api_course.main.get_engine", lambda: engine)
            reads: list[str] = []

            @event.listens_for(engine.sync_engine, "before_cursor_execute")
            def record_read(_conn, _cursor, statement, _params, _context, _many):
                if statement.lstrip().upper().startswith(("SELECT", "WITH")):
                    reads.append(statement)

            try:
                async with app.router.lifespan_context(app):
                    transport = httpx.ASGITransport(
                        app=app, raise_app_exceptions=raise_app_exceptions
                    )
                    async with httpx.AsyncClient(
                        transport=transport, base_url="https://testserver"
                    ) as client:
                        yield client, sessions, reads
            finally:
                await engine.dispose()
                get_settings.cache_clear()

    return connect


@pytest.fixture
async def api(postgres_api):
    async with postgres_api() as connection:
        yield connection
