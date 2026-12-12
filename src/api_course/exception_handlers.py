from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from api_course.exceptions import AppError
from api_course.inventory.exceptions import InsufficientStockError


def register_exception_handler(app: FastAPI) -> None:

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "error_code": exc.error_code},
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        path = getattr(request.scope.get("route"), "path", request.url.path).rstrip("/")
        if path.startswith("/auth/") or (request.method == "POST" and path == "/users"):
            # FastAPI's standard validation response can include the raw submitted value.
            return JSONResponse(
                status_code=422,
                content={
                    "detail": [
                        {
                            "type": error["type"],
                            "loc": error["loc"],
                            "msg": error["msg"],
                        }
                        for error in exc.errors()
                    ]
                },
            )
        return await request_validation_exception_handler(request, exc)

    @app.exception_handler(InsufficientStockError)
    async def insufficient_stock_handler(
        request: Request, exc: InsufficientStockError
    ) -> JSONResponse:
        return await app_error_handler(request, exc)
