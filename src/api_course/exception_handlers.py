from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api_course.exceptions import ConflictError, NotFoundError


def register_exception_handler(app: FastAPI) -> None:

    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": str(exc.message)}
        )

    @app.exception_handler(ConflictError)
    async def conflit_handler(request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": str(exc.message)}
        )
