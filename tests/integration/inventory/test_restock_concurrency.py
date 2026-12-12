import asyncio

import pytest
from sqlalchemy import text

from tests.factories.shop import create_product, seed_user
from tests.support.locks import wait_for_blocked_requests

pytestmark = pytest.mark.anyio


async def test_concurrent_restock_preserves_both_increments(api) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    product_id = await create_product(client, admin, "RESTOCK", stock=3)

    async with asyncio.TaskGroup() as requests, sessions.begin() as blocker:
        await blocker.execute(
            text("SELECT product_id FROM inventory WHERE product_id = :id FOR UPDATE"),
            {"id": product_id},
        )
        restocks = [
            requests.create_task(
                client.post(
                    "/inventory",
                    json={"product_id": product_id, "available_quantity": quantity},
                    headers=admin,
                )
            )
            for quantity in (4, 6)
        ]
        await wait_for_blocked_requests(
            sessions, "%ON CONFLICT (product_id) DO UPDATE%", 2
        )

    assert [restock.result().status_code for restock in restocks] == [201, 201]
    assert (
        max(restock.result().json()["available_quantity"] for restock in restocks) == 13
    )
    assert (await client.get(f"/inventory/{product_id}")).json()[
        "available_quantity"
    ] == 13
