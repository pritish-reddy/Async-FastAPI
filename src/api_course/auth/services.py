from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from secrets import token_urlsafe
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api_course.auth.exceptions import (
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidRefreshSessionError,
)
from api_course.auth.models import AuthSession, RefreshToken, UserCredential
from api_course.auth.schemas import LoginRequest, RegisterRequest
from api_course.auth.security import (
    REFRESH_SESSION_LIFETIME,
    hash_password,
    refresh_token_hash,
    verify_password,
)
from api_course.auth.settings import AuthSettings
from api_course.users.models import User
from api_course.users.schemas import UserResponse


@dataclass(frozen=True, slots=True)
class SessionGrant:
    user_id: int
    expires_at: datetime
    refresh_token: str = field(repr=False)


async def register(
    session: AsyncSession, payload: RegisterRequest, settings: AuthSettings
) -> UserResponse:
    email = str(payload.email).lower()
    password_hash = await hash_password(payload.password.get_secret_value(), settings)
    try:
        async with session.begin():
            # Accounts created before authentication may still have mixed-case emails.
            existing_id = await session.scalar(
                select(User.id).where(func.lower(User.email) == email).limit(1)
            )
            if existing_id is not None:
                raise DuplicateEmailError()

            user = User(email=email)
            session.add(user)
            await session.flush()
            session.add(UserCredential(user_id=user.id, password_hash=password_hash))
            return UserResponse.model_validate(user)
    except IntegrityError as exc:
        original = exc.orig
        if (
            getattr(original, "sqlstate", None) == "23505"
            and getattr(getattr(original, "diag", None), "constraint_name", None)
            == "users_email_key"
        ):
            raise DuplicateEmailError() from exc
        raise


def _issue_refresh_token(
    session: AsyncSession, auth_session: AuthSession
) -> SessionGrant:
    token = token_urlsafe(32)
    session.add(
        RefreshToken(
            token_hash=sha256(token.encode("ascii")).digest(),
            session_id=auth_session.id,
        )
    )
    return SessionGrant(
        user_id=auth_session.user_id,
        expires_at=auth_session.expires_at,
        refresh_token=token,
    )


async def login(
    session: AsyncSession, payload: LoginRequest, settings: AuthSettings
) -> SessionGrant:
    email = str(payload.email).lower()
    async with session.begin():
        credentials = (
            await session.execute(
                select(User.id, User.is_active, UserCredential.password_hash)
                .join(UserCredential, UserCredential.user_id == User.id)
                .where(User.email == email)
            )
        ).one_or_none()

    password_hash = credentials.password_hash if credentials is not None else None
    valid_password = await verify_password(
        payload.password.get_secret_value(), password_hash, settings
    )
    if credentials is None or not credentials.is_active or not valid_password:
        raise InvalidCredentialsError()

    async with session.begin():
        user_id = await session.scalar(
            select(User.id)
            .join(UserCredential, UserCredential.user_id == User.id)
            .where(
                User.id == credentials.id,
                User.is_active.is_(True),
                UserCredential.password_hash == password_hash,
            )
        )
        if user_id is None:
            raise InvalidCredentialsError()

        auth_session = AuthSession(
            id=uuid4(),
            user_id=user_id,
            expires_at=datetime.now(UTC) + REFRESH_SESSION_LIFETIME,
        )
        session.add(auth_session)
        await session.flush()
        return _issue_refresh_token(session, auth_session)


async def _lock_session(session: AsyncSession, token_hash: bytes) -> AuthSession | None:
    return await session.scalar(
        select(AuthSession)
        .join(RefreshToken, RefreshToken.session_id == AuthSession.id)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update(of=AuthSession)
    )


async def refresh(session: AsyncSession, cookie: str | None) -> SessionGrant:
    token_hash = refresh_token_hash(cookie)
    if token_hash is None:
        raise InvalidRefreshSessionError()

    async with session.begin():
        auth_session = await _lock_session(session, token_hash)
        now = datetime.now(UTC)
        if (
            auth_session is None
            or auth_session.revoked_at is not None
            or auth_session.expires_at <= now
        ):
            raise InvalidRefreshSessionError()

        # Read token state after taking the family lock so a waiting refresh sees the first rotation.
        token = await session.get(RefreshToken, token_hash)
        if token is None:
            raise InvalidRefreshSessionError()
        active = await session.scalar(
            select(User.is_active).where(User.id == auth_session.user_id)
        )
        if token.used_at is None and active:
            token.used_at = now
            return _issue_refresh_token(session, auth_session)

        auth_session.revoked_at = now

    # Raise after commit so replay detection does not roll back the family revocation.
    raise InvalidRefreshSessionError()


async def logout(session: AsyncSession, cookie: str | None) -> None:
    token_hash = refresh_token_hash(cookie)
    if token_hash is None:
        return
    async with session.begin():
        auth_session = await _lock_session(session, token_hash)
        if auth_session is not None and auth_session.revoked_at is None:
            auth_session.revoked_at = datetime.now(UTC)
