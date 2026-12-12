import pytest
from sqlalchemy import text

from tests.factories.shop import seed_user

pytestmark = pytest.mark.anyio


async def test_product_and_initial_stock_are_committed_together(postgres_api) -> None:
    async with postgres_api(raise_app_exceptions=False) as (client, sessions, _reads):
        _, admin = await seed_user(sessions, "admin", admin=True)
        payload = {
            "name": "Desk Light",
            "sku": "ATOMIC",
            "price": "12.25",
            "description": None,
        }
        async with sessions.begin() as session:
            await session.execute(
                text(
                    "ALTER TABLE inventory ADD CONSTRAINT test_reject_initial_stock CHECK (false)"
                )
            )

        failed = await client.post("/products", headers=admin, json=payload)
        assert failed.status_code == 500
        async with sessions.begin() as session:
            assert await session.scalar(text("SELECT count(*) FROM products")) == 0
            assert await session.scalar(text("SELECT count(*) FROM inventory")) == 0
            await session.execute(
                text("ALTER TABLE inventory DROP CONSTRAINT test_reject_initial_stock")
            )

        retried = await client.post("/products", headers=admin, json=payload)
        assert retried.status_code == 201, retried.text
        product_id = retried.json()["id"]
        inventory = await client.get(f"/inventory/{product_id}")
        assert inventory.json() == {"product_id": product_id, "available_quantity": 0}
