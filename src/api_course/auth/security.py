import hmac
import re
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from uuid import uuid4

import jwt
from anyio import CapacityLimiter, to_thread
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from api_course.auth.exceptions import InvalidAccessTokenError
from api_course.config import Settings

ACCESS_TOKEN_SECONDS = 600
REFRESH_SESSION_LIFETIME = timedelta(days=30)
JWT_ISSUER = "api-course"
JWT_AUDIENCE = "api-course-api"
JWT_ALGORITHM = "HS256"
_PASSWORD_HASH = PasswordHash((Argon2Hasher(),))
_HASH_LIMITER = CapacityLimiter(4)
_DUMMY_HASH = _PASSWORD_HASH.hash(token_urlsafe(32))


def _password_digest(password: str, settings: Settings) -> bytes:
    _, pepper = settings.auth_secrets()
    return hmac.digest(
        pepper.get_secret_value().encode(),
        password.encode(),
        "sha256",
    )


async def hash_password(password: str, settings: Settings) -> str:
    return await to_thread.run_sync(
        _PASSWORD_HASH.hash, _password_digest(password, settings), limiter=_HASH_LIMITER
    )


async def verify_password(
    password: str, stored_hash: str | None, settings: Settings
) -> bool:
    matches = await to_thread.run_sync(
        _PASSWORD_HASH.verify,
        _password_digest(password, settings),
        stored_hash or _DUMMY_HASH,
        limiter=_HASH_LIMITER,
    )
    return stored_hash is not None and matches


def create_access_token(user_id: int, settings: Settings) -> str:
    signing_key, _ = settings.auth_secrets()
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "iat": now,
            "exp": now + timedelta(seconds=ACCESS_TOKEN_SECONDS),
            "jti": uuid4().hex,
            "token_use": "access",
        },
        signing_key.get_secret_value(),
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str, settings: Settings) -> int:
    if len(token) > 2048:
        raise InvalidAccessTokenError()
    signing_key, _ = settings.auth_secrets()
    try:
        claims = jwt.decode(
            token,
            signing_key.get_secret_value(),
            algorithms=[JWT_ALGORITHM],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
            options={
                "require": ["sub", "iss", "aud", "iat", "exp", "jti", "token_use"]
            },
        )
    except jwt.InvalidTokenError:
        raise InvalidAccessTokenError() from None
    subject = claims["sub"]
    if (
        claims["token_use"] != "access"
        or not isinstance(subject, str)
        or not re.fullmatch(r"[1-9][0-9]{0,9}", subject)
    ):
        raise InvalidAccessTokenError()
    user_id = int(subject)
    if user_id > 2_147_483_647:
        raise InvalidAccessTokenError()
    return user_id


def refresh_token_hash(token: str | None) -> bytes | None:
    if token is None or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        return None
    return sha256(token.encode("ascii")).digest()
