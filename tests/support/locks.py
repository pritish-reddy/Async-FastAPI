import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def wait_for_blocked_requests(
    sessions: async_sessionmaker[AsyncSession], statement_pattern: str, count: int
) -> None:
    """Observe actual lock waiters using a fresh PostgreSQL snapshot on each poll."""
    async with asyncio.timeout(8):
        while True:
            async with sessions() as session:
                waiting = await session.scalar(
                    text(
                        "SELECT count(*) FROM pg_stat_activity "
                        "WHERE datname = current_database() AND wait_event_type = 'Lock' "
                        "AND query LIKE :pattern"
                    ),
                    {"pattern": statement_pattern},
                )
            if waiting == count:
                return
            await asyncio.sleep(0.02)
