import asyncio

import pytest
from sqlalchemy import text

from tests.factories.shop import create_product, seed_user
from tests.support.locks import wait_for_blocked_requests

pytestmark = pytest.mark.anyio


async def test_two_buyers_compete_for_the_last_unit(api) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    alice_id, alice = await seed_user(sessions, "alice")
    bob_id, bob = await seed_user(sessions, "bob")
    product_id = await create_product(client, admin, "LAST-UNIT", stock=1)
    body = {"items": [{"product_id": product_id, "quantity": 1}]}

    async with asyncio.TaskGroup() as requests, sessions.begin() as blocker:
        await blocker.execute(
            text("SELECT id FROM products WHERE id = :id FOR UPDATE"),
            {"id": product_id},
        )
        first = requests.create_task(
            client.post(f"/orders/{alice_id}", json=body, headers=alice)
        )
        second = requests.create_task(
            client.post(f"/orders/{bob_id}", json=body, headers=bob)
        )
        await wait_for_blocked_requests(sessions, "%FROM products%FOR UPDATE%", 2)

    outcomes = sorted(
        (first.result(), second.result()), key=lambda response: response.status_code
    )
    assert [outcome.status_code for outcome in outcomes] == [201, 409]
    assert outcomes[0].json()["total_amount"] == "19.95"
    assert outcomes[1].json()["error_code"] == "INSUFFICIENT_STOCK"
    async with sessions() as session:
        assert await session.scalar(text("SELECT count(*) FROM orders")) == 1
        assert await session.scalar(text("SELECT sum(quantity) FROM order_items")) == 1
        assert (
            await session.scalar(
                text("SELECT available_quantity FROM inventory WHERE product_id = :id"),
                {"id": product_id},
            )
            == 0
        )


async def test_checkout_waiting_on_catalog_change_rechecks_product_availability(
    api,
) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    buyer_id, buyer = await seed_user(sessions, "buyer")
    product_id = await create_product(client, admin, "DISCONTINUED", stock=1)

    async with asyncio.TaskGroup() as requests, sessions.begin() as writer:
        await writer.execute(
            text("UPDATE products SET is_active = false WHERE id = :id"),
            {"id": product_id},
        )
        checkout = requests.create_task(
            client.post(
                f"/orders/{buyer_id}",
                headers=buyer,
                json={"items": [{"product_id": product_id, "quantity": 1}]},
            )
        )
        await wait_for_blocked_requests(sessions, "%FROM products%FOR UPDATE%", 1)

    assert checkout.result().status_code == 404
    assert checkout.result().json()["error_code"] == "PRODUCT_NOT_FOUND"
    async with sessions() as session:
        assert await session.scalar(text("SELECT count(*) FROM orders")) == 0
        assert (
            await session.scalar(
                text("SELECT available_quantity FROM inventory WHERE product_id = :id"),
                {"id": product_id},
            )
            == 1
        )


async def test_reversed_carts_complete_against_the_same_products(api) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    alice_id, alice = await seed_user(sessions, "alice")
    bob_id, bob = await seed_user(sessions, "bob")
    first = await create_product(client, admin, "FIRST", stock=2, price="12.50")
    second = await create_product(client, admin, "SECOND", stock=2, price="7.50")

    async with asyncio.TaskGroup() as requests, sessions.begin() as blocker:
        await blocker.execute(
            text("SELECT id FROM products WHERE id = :id FOR UPDATE"), {"id": first}
        )
        checkouts = [
            requests.create_task(
                client.post(
                    f"/orders/{buyer_id}",
                    headers=headers,
                    json={"items": [{"product_id": p, "quantity": 1} for p in cart]},
                )
            )
            for buyer_id, headers, cart in (
                (alice_id, alice, (first, second)),
                (bob_id, bob, (second, first)),
            )
        ]
        await wait_for_blocked_requests(sessions, "%FROM products%FOR UPDATE%", 2)

    for checkout in checkouts:
        response = checkout.result()
        assert response.status_code == 201, response.text
        assert response.json()["total_amount"] == "20.00"
    async with sessions() as session:
        assert await session.scalar(text("SELECT count(*) FROM orders")) == 2
        assert await session.scalar(text("SELECT count(*) FROM order_items")) == 4
        assert (
            await session.scalar(text("SELECT sum(available_quantity) FROM inventory"))
            == 0
        )
