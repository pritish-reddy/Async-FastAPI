import asyncio
import logging

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from api_course.db_instrumentation import register_query_timing


def test_slow_query_logging_excludes_statement_and_parameters(
    postgres_api, caplog
) -> None:
    async def run() -> None:
        async with postgres_api() as (_client, sessions, _reads):
            bind = sessions.kw["bind"]
            register_query_timing(bind.engine.sync_engine, slow_query_ms=0)
            with caplog.at_level(
                logging.WARNING, logger="api_course.db_instrumentation"
            ):
                async with sessions() as session:
                    result = await session.scalar(
                        text("SELECT :private_value"),
                        {"private_value": "example-secret"},
                    )
                    assert result == "example-secret"
                    with pytest.raises(DBAPIError):
                        await session.execute(
                            text("SELECT 1 / :divisor"), {"divisor": 0}
                        )
                    await session.rollback()

            records = [
                record
                for record in caplog.records
                if getattr(record, "event", None) == "db.slow_query"
            ]
            assert {record.outcome for record in records} == {"ok", "error"}
            assert all(record.duration_ms >= 0 for record in records)
            assert all("example-secret" not in str(vars(record)) for record in records)
            assert all("private_value" not in str(vars(record)) for record in records)

    asyncio.run(run())
