from functools import lru_cache
from typing import Annotated, Self

from fastapi import Depends
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class DBEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    database_url: SecretStr
    db_slow_query_ms: FiniteFloat = Field(default=100.0, ge=0)
    backend_cors_origins: tuple[str, ...] = ()
    auth_jwt_secret: SecretStr | None = Field(default=None, min_length=32)
    auth_password_pepper: SecretStr | None = Field(default=None, min_length=32)
    auth_cookie_secure: bool = True

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError, ValueError:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL URL.") from None
        if url.drivername != "postgresql+psycopg":
            raise ValueError("DATABASE_URL must use postgresql+psycopg.")
        return value

    @model_validator(mode="after")
    def require_distinct_auth_secrets(self) -> Self:
        if (
            self.auth_jwt_secret is not None
            and self.auth_jwt_secret == self.auth_password_pepper
        ):
            raise ValueError("Use separate JWT signing and password pepper secrets.")
        return self

    def auth_secrets(self) -> tuple[SecretStr, SecretStr]:
        if self.auth_jwt_secret is None or self.auth_password_pepper is None:
            raise RuntimeError(
                "AUTH_JWT_SECRET and AUTH_PASSWORD_PEPPER must be set for the API."
            )
        return self.auth_jwt_secret, self.auth_password_pepper


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # Loaded from the environment.


SettingsDep = Annotated[Settings, Depends(get_settings)]
