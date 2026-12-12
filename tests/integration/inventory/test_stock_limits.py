import pytest
from sqlalchemy.exc import DataError

from tests.factories.shop import create_product, seed_user

pytestmark = pytest.mark.anyio


@pytest.mark.xfail(
    strict=True,
    raises=DataError,
    reason="Inventory restocking can overflow PostgreSQL INTEGER and surface as HTTP 500.",
)
@pytest.mark.parametrize(
    ("starting_stock", "added", "expected_status"),
    [(0, 2_147_483_648, 422), (2_147_483_647, 1, 409)],
    ids=["request-overflow", "accumulated-overflow"],
)
async def test_inventory_overflow_has_an_explicit_api_error(
    api, starting_stock: int, added: int, expected_status: int
) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    product_id = await create_product(client, admin, "LIMIT", stock=starting_stock)

    response = await client.post(
        "/inventory",
        headers=admin,
        json={"product_id": product_id, "available_quantity": added},
    )
    assert response.status_code == expected_status, response.text
    current = await client.get(f"/inventory/{product_id}")
    assert current.json()["available_quantity"] == starting_stock
