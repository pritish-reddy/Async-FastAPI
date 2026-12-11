from sqlalchemy.ext.asyncio import AsyncConnection


async def seed_benchmark_data(
    connection: AsyncConnection, *, bench_rows: int, product_rows: int, order_rows: int
) -> None:
    """Populate the fresh benchmark schema on an autocommit connection."""
    await connection.exec_driver_sql("""
        CREATE TABLE bench_products (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name text NOT NULL,
            category text NOT NULL,
            price numeric(12, 2) NOT NULL
        )
        """)
    await connection.exec_driver_sql("SELECT setseed(0.42)")
    await connection.exec_driver_sql(
        """
        INSERT INTO bench_products (name, category, price)
        SELECT CASE WHEN i %% 100 = 0 THEN 'Mechanical keyboard ' || i ELSE 'Product ' || i END,
               CASE WHEN i %% 10 = 0 THEN 'electronics' WHEN i %% 10 < 4 THEN 'clothing' ELSE 'home' END,
               round((random() * 100000)::numeric, 2)
        FROM generate_series(1, %s) AS g(i)
        """,
        (bench_rows,),
    )
    await connection.exec_driver_sql(
        """
        INSERT INTO products (name, sku, price, is_active, created_at)
        SELECT name, 'BENCH-' || id, greatest(price, 0.01), id %% 23 <> 0,
               TIMESTAMPTZ '2025-01-01 00:00:00+00' + id * INTERVAL '1 second'
        FROM bench_products WHERE id <= %s ORDER BY id
        """,
        (product_rows,),
    )
    await connection.exec_driver_sql("""
        INSERT INTO inventory (product_id, available_quantity)
        SELECT id, CASE WHEN mod(id, 4) = 0 THEN 0 ELSE 15 END FROM products WHERE mod(id, 43) <> 0
        """)
    await connection.exec_driver_sql("""
        INSERT INTO users (email) SELECT 'bench-' || i || '@example.com' FROM generate_series(1, 1001) AS g(i)
        """)
    await connection.exec_driver_sql(
        """
        INSERT INTO orders (user_id, status, total_amount, created_at)
        SELECT CASE WHEN i <= %s THEN 1 ELSE 2 + i %% 1000 END,
               (ARRAY['paid','paid','processing','shipped','delivered','delivered','delivered','pending','cancelled','refunded'])[1 + i %% 10],
               40.00,
               TIMESTAMPTZ '2025-01-01 00:00:00+00'
                   + ((i * 37) %% 365) * INTERVAL '1 day'
                   + ((i * 13) %% 86400) * INTERVAL '1 second'
        FROM generate_series(1, %s) AS g(i)
        """,
        (order_rows // 2, order_rows),
    )
    await connection.exec_driver_sql(
        """
        INSERT INTO order_items (order_id, product_id, quantity, unit_price)
        SELECT id, 1 + ((id * 79 + line) %% %s), line, 5 * line + 5
        FROM orders CROSS JOIN generate_series(1, 2) AS g(line)
        """,
        (product_rows,),
    )
    for table in (
        "bench_products",
        "products",
        "inventory",
        "users",
        "orders",
        "order_items",
    ):
        await connection.exec_driver_sql(f"VACUUM (ANALYZE) {table}")
