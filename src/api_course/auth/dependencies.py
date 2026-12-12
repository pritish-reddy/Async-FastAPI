from typing import Annotated

from fastapi import Depends, Header, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from api_course.auth.exceptions import (
    InvalidAccessTokenError,
    InvalidSessionRequestError,
)
from api_course.auth.security import decode_access_token
from api_course.auth.settings import AuthSettings, get_auth_settings
from api_course.db import DBSession
from api_course.exceptions import PermissionDeniedError
from api_course.users.models import User

bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")
AuthConfig = Annotated[AuthSettings, Depends(get_auth_settings)]


async def get_access_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
    settings: AuthConfig,
) -> int:
    if credentials is None:
        raise InvalidAccessTokenError()
    return decode_access_token(credentials.credentials, settings)


AccessUserID = Annotated[int, Depends(get_access_user_id)]


async def get_current_user(user_id: AccessUserID, session: DBSession) -> User:
    user = await session.scalar(
        select(User).where(User.id == user_id, User.is_active.is_(True))
    )
    if user is None:
        raise InvalidAccessTokenError()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_admin(user: CurrentUser) -> None:
    if not user.is_admin:
        raise PermissionDeniedError("Administrator access is required.")


async def require_session_request(
    request: Request,
    protection: Annotated[
        str | None, Header(alias="X-CSRF-Protection", examples=["1"])
    ] = None,
) -> None:
    origin = request.headers.get("origin")
    if protection != "1" or (
        origin is not None and origin != f"{request.url.scheme}://{request.url.netloc}"
    ):
        raise InvalidSessionRequestError()
