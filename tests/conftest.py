import os
from pathlib import Path

import pytest

pytest_plugins = ("tests.fixtures.postgres",)
TESTS_ROOT = Path(__file__).resolve().parent
TEST_DATABASE_ENV = "API_COURSE_TEST_DATABASE_URL"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--require-postgres",
        action="store_true",
        help="Fail when the PostgreSQL integration test database is not configured.",
    )


def pytest_sessionstart(session: pytest.Session) -> None:
    if session.config.getoption("--require-postgres") and not os.getenv(
        TEST_DATABASE_ENV
    ):
        raise pytest.UsageError(
            f"Set {TEST_DATABASE_ENV} to a disposable PostgreSQL instance."
        )


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        suite = item.path.relative_to(TESTS_ROOT).parts[0]
        item.add_marker(suite)
        if "postgres_url" in getattr(item, "fixturenames", ()):
            item.add_marker("postgres")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
