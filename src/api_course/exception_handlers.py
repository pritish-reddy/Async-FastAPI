from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api_course.exceptions import AppError
from api_course.inventory.exceptions import InsufficientStockError


def register_exception_handler(app: FastAPI) -> None:

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "error_code": exc.error_code},
        )

    @app.exception_handler(InsufficientStockError)
    async def insufficient_stock_handler(
        request: Request, exc: InsufficientStockError
    ) -> JSONResponse:
        return await app_error_handler(request, exc)
