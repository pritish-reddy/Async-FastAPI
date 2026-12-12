from base64 import urlsafe_b64encode
from datetime import UTC, datetime

import pytest

from api_course.orders.cursor import OrderHistoryCursor
from api_course.orders.exceptions import InvalidOrderCursorError


@pytest.fixture
def cursor() -> OrderHistoryCursor:
    return OrderHistoryCursor(
        created_at=datetime(2026, 2, 1, 10, 20, 30, 123456, tzinfo=UTC),
        id=42,
        customer_id=7,
        product_id=12,
    )


def test_cursor_round_trips_an_exact_timestamp_and_tie_breaker(
    cursor: OrderHistoryCursor,
) -> None:
    encoded = cursor.encode()
    restored = OrderHistoryCursor.decode(encoded, customer_id=7, product_id=12)
    assert restored == cursor
    assert restored.created_at.microsecond == 123456
    assert restored.id == 42
    assert "=" not in encoded
    assert restored.encode() == encoded


@pytest.mark.parametrize(("customer_id", "product_id"), [(9, 12), (7, 13), (7, None)])
def test_cursor_rejects_a_different_customer_or_filter(
    cursor: OrderHistoryCursor, customer_id: int, product_id: int | None
) -> None:
    with pytest.raises(InvalidOrderCursorError):
        OrderHistoryCursor.decode(
            cursor.encode(), customer_id=customer_id, product_id=product_id
        )


@pytest.mark.parametrize(
    "token",
    [
        "",
        "?" * 3,
        "a" * 513,
        urlsafe_b64encode(b"not-json").decode().rstrip("="),
        urlsafe_b64encode(b'{"id":42}').decode().rstrip("="),
    ],
)
def test_cursor_rejects_malformed_payloads(token: str) -> None:
    with pytest.raises(InvalidOrderCursorError):
        OrderHistoryCursor.decode(token, customer_id=7, product_id=12)


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        ('"id":42', '"id":"42"'),
        ('"id":42', '"id":2147483648'),
        ('"id":42', '"id":0'),
        ('"id":42', '"id":42,"debug":true'),
        ("123456Z", "123456"),
        ("created_at_desc_id_desc", "created_at_asc"),
    ],
)
def test_cursor_rejects_unsupported_claims(
    cursor: OrderHistoryCursor, original: str, replacement: str
) -> None:
    serialized = cursor.model_dump_json()
    assert original in serialized
    encoded = (
        urlsafe_b64encode(serialized.replace(original, replacement).encode())
        .decode()
        .rstrip("=")
    )
    with pytest.raises(InvalidOrderCursorError):
        OrderHistoryCursor.decode(encoded, customer_id=7, product_id=12)


def test_cursor_rejects_noncanonical_padding(cursor: OrderHistoryCursor) -> None:
    with pytest.raises(InvalidOrderCursorError):
        OrderHistoryCursor.decode(cursor.encode() + "=", customer_id=7, product_id=12)
