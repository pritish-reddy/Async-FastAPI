from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, SecretStr

from api_course.auth.security import ACCESS_TOKEN_SECONDS


def require_utf8_password(password: SecretStr) -> SecretStr:
    try:
        password.get_secret_value().encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Password must contain valid Unicode characters.") from None
    return password


Password = Annotated[SecretStr, AfterValidator(require_utf8_password)]


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=255, examples=["shopper@example.com"])
    password: Password = Field(
        min_length=15, max_length=128, examples=["sample-long-passphrase"]
    )


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=255, examples=["shopper@example.com"])
    password: Password = Field(
        min_length=1, max_length=128, examples=["sample-long-passphrase"]
    )


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = ACCESS_TOKEN_SECONDS
