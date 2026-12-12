import pytest
from pydantic import ValidationError

from api_course.auth.schemas import LoginRequest, RegisterRequest


@pytest.mark.parametrize(
    "changes",
    [
        {"email": "missing-at"},
        {"password": "short"},
        {"password": "a" * 129},
        {"password": "a" * 20 + chr(0xD800)},
        {"is_admin": True},
    ],
)
def test_registration_rejects_invalid_or_privileged_input(changes: dict) -> None:
    with pytest.raises(ValidationError):
        RegisterRequest.model_validate(
            {"email": "shopper@example.com", "password": "long-test-passphrase"}
            | changes
        )


def test_login_accepts_short_incorrect_password_for_credential_check() -> None:
    request = LoginRequest.model_validate(
        {"email": "shopper@example.com", "password": "a"}
    )
    assert request.password.get_secret_value() == "a"
