import pytest
from sqlalchemy import text

from tests.factories.shop import create_product, seed_user

pytestmark = pytest.mark.anyio


async def _assert_no_orders(sessions) -> None:
    async with sessions() as session:
        assert await session.scalar(text("SELECT count(*) FROM orders")) == 0
        assert await session.scalar(text("SELECT count(*) FROM order_items")) == 0


async def test_second_item_shortage_rolls_back_the_first_item(api) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    buyer_id, buyer = await seed_user(sessions, "buyer")
    stocked = await create_product(client, admin, "STOCKED", stock=2)
    empty = await create_product(client, admin, "EMPTY")

    response = await client.post(
        f"/orders/{buyer_id}",
        headers=buyer,
        json={"items": [{"product_id": p, "quantity": 1} for p in (empty, stocked)]},
    )
    assert response.status_code == 409, response.text
    assert response.json()["error_code"] == "INSUFFICIENT_STOCK"
    assert (await client.get(f"/inventory/{stocked}")).json()["available_quantity"] == 2
    assert (await client.get(f"/inventory/{empty}")).json()["available_quantity"] == 0
    await _assert_no_orders(sessions)


async def test_checkout_rejects_a_deleted_buyer_with_an_unexpired_token(api) -> None:
    client, sessions, _reads = api
    buyer_id, buyer = await seed_user(sessions, "buyer")
    async with sessions.begin() as session:
        await session.execute(
            text("DELETE FROM users WHERE id = :id"), {"id": buyer_id}
        )

    response = await client.post(
        f"/orders/{buyer_id}",
        headers=buyer,
        json={"items": [{"product_id": 1, "quantity": 1}]},
    )
    assert response.status_code == 404
    assert response.json()["error_code"] == "BUYER_NOT_FOUND"
    await _assert_no_orders(sessions)


@pytest.mark.parametrize(
    "constraint",
    [
        "ALTER TABLE orders ADD CONSTRAINT test_reject_order CHECK (false)",
        "ALTER TABLE order_items ADD CONSTRAINT test_reject_order_item CHECK (false)",
    ],
    ids=["order-insert", "order-item-insert"],
)
async def test_order_write_failure_rolls_back_all_stock(
    postgres_api, constraint: str
) -> None:
    async with postgres_api(raise_app_exceptions=False) as (client, sessions, _reads):
        _, admin = await seed_user(sessions, "admin", admin=True)
        buyer_id, buyer = await seed_user(sessions, "buyer")
        first = await create_product(client, admin, "FIRST", stock=2)
        second = await create_product(client, admin, "SECOND", stock=3)
        async with sessions.begin() as session:
            await session.execute(text(constraint))

        response = await client.post(
            f"/orders/{buyer_id}",
            headers=buyer,
            json={"items": [{"product_id": p, "quantity": 1} for p in (first, second)]},
        )
        assert response.status_code == 500, response.text
        assert "test_reject" not in response.text
        assert (await client.get(f"/inventory/{first}")).json()[
            "available_quantity"
        ] == 2
        assert (await client.get(f"/inventory/{second}")).json()[
            "available_quantity"
        ] == 3
        await _assert_no_orders(sessions)


@pytest.mark.parametrize(
    ("scenario", "status", "error_code"),
    [
        ("missing", 404, "PRODUCT_NOT_FOUND"),
        ("inactive", 404, "PRODUCT_NOT_FOUND"),
        ("overflow", 422, "ORDER_TOTAL_TOO_LARGE"),
    ],
)
async def test_checkout_rejects_invalid_catalog_state(
    api, scenario: str, status: int, error_code: str
) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    buyer_id, buyer = await seed_user(sessions, "buyer")
    price = "9999999999.99" if scenario == "overflow" else "19.95"
    product_id = await create_product(client, admin, "CHECKOUT", stock=5, price=price)
    if scenario == "inactive":
        assert (
            await client.delete(f"/products/{product_id}", headers=admin)
        ).status_code == 200

    response = await client.post(
        f"/orders/{buyer_id}",
        headers=buyer,
        json={
            "items": [
                {
                    "product_id": 999999 if scenario == "missing" else product_id,
                    "quantity": 2,
                }
            ]
        },
    )
    assert response.status_code == status, response.text
    assert response.json()["error_code"] == error_code
    async with sessions() as session:
        assert (
            await session.scalar(
                text("SELECT available_quantity FROM inventory WHERE product_id = :id"),
                {"id": product_id},
            )
            == 5
        )
    await _assert_no_orders(sessions)


@pytest.mark.parametrize(
    "items",
    [
        [],
        [{"product_id": 1, "quantity": 0}],
        [{"product_id": 1, "quantity": -1}],
        [{"product_id": 1, "quantity": 101}],
        [{"product_id": 0, "quantity": 1}],
        [{"product_id": 1, "quantity": 1}, {"product_id": 1, "quantity": 2}],
        [{"product_id": i, "quantity": 1} for i in range(1, 52)],
    ],
    ids=[
        "empty",
        "zero",
        "negative",
        "too-many-units",
        "invalid-id",
        "duplicates",
        "too-many-items",
    ],
)
async def test_checkout_validates_line_items_before_service_queries(
    api, items: list
) -> None:
    client, sessions, reads = api
    buyer_id, buyer = await seed_user(sessions, "buyer")
    reads.clear()
    response = await client.post(
        f"/orders/{buyer_id}", headers=buyer, json={"items": items}
    )
    assert response.status_code == 422, response.text
    assert reads == []
