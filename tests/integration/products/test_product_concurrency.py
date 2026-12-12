import asyncio

import pytest
from sqlalchemy import text

from tests.factories.shop import seed_user
from tests.support.locks import wait_for_blocked_requests

pytestmark = pytest.mark.anyio


async def test_concurrent_product_creation_returns_one_duplicate_conflict(api) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    product = {
        "name": "Race lamp",
        "sku": "ONE-SKU",
        "price": "12.00",
        "description": None,
    }

    async with asyncio.TaskGroup() as requests, sessions.begin() as blocker:
        # Reads can pass the application-level SKU check before inserts proceed.
        await blocker.execute(text("LOCK TABLE products IN SHARE MODE"))
        creates = [
            requests.create_task(client.post("/products", headers=admin, json=product))
            for _ in range(2)
        ]
        await wait_for_blocked_requests(sessions, "INSERT INTO products%", 2)

    created, duplicate = sorted(
        (request.result() for request in creates),
        key=lambda response: response.status_code,
    )
    assert [created.status_code, duplicate.status_code] == [201, 409]
    assert duplicate.json()["error_code"] == "DUPLICATE_SKU"
    async with sessions() as session:
        assert await session.scalar(text("SELECT count(*) FROM products")) == 1
        assert await session.scalar(text("SELECT count(*) FROM inventory")) == 1
