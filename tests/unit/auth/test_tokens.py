from datetime import UTC, datetime, timedelta
from hashlib import sha256

import jwt
import pytest
from pydantic import SecretStr, ValidationError

from api_course.auth.exceptions import InvalidAccessTokenError
from api_course.auth.security import (
    create_access_token,
    decode_access_token,
    refresh_token_hash,
)
from api_course.config import Settings


@pytest.fixture
def auth_settings() -> Settings:
    return Settings(
        database_url=SecretStr("postgresql+psycopg:///unit_tests"),
        auth_jwt_secret=SecretStr("test-only-synthetic-signing-secret"),
        auth_password_pepper=SecretStr("test-only-synthetic-password-pepper"),
        auth_cookie_secure=True,
    )


def test_access_jwt_round_trip_has_fixed_lifetime(auth_settings: Settings) -> None:
    token = create_access_token(42, auth_settings)
    assert decode_access_token(token, auth_settings) == 42

    claims = jwt.decode(token, options={"verify_signature": False})
    assert claims["sub"] == "42"
    assert claims["exp"] - claims["iat"] == 600
    assert "is_admin" not in claims and "email" not in claims


@pytest.mark.parametrize(
    ("claim", "new_value"),
    [
        ("iss", "other-issuer"),
        ("aud", "other-api"),
        ("token_use", "refresh"),
        ("sub", "0"),
        ("sub", "2147483648"),
        ("sub", 42),
        ("jti", None),
    ],
)
def test_access_jwt_rejects_invalid_or_missing_claims(
    auth_settings: Settings, claim: str, new_value: object
) -> None:
    claims = jwt.decode(
        create_access_token(42, auth_settings), options={"verify_signature": False}
    )
    if new_value is None:
        del claims[claim]
    else:
        claims[claim] = new_value
    altered = jwt.encode(
        claims, auth_settings.auth_secrets()[0].get_secret_value(), algorithm="HS256"
    )
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(altered, auth_settings)


@pytest.mark.parametrize(
    "kind", ["wrong-key", "wrong-algorithm", "expired", "oversized"]
)
def test_access_jwt_rejects_invalid_signatures_or_expiry(
    auth_settings: Settings, kind: str
) -> None:
    key = auth_settings.auth_secrets()[0].get_secret_value()
    claims = jwt.decode(
        create_access_token(42, auth_settings), options={"verify_signature": False}
    )
    if kind == "wrong-key":
        token = jwt.encode(
            claims, "a-different-synthetic-signing-secret", algorithm="HS256"
        )
    elif kind == "wrong-algorithm":
        token = jwt.encode(claims, key * 2, algorithm="HS384")
    elif kind == "expired":
        claims["iat"] = datetime.now(UTC) - timedelta(minutes=11)
        claims["exp"] = datetime.now(UTC) - timedelta(minutes=1)
        token = jwt.encode(claims, key, algorithm="HS256")
    else:
        token = "a" * 2049
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, auth_settings)


@pytest.mark.parametrize("token", [None, "", "a" * 42, ("a" * 42) + "+", "é" * 43])
def test_refresh_digest_rejects_malformed_cookie(token: str | None) -> None:
    assert refresh_token_hash(token) is None


def test_refresh_digest_uses_sha256() -> None:
    token = "a" * 43
    assert refresh_token_hash(token) == sha256(token.encode()).digest()


def test_auth_settings_require_independent_secrets() -> None:
    shared = SecretStr("synthetic-shared-secret-for-test-only")
    with pytest.raises(ValidationError, match="Use separate"):
        Settings(
            database_url=SecretStr("postgresql+psycopg:///unit_tests"),
            auth_jwt_secret=shared,
            auth_password_pepper=shared,
        )
