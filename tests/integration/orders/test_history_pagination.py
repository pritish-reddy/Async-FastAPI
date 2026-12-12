import json
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

pytestmark = pytest.mark.anyio


async def test_customer_keyset_pages(api, monkeypatch) -> None:
    from api_course.main import app
    from api_course.orders.dependencies import get_order_customer_id
    from api_course.orders.models import Order, OrderItem
    from api_course.products.models import Product
    from api_course.users.models import User

    client, sessions, reads = api
    timestamp = datetime(2026, 1, 1, 10, 0, 0, 432100, tzinfo=UTC)
    async with sessions.begin() as session:
        alice = User(email="alice@example.com")
        bob = User(email="bob@example.com")
        lamp = Product(name="Desk Lamp", sku="LAMP", price=Decimal(10))
        cable = Product(name="Cable", sku="CABLE", price=Decimal(5))
        session.add_all([alice, bob, lamp, cable])
        await session.flush()

    async def make_order(buyer_id, created_at):
        async with sessions.begin() as session:
            order = Order(
                user_id=buyer_id,
                total_amount=Decimal(15),
                created_at=created_at,
            )
            session.add(order)
            await session.flush()
            session.add_all(
                [
                    OrderItem(
                        order_id=order.id,
                        product_id=lamp.id,
                        quantity=1,
                        unit_price=Decimal(10),
                    ),
                    OrderItem(
                        order_id=order.id,
                        product_id=cable.id,
                        quantity=1,
                        unit_price=Decimal(5),
                    ),
                ]
            )
        return order.id

    same_time = [await make_order(alice.id, timestamp) for _ in range(5)]
    old = await make_order(alice.id, timestamp - timedelta(seconds=1))
    foreign_order = await make_order(bob.id, timestamp)
    expected = [*reversed(same_time), old]

    assert (
        await client.get("/orders", headers={"X-Customer-ID": str(alice.id)})
    ).status_code == 401
    customer_id = alice.id

    async def test_customer() -> int:
        return customer_id

    monkeypatch.setitem(app.dependency_overrides, get_order_customer_id, test_customer)

    async def page(cursor: str | None = None, **filters):
        params = {"limit": 2, **filters}
        if cursor is not None:
            params["cursor"] = cursor
        reads.clear()
        response = await client.get("/orders", params=params)
        assert response.status_code == 200, response.text
        assert len(reads) == 2, reads
        return response.json()

    async def walk(first_page):
        seen = [order["id"] for order in first_page["items"]]
        while first_page["has_more"]:
            assert first_page["next_cursor"]
            first_page = await page(first_page["next_cursor"])
            seen.extend(order["id"] for order in first_page["items"])
            assert len(seen) <= len(expected)
        assert first_page["next_cursor"] is None
        return seen

    assert await walk(await page()) == expected
    first_page = await page()
    original_cursor = first_page["next_cursor"]
    newer = await make_order(alice.id, timestamp + timedelta(seconds=1))
    assert await walk(first_page) == expected
    assert (await page())["items"][0]["id"] == newer

    filtered = await page(product_id=lamp.id)
    continuation = await page(filtered["next_cursor"], product_id=lamp.id)
    assert all(len(order["items"]) == 2 for order in continuation["items"])

    cursor_data = json.loads(
        urlsafe_b64decode(original_cursor + "=" * (-len(original_cursor) % 4))
    )
    cursor_data["sort"] = "incompatible"
    wrong_sort = (
        urlsafe_b64encode(json.dumps(cursor_data).encode()).rstrip(b"=").decode()
    )
    for params in (
        {"cursor": "!bad"},
        {"cursor": ""},
        {"cursor": wrong_sort},
        {"cursor": original_cursor, "product_id": lamp.id},
        {"cursor": filtered["next_cursor"], "product_id": cable.id},
    ):
        reads.clear()
        response = await client.get("/orders", params=params)
        assert (
            response.status_code == 400
            and response.json()["error_code"] == "INVALID_ORDER_CURSOR"
        )
        assert not reads

    assert (
        await client.get(
            "/orders", params={"cursor": original_cursor, "sort": "oldest"}
        )
    ).status_code == 422

    customer_id = bob.id
    reused = await client.get("/orders", params={"cursor": original_cursor})
    assert reused.status_code == 400
    assert (await client.get(f"/orders/{same_time[0]}")).status_code == 404
    assert [order["id"] for order in (await page())["items"]] == [foreign_order]
