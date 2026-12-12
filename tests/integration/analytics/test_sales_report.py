from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import update

pytestmark = pytest.mark.anyio


async def test_admin_sales_analytics(api) -> None:
    from api_course.auth.security import create_access_token
    from api_course.auth.settings import get_auth_settings
    from api_course.orders.models import Order, OrderItem, OrderStatus
    from api_course.products.models import Product
    from api_course.users.models import User

    client, sessions, reads = api
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = datetime(2026, 2, 1, tzinfo=UTC)
    async with sessions.begin() as session:
        buyer = User(email="shopper@example.com")
        admin = User(email="admin@example.com", is_admin=True)
        lamp = Product(name="Desk Lamp", sku="LAMP", price=Decimal(20))
        cable = Product(name="Cable", sku="CABLE", price=Decimal(10))
        stand = Product(name="Stand", sku="STAND", price=Decimal(3), is_active=False)
        session.add_all([buyer, admin, lamp, cable, stand])
        await session.flush()

        async def order(status, created_at, *items):
            total = sum(Decimal(price) * quantity for _, price, quantity in items)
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

        await order(OrderStatus.PAID, start, (lamp, "10.00", 2), (cable, "5.00", 1))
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
        assert (await client.get(url, params=params | invalid)).status_code == 422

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
        limited.json()["best_selling_products"] == report["best_selling_products"][:1]
    )

    async with sessions.begin() as session:
        await session.execute(
            update(Product).where(Product.id == lamp.id).values(price=Decimal(1000))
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


async def test_processing_and_shipped_sales_round_average_half_up(api) -> None:
    from sqlalchemy import text

    from tests.factories.shop import create_product, seed_user

    client, sessions, _reads = api
    buyer_id, buyer = await seed_user(sessions, "buyer")
    _, admin = await seed_user(sessions, "admin", admin=True)
    penny = await create_product(client, admin, "PENNY", stock=3, price="0.01")
    for quantity, status in ((1, "processing"), (2, "shipped")):
        order = await client.post(
            f"/orders/{buyer_id}",
            headers=buyer,
            json={"items": [{"product_id": penny, "quantity": quantity}]},
        )
        assert order.status_code == 201, order.text
        async with sessions.begin() as session:
            await session.execute(
                text(
                    "UPDATE orders SET status = :status, created_at = :date WHERE id = :id"
                ),
                {
                    "status": status,
                    "date": datetime(2026, 1, 1, tzinfo=UTC),
                    "id": order.json()["id"],
                },
            )

    report = await client.get(
        "/admin/analytics/sales",
        params={"start_date": "2026-01-01", "end_date": "2026-01-02"},
        headers=admin,
    )
    assert report.status_code == 200
    assert report.json()["sales_revenue"] == "0.03"
    assert report.json()["total_orders"] == 2
    assert report.json()["average_order_value"] == "0.02"
