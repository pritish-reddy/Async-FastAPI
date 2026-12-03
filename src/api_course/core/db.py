import os
from collections.abc import AsyncGenerator

from dotenv import load_dotenv
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

load_dotenv()

DATABASE = os.environ["DATABASE_URL"]

pool = AsyncConnectionPool(conninfo=DATABASE, min_size=1, max_size=10, open=False)


async def open() -> None:
    await pool.open(wait=True)


async def close() -> None:
    await pool.close()


async def get_conn() -> AsyncGenerator[AsyncConnection]:
    async with pool.connection() as conn:
        yield conn
