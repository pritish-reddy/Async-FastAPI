import asyncio
import json
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import update


def test_catalog_filters_and_numbered_pages(postgres_api) -> None:
    async def run() -> None:
        from api_course.inventory.models import Inventory
        from api_course.products.models import Product

        async with postgres_api() as (client, sessions, reads):
            async with sessions.begin() as session:
                percent = Product(
                    name="Desk 100% Lamp", sku="PERCENT", price=Decimal(12)
                )
                underscore = Product(
                    name="Desk_Lamp", sku="UNDERSCORE", price=Decimal(18)
                )
                missing = Product(name="Desk spare", sku="MISSING", price=Decimal(18))
                expensive = Product(
                    name="DeskXLamp", sku="EXPENSIVE", price=Decimal(30)
                )
                inactive = Product(
                    name="Desk hidden 100%",
                    sku="HIDDEN",
                    price=Decimal(20),
                    is_active=False,
                )
                session.add_all([percent, underscore, missing, expensive, inactive])
                await session.flush()
                session.add_all(
                    [
                        Inventory(product_id=percent.id, available_quantity=3),
                        Inventory(product_id=underscore.id, available_quantity=0),
                        Inventory(product_id=expensive.id, available_quantity=5),
                        Inventory(product_id=inactive.id, available_quantity=7),
                    ]
                )

            async def catalog(**params):
                reads.clear()
                response = await client.get("/products", params=params)
                assert response.status_code == 200, response.text
                body = response.json()
                assert len(reads) == (2 if body["items"] else 1), reads
                return body

            for params in (
                {"min_price": "20", "max_price": "10"},
                {"min_price": "-1"},
                {"limit": 101},
                {"page": 0},
                {"sort": "bad-sort"},
            ):
                assert (await client.get("/products", params=params)).status_code == 422

            assert [item["id"] for item in (await catalog(search="%"))["items"]] == [
                percent.id
            ]
            assert [item["id"] for item in (await catalog(search="_"))["items"]] == [
                underscore.id
            ]
            filtered = await catalog(
                search="dEsK", in_stock="true", min_price="12", max_price="18"
            )
            assert filtered["total"] == 1
            assert filtered["items"][0]["id"] == percent.id
            assert filtered["items"][0]["inventory"] == {"stock": 3}
            out = await catalog(
                in_stock="false", min_price="18", max_price="18", sort="price_asc"
            )
            assert out["total"] == 2
            assert [(item["id"], item["inventory"]) for item in out["items"]] == [
                (underscore.id, {"stock": 0}),
                (missing.id, None),
            ]

            page = await catalog(sort="price_asc", limit=2, page=2)
            assert {
                key: page[key] for key in ("total", "page", "limit", "total_pages")
            } == {
                "total": 4,
                "page": 2,
                "limit": 2,
                "total_pages": 2,
            }
            assert [item["id"] for item in page["items"]] == [missing.id, expensive.id]
            assert [
                item["id"] for item in (await catalog(sort="price_desc"))["items"]
            ] == [
                expensive.id,
                missing.id,
                underscore.id,
                percent.id,
            ]
            assert [item["id"] for item in (await catalog())["items"]] == [
                expensive.id,
                missing.id,
                underscore.id,
                percent.id,
            ]
            assert await catalog(search="absent") == {
                "items": [],
                "total": 0,
                "page": 1,
                "limit": 20,
                "total_pages": 0,
            }
            assert (await catalog(page=3, limit=2))["total"] == 4

    asyncio.run(run())


def test_customer_keyset_pages(postgres_api, monkeypatch) -> None:
    async def run() -> None:
        from api_course.main import app
        from api_course.orders.dependencies import get_order_customer_id
        from api_course.orders.models import Order, OrderItem
        from api_course.products.models import Product
        from api_course.users.models import User

        async with postgres_api() as (client, sessions, reads):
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

            monkeypatch.setitem(
                app.dependency_overrides, get_order_customer_id, test_customer
            )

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
                urlsafe_b64encode(json.dumps(cursor_data).encode())
                .rstrip(b"=")
                .decode()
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

    asyncio.run(run())


