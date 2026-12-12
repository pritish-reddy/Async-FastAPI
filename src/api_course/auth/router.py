from datetime import UTC
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status

from api_course.auth import services
from api_course.auth.dependencies import (
    AuthConfig,
    CurrentUser,
    require_session_request,
)
from api_course.auth.schemas import AccessTokenResponse, LoginRequest, RegisterRequest
from api_course.auth.security import create_access_token
from api_course.auth.settings import AuthSettings
from api_course.db import DBSession
from api_course.users.schemas import UserResponse

router = APIRouter(prefix="/auth", tags=["Auth"])
REFRESH_COOKIE = "refresh_session"
COOKIE_PATH = "/auth"
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def _token_response(
    response: Response, grant: services.SessionGrant, settings: AuthSettings
) -> AccessTokenResponse:
    response.set_cookie(
        REFRESH_COOKIE,
        grant.refresh_token,
        expires=grant.expires_at.astimezone(UTC),
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return AccessTokenResponse(
        access_token=create_access_token(grant.user_id, settings)
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest, session: DBSession, settings: AuthConfig
) -> UserResponse:
    return await services.register(session, payload, settings)


@router.post("/login", dependencies=[Depends(require_session_request)])
async def login(
    payload: LoginRequest, response: Response, session: DBSession, settings: AuthConfig
) -> AccessTokenResponse:
    return _token_response(
        response, await services.login(session, payload, settings), settings
    )


@router.post("/refresh", dependencies=[Depends(require_session_request)])
async def refresh(
    response: Response,
    session: DBSession,
    settings: AuthConfig,
    cookie: RefreshCookie = None,
) -> AccessTokenResponse:
    return _token_response(response, await services.refresh(session, cookie), settings)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_session_request)],
)
async def logout(
    response: Response,
    session: DBSession,
    settings: AuthConfig,
    cookie: RefreshCookie = None,
) -> None:
    await services.logout(session, cookie)
    response.delete_cookie(
        REFRESH_COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"


@router.get("/me")
async def me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)
