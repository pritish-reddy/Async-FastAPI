from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from api_course.analytics.routers import router as analytics_router
from api_course.auth.router import router as auth_router
from api_course.auth.settings import get_auth_settings
from api_course.config import settings
from api_course.db import DBSession, engine
from api_course.exception_handlers import register_exception_handler
from api_course.inventory.routers import router as inventory_router
from api_course.orders.routers import router as order_router
from api_course.products.routers import router as product_router
from api_course.users.routers import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_auth_settings()
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="E-commerce API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


register_exception_handler(app)

app.include_router(product_router)
app.include_router(order_router)
app.include_router(user_router)
app.include_router(inventory_router)
app.include_router(analytics_router)
app.include_router(auth_router)


@app.get("/health/db")
async def database_health(session: DBSession):
    result = await session.execute(text("SELECT 1"))

    return {"database": result.scalar_one() == 1}


def main():
    uvicorn.run("api_course.main:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