def test_admin_sales_analytics(postgres_api) -> None:
    async def run() -> None:
        from api_course.auth.security import create_access_token
        from api_course.auth.settings import get_auth_settings
        from api_course.orders.models import Order, OrderItem, OrderStatus
        from api_course.products.models import Product
        from api_course.users.models import User

        async with postgres_api() as (client, sessions, reads):
            start = datetime(2026, 1, 1, tzinfo=UTC)
            end = datetime(2026, 2, 1, tzinfo=UTC)
            async with sessions.begin() as session:
                buyer = User(email="shopper@example.com")
                admin = User(email="admin@example.com", is_admin=True)
                lamp = Product(name="Desk Lamp", sku="LAMP", price=Decimal(20))
                cable = Product(name="Cable", sku="CABLE", price=Decimal(10))
                stand = Product(
                    name="Stand", sku="STAND", price=Decimal(3), is_active=False
                )
                session.add_all([buyer, admin, lamp, cable, stand])
                await session.flush()

                async def order(status, created_at, *items):
                    total = sum(
                        Decimal(price) * quantity for _, price, quantity in items
                    )
                    record = Order(
                        user_id=buyer.id,
                        status=status,
                        total_amount=total,
                        created_at=created_at,
                    )
                    session.add(record)
                    await session.flush()
                    session.add_all(
                        [
                            OrderItem(
                                order_id=record.id,
                                product_id=product.id,
                                unit_price=Decimal(price),
                                quantity=quantity,
                            )
                            for product, price, quantity in items
                        ]
                    )

                await order(
                    OrderStatus.PAID, start, (lamp, "10.00", 2), (cable, "5.00", 1)
                )
                await order(
                    OrderStatus.DELIVERED,
                    start + timedelta(days=1),
                    (lamp, "11.00", 1),
                    (cable, "6.00", 2),
                    (stand, "1.00", 1),
                )
                for status in (
                    OrderStatus.PENDING,
                    OrderStatus.CANCELLED,
                    OrderStatus.REFUNDED,
                ):
                    await order(status, start, (stand, "99.00", 1))
                await order(OrderStatus.SHIPPED, end, (stand, "99.00", 1))
                await order(
                    OrderStatus.PROCESSING,
                    start - timedelta(microseconds=1),
                    (stand, "99.00", 1),
                )

            url = "/admin/analytics/sales"
            params = {"start_date": "2026-01-01", "end_date": "2026-02-01", "top_n": 5}
            reads.clear()
            denied = await client.get(url, params=params, headers={"X-Admin": "true"})
            assert denied.status_code == 401 and not reads

            token = create_access_token(buyer.id, get_auth_settings())
            assert (
                await client.get(
                    url, params=params, headers={"Authorization": f"Bearer {token}"}
                )
            ).status_code == 403
            token = create_access_token(admin.id, get_auth_settings())
            client.headers["Authorization"] = f"Bearer {token}"
            for invalid in (
                {"top_n": 101},
                {"end_date": "2026-01-01"},
                {"end_date": "2028-01-01"},
            ):
                assert (
                    await client.get(url, params=params | invalid)
                ).status_code == 422

            reads.clear()
            response = await client.get(url, params=params)
            assert response.status_code == 200, response.text
            assert len(reads) == 2 and "dense_rank()" in reads[1].lower()
            report = response.json()
            assert report == {
                "sales_revenue": "49.00",
                "total_orders": 2,
                "average_order_value": "24.50",
                "units_sold": 7,
                "best_selling_products": [
                    {
                        "product_id": lamp.id,
                        "name": "Desk Lamp",
                        "units_sold": 3,
                        "rank": 1,
                    },
                    {
                        "product_id": cable.id,
                        "name": "Cable",
                        "units_sold": 3,
                        "rank": 1,
                    },
                    {
                        "product_id": stand.id,
                        "name": "Stand",
                        "units_sold": 1,
                        "rank": 2,
                    },
                ],
            }
            limited = await client.get(url, params=params | {"top_n": 1})
            assert (
                limited.json()["best_selling_products"]
                == report["best_selling_products"][:1]
            )

            async with sessions.begin() as session:
                await session.execute(
                    update(Product)
                    .where(Product.id == lamp.id)
                    .values(price=Decimal(1000))
                )
            assert (await client.get(url, params=params)).json() == report
            empty = await client.get(
                url, params={"start_date": "2025-01-01", "end_date": "2025-02-01"}
            )
            assert empty.json() == {
                "sales_revenue": "0.00",
                "total_orders": 0,
                "average_order_value": "0.00",
                "units_sold": 0,
                "best_selling_products": [],
            }

    asyncio.run(run())
