import os
from collections.abc import AsyncIterator
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from api_course.db_instrumentation import register_query_timing

load_dotenv()

DATABASE = os.environ["DATABASE_URL"]


engine = create_async_engine(
    DATABASE,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
    pool_timeout=30,
    hide_parameters=True,
)
register_query_timing(
    engine.sync_engine, slow_query_ms=float(os.getenv("DB_SLOW_QUERY_MS", "100"))
)

AsyncSessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session


DBSession = Annotated[AsyncSession, Depends(get_session)]


class Base(DeclarativeBase):
    pass
