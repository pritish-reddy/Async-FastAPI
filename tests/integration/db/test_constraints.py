import pytest
from psycopg import Error
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    ("statement", "constraint", "sqlstates"),
    [
        ("UPDATE products SET price = 0", "ck_products_price", {"23514"}),
        (
            "UPDATE inventory SET available_quantity = -1",
            "ck_inventory_non_negative_quantity",
            {"23514"},
        ),
        ("UPDATE orders SET status = 'unknown'", "ck_orders_valid_status", {"23514"}),
        (
            "UPDATE orders SET total_amount = -1",
            "ck_orders_non_negative_total",
            {"23514"},
        ),
        (
            "UPDATE order_items SET quantity = 0",
            "ck_quantity_always_positive",
            {"23514"},
        ),
        (
            "UPDATE order_items SET unit_price = -1",
            "ck_unit_price_non_negative",
            {"23514"},
        ),
        (
            (
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) "
                "SELECT order_id, product_id, 1, 1 FROM order_items"
            ),
            "uq_order_items_order_product",
            {"23505"},
        ),
        ("DELETE FROM products", "order_items_product_id_fkey", {"23001", "23503"}),
    ],
    ids=[
        "price",
        "stock",
        "status",
        "total",
        "quantity",
        "snapshot-price",
        "duplicate-item",
        "product-fk",
    ],
)
async def test_constraints_hold_when_api_validation_is_bypassed(
    api, statement: str, constraint: str, sqlstates: set[str]
) -> None:
    _client, sessions, _reads = api
    async with sessions.begin() as session:
        user_id = await session.scalar(
            text("INSERT INTO users (email) VALUES ('seed@example.com') RETURNING id")
        )
        product_id = await session.scalar(
            text(
                "INSERT INTO products (name, sku, price) VALUES ('Seed', 'SEED', 10) RETURNING id"
            )
        )
        await session.execute(
            text(
                "INSERT INTO inventory (product_id, available_quantity) VALUES (:product, 3)"
            ),
            {"product": product_id},
        )
        order_id = await session.scalar(
            text(
                "INSERT INTO orders (user_id, status, total_amount) VALUES (:buyer, 'pending', 10) RETURNING id"
            ),
            {"buyer": user_id},
        )
        await session.execute(
            text(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (:id, :product, 1, 10)"
            ),
            {"id": order_id, "product": product_id},
        )

    with pytest.raises(IntegrityError) as error:
        async with sessions.begin() as session:
            await session.execute(text(statement))

    original = error.value.orig
    assert isinstance(original, Error)
    assert original.sqlstate in sqlstates
    assert original.diag.constraint_name == constraint
