import asyncio

import pytest
from sqlalchemy import text

from tests.factories.shop import create_product, seed_user
from tests.support.locks import wait_for_blocked_requests

pytestmark = pytest.mark.anyio


async def test_atomic_stock_update_returns_success_when_stock_reaches_zero(api) -> None:
    from api_course.inventory.exceptions import InsufficientStockError
    from api_course.inventory.services import deduct_stock

    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    product_id = await create_product(client, admin, "ONE", stock=1)

    async def deduct_one() -> bool:
        try:
            async with sessions.begin() as session:
                await deduct_stock(session, product_id, 1)
        except InsufficientStockError:
            return False
        return True

    async with asyncio.TaskGroup() as workers, sessions.begin() as blocker:
        await blocker.execute(
            text("SELECT product_id FROM inventory WHERE product_id = :id FOR UPDATE"),
            {"id": product_id},
        )
        attempts = [workers.create_task(deduct_one()) for _ in range(2)]
        await wait_for_blocked_requests(sessions, "UPDATE inventory%RETURNING%", 2)

    assert sorted(attempt.result() for attempt in attempts) == [False, True]
    assert (await client.get(f"/inventory/{product_id}")).json()[
        "available_quantity"
    ] == 0


async def test_stock_service_participates_in_the_caller_transaction(api) -> None:
    from api_course.inventory.services import deduct_stock

    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    product_id = await create_product(client, admin, "ROLLBACK", stock=3)

    async with sessions() as session:
        await deduct_stock(session, product_id, 2)
        assert session.in_transaction()
        await session.rollback()

    assert (await client.get(f"/inventory/{product_id}")).json()[
        "available_quantity"
    ] == 3
