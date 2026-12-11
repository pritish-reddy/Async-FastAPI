import asyncio
import os
import re
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import event, func, select, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.schema import CreateSchema


def test_related_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    url = os.environ.get("API_COURSE_TEST_DATABASE_URL")
    if not url:
        pytest.skip(
            "Set API_COURSE_TEST_DATABASE_URL to a disposable PostgreSQL database"
        )
    assert make_url(url).drivername == "postgresql+psycopg"
    monkeypatch.setenv("DATABASE_URL", url)
    asyncio.run(_run_related_reads(url, monkeypatch))


async def _run_related_reads(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from api_course.db import Base, get_session
    from api_course.main import app

    engine = create_async_engine(url)
    selects: list[str] = []

    @event.listens_for(engine.sync_engine, "before_cursor_execute")
    def record_select(_conn, _cursor, statement, _params, _context, _many):
        if statement.lstrip().upper().startswith("SELECT"):
            selects.append(statement)

    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                schema = f"related_reads_{uuid4().hex}"
                await connection.execute(CreateSchema(schema))
                await connection.execute(
                    select(func.set_config("search_path", schema, True))
                )
                await connection.run_sync(Base.metadata.create_all)

                sessions = async_sessionmaker(
                    connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )

                async def test_session():
                    async with sessions() as session:
                        yield session

                monkeypatch.setitem(app.dependency_overrides, get_session, test_session)
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://testserver"
                ) as client:
                    await _check_related_reads(client, sessions, selects, monkeypatch)
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


async def _check_related_reads(
    client: httpx.AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    selects: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from api_course.main import app
    from api_course.orders.dependencies import get_order_customer_id
    from api_course.orders.models import Order
    from api_course.products.models import Product

    async def create(path, payload):
        response = await client.post(path, json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    async def get(path, status, expected_selects, **kwargs):
        selects.clear()
        response = await client.get(path, **kwargs)
        assert response.status_code == status, response.text
        assert len(selects) == expected_selects, selects
        print(f"GET {path} -> {status}, {len(selects)} SELECT(s)")
        return response.json()

    alice, bob, carol = [
        (await create("/users", {"email": f"{name}@example.com"}))["id"]
        for name in ("alice", "bob", "carol")
    ]

    async def make_product(name, sku, price):
        product_id = (
            await create(
                "/products",
                {"name": name, "sku": sku, "price": price, "description": None},
            )
        )["id"]
        await create("/inventory", {"product_id": product_id, "available_quantity": 20})
        return product_id

    lamp = await make_product("Desk Lamp", "LAMP-01", "75.00")
    cable = await make_product("Power Cable", "CABLE-01", "10.00")
    stand = await make_product("Desk Stand", "STAND-01", "15.00")

    async def make_order(customer_id, *product_ids):
        order = await create(
            f"/orders/{customer_id}",
            {
                "items": [
                    {"product_id": product_id, "quantity": 1}
                    for product_id in product_ids
                ]
            },
        )
        return order["id"]

    first = await make_order(alice, lamp, cable)
    newest = await make_order(alice, cable, stand)
    older = await make_order(alice, lamp, stand)
    other = await make_order(bob, lamp, stand)
    other_newest = await make_order(bob, cable, stand)

    async with sessions.begin() as session:
        await session.execute(
            update(Order)
            .where(Order.id == older)
            .values(created_at=datetime(2020, 1, 1, tzinfo=UTC))
        )
        unstocked = Product(
            name="Unstocked product", sku="UNSTOCKED", price=Decimal("12.00")
        )
        session.add(unstocked)
        await session.flush()
        unstocked_id = unstocked.id

    assert (
        await client.patch(f"/products/{lamp}", json={"price": "90.00"})
    ).status_code == 200
    assert (await client.delete(f"/products/{stand}")).status_code == 200
    await get(f"/orders/{first}", 401, 0, headers={"X-Customer-ID": str(alice)})
    await get(f"/orders?customer_id={alice}", 401, 0)

    customer_id = alice

    async def test_customer() -> int:
        return customer_id

    monkeypatch.setitem(app.dependency_overrides, get_order_customer_id, test_customer)

    detail = await get(f"/orders/{first}", 200, 2)
    assert detail["user_id"] == alice and detail["total_amount"] == "85.00"
    assert "user" not in detail and "email" not in detail
    assert detail["items"][0] == {
        "product_id": lamp,
        "quantity": 1,
        "unit_price": "75.00",
        "product": {"id": lamp, "name": "Desk Lamp", "sku": "LAMP-01"},
    }
    assert [item["product_id"] for item in detail["items"]] == [lamp, cable]
    assert re.search(r"\b(description|price)\b", selects[1]) is None

    foreign = await get(f"/orders/{other}", 404, 1)
    missing = await get("/orders/999999", 404, 1)
    assert foreign["error_code"] == missing["error_code"] == "ORDER_NOT_FOUND"

    history = await get("/orders?limit=20", 200, 2)
    assert [order["id"] for order in history] == [newest, first, older]
    assert history[0]["created_at"] == history[1]["created_at"]
    await get("/orders?limit=0", 422, 0)
    await get("/orders?limit=101", 422, 0)
    await get("/orders?product_id=0", 422, 0)

    filtered = await get(f"/orders?product_id={lamp}&limit=2", 200, 2)
    assert [order["id"] for order in filtered] == [first, older]
    assert [[item["product_id"] for item in order["items"]] for order in filtered] == [
        [lamp, cable],
        [lamp, stand],
    ]
    assert filtered[1]["items"][1]["product"]["name"] == "Desk Stand"
    limited = await get(f"/orders?product_id={lamp}&limit=1", 200, 2)
    assert [order["id"] for order in limited] == [first]

    customer_id = bob
    bob_history = await get("/orders", 200, 2)
    assert [order["id"] for order in bob_history] == [other_newest, other]
    await get(f"/orders/{first}", 404, 1)
    customer_id = carol
    assert await get("/orders", 200, 1) == []

    product = await get(f"/products/{lamp}", 200, 1)
    assert product["price"] == "90.00" and product["inventory"] == {"stock": 17}
    assert "updated_at" not in selects[0]
    assert (await get(f"/products/{unstocked_id}", 200, 1))["inventory"] is None
    assert (await get(f"/inventory/{unstocked_id}", 404, 2))[
        "error_code"
    ] == "INVENTORY_NOT_FOUND"
    await get(f"/products/{stand}", 404, 1)
    assert await get(f"/inventory/{lamp}", 200, 2) == {
        "product_id": lamp,
        "available_quantity": 17,
    }
