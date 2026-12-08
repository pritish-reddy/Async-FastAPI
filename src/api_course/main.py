from contextlib import asynccontextmanager
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api_course.db import engine, get_session

DBSession = Annotated[AsyncSession, Depends(get_session)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(lifespan=lifespan)


@app.get("/health/db")
async def database_health(session: DBSession):
    result = await session.execute(text("SELECT 1"))

    return {"database": result.scalar_one() == 1}


def main():
    uvicorn.run("api_course.main:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
