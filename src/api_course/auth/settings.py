from functools import lru_cache
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AUTH_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    jwt_secret: SecretStr = Field(min_length=32)
    password_pepper: SecretStr = Field(min_length=32)
    cookie_secure: bool = True

    @model_validator(mode="after")
    def require_distinct_secrets(self) -> Self:
        if self.jwt_secret == self.password_pepper:
            raise ValueError("Use separate JWT signing and password pepper secrets.")
        return self


@lru_cache(maxsize=1)
def get_auth_settings() -> AuthSettings:
    return AuthSettings()  # type: ignore[call-arg]  # Loaded from the environment.
