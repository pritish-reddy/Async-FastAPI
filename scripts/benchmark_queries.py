import argparse
import asyncio
import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any
from uuid import uuid4

from seed_benchmark_data import seed_benchmark_data
from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, create_async_engine

type Query = tuple[str, Any]
EXPLAIN = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "
ORDER_INDEX = "ix_orders_user_created_at_id"
PRODUCT_INDEXES = ("ix_products_active_name_trgm", "ix_products_active_price_id")
ANALYTICS_INDEX = "ix_orders_created_at"


async def capture_app_queries(
    connection: AsyncConnection, depth: int
) -> dict[str, Query]:
    from api_course.analytics.schemas import SalesQuery
    from api_course.analytics.services import get_sales_analytics
    from api_course.orders.cursor import OrderHistoryCursor
    from api_course.orders.services import list_order_history
    from api_course.products.schemas import ProductCatalogQuery, ProductSort
    from api_course.products.services import list_all_products

    anchor = (
        await connection.exec_driver_sql(
            "SELECT created_at, id FROM orders WHERE user_id = 1 "
            "ORDER BY created_at DESC, id DESC LIMIT 1 OFFSET %s",
            (depth - 1,),
        )
    ).one()
    token = OrderHistoryCursor(
        created_at=anchor.created_at, id=anchor.id, customer_id=1, product_id=None
    ).encode()
    queries: dict[str, Query] = {}
    captured: list[Query] = []

    @event.listens_for(connection.sync_connection, "before_cursor_execute")
    def capture(_conn, _cursor, sql, params, _context, _many):
        if sql.lstrip().upper().startswith(("SELECT", "WITH")):
            captured.append((sql, params))

    try:
        async with AsyncSession(bind=connection) as session:
            for name, query in (
                ("catalog_keyboard", ProductCatalogQuery(search="keyboard")),
                ("catalog_product", ProductCatalogQuery(search="product")),
                (
                    "catalog_price",
                    ProductCatalogQuery(
                        min_price=Decimal(1000),
                        max_price=Decimal(2000),
                        sort=ProductSort.PRICE_ASC,
                    ),
                ),
            ):
                captured.clear()
                await list_all_products(session, query)
                queries[f"{name}_count"], queries[f"{name}_page"] = captured

            captured.clear()
            await list_order_history(session, customer_id=1, limit=20)
            queries["orders_first"] = captured[0]
            captured.clear()
            keyset = await list_order_history(
                session, customer_id=1, limit=20, cursor=token
            )
            queries["orders_deep_keyset"] = captured[0]

            for name, start, end in (
                ("sales_narrow", date(2025, 3, 1), date(2025, 3, 2)),
                ("sales_broad", date(2025, 1, 1), date(2026, 1, 1)),
            ):
                captured.clear()
                await get_sales_analytics(
                    session, SalesQuery(start_date=start, end_date=end)
                )
                (queries[name],) = captured
    finally:
        event.remove(connection.sync_connection, "before_cursor_execute", capture)

    sql, params = queries["orders_first"]
    queries["orders_deep_offset"] = (
        sql + " OFFSET %(bench_depth)s",
        {**params, "bench_depth": depth},
    )
    offset_ids = [
        row.id
        for row in (
            await connection.exec_driver_sql(*queries["orders_deep_offset"])
        ).all()
    ]
    assert offset_ids[:20] == [order.id for order in keyset.items]
    return queries


async def measure(
    connection: AsyncConnection, query: Query, runs: int
) -> dict[str, Any]:
    sql, params = query
    plans = []
    for _ in range(runs + 1):
        plan = (await connection.exec_driver_sql(EXPLAIN + sql, params)).scalar_one()[0]
        plans.append(plan)
    warm = plans[1:]
    elapsed = [plan["Execution Time"] for plan in warm]
    middle = median(elapsed)
    representative = min(warm, key=lambda plan: abs(plan["Execution Time"] - middle))
    return {
        "first_ms": plans[0]["Execution Time"],
        "warm_ms": elapsed,
        "median_ms": middle,
        "plan": representative,
    }


async def phase(
    connection: AsyncConnection, name: str, queries: dict[str, Query], runs: int
) -> dict[str, Any]:
    measured = {}
    for label, query in queries.items():
        result = await measure(connection, query, runs)
        measured[label] = result
        print(f"{name:8s} {label:24s} {result['median_ms']:9.3f} ms", flush=True)
    return measured


async def index_sizes(
    connection: AsyncConnection, names: tuple[str, ...]
) -> dict[str, int]:
    rows = (
        await connection.exec_driver_sql(
            "SELECT relname, pg_relation_size(oid) AS bytes FROM pg_class "
            "WHERE relnamespace = current_schema()::regnamespace AND relname = ANY(%s)",
            (list(names),),
        )
    ).all()
    return {row.relname: row.bytes for row in rows}


async def statement_statistics(
    connection: AsyncConnection, query: Query
) -> dict[str, Any]:
    libraries = (
        await connection.exec_driver_sql("SHOW shared_preload_libraries")
    ).scalar_one()
    if "pg_stat_statements" not in libraries:
        return {"available": False, "reason": "pg_stat_statements is not preloaded"}
    await connection.exec_driver_sql(
        "CREATE EXTENSION IF NOT EXISTS pg_stat_statements WITH SCHEMA public"
    )
    for _ in range(5):
        await connection.exec_driver_sql(*query)
    stats = (
        (
            await connection.exec_driver_sql(
                "SELECT calls, rows, mean_exec_time, shared_blks_hit, shared_blks_read "
                "FROM pg_stat_statements WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database()) "
                "AND query ILIKE %s ORDER BY calls DESC LIMIT 1",
                ("SELECT count(*) AS count_1%FROM products%products.name ILIKE%",),
            )
        )
        .mappings()
        .one_or_none()
    )
    if stats is None:
        return {
            "available": True,
            "reason": "The normalized catalog count was not found",
        }
    return {"available": True, "catalog_count": dict(stats)}


async def benchmark(args: argparse.Namespace) -> dict[str, Any]:
    url = os.environ.get("API_COURSE_BENCHMARK_DATABASE_URL")
    if not url or make_url(url).drivername != "postgresql+psycopg":
        raise SystemExit(
            "Set API_COURSE_BENCHMARK_DATABASE_URL to a disposable PostgreSQL database."
        )
    os.environ["DATABASE_URL"] = url
    from api_course.db import Base
    from api_course.main import app

    engine = create_async_engine(
        url, isolation_level="AUTOCOMMIT", hide_parameters=True
    )
    schema = f"perf_{uuid4().hex}"
    try:
        async with engine.connect() as connection:
            await connection.exec_driver_sql(
                "CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public"
            )
            await connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
            try:
                await connection.exec_driver_sql(f"SET search_path TO {schema}, public")
                await connection.run_sync(Base.metadata.create_all, checkfirst=False)
                for index in (*PRODUCT_INDEXES, ORDER_INDEX, ANALYTICS_INDEX):
                    await connection.exec_driver_sql(
                        f"DROP INDEX IF EXISTS {schema}.{index}"
                    )
                await seed_benchmark_data(
                    connection,
                    bench_rows=args.bench_rows,
                    product_rows=args.products,
                    order_rows=args.orders,
                )

                depth = min(50_000, args.orders // 4)
                queries = await capture_app_queries(connection, depth)
                queries.update(
                    {
                        "bench_category_price": (
                            (
                                "SELECT id, name, price FROM bench_products WHERE category = %s "
                                "AND price BETWEEN %s AND %s ORDER BY price, id LIMIT 20"
                            ),
                            ("electronics", 1000, 2000),
                        ),
                        "bench_keyboard": (
                            "SELECT id, name FROM bench_products WHERE name ILIKE %s",
                            ("%keyboard%",),
                        ),
                        "bench_product": (
                            "SELECT id, name FROM bench_products WHERE name ILIKE %s",
                            ("%product%",),
                        ),
                    }
                )
                baseline = await phase(connection, "baseline", queries, args.runs)

                for ddl in (
                    "CREATE INDEX ix_bench_products_category_price_id ON bench_products (category, price, id)",
                    "CREATE INDEX ix_bench_products_name_trgm ON bench_products USING gin (name gin_trgm_ops)",
                    "CREATE INDEX ix_products_active_name_trgm ON products USING gin (name gin_trgm_ops) WHERE is_active IS TRUE",
                    "CREATE INDEX ix_products_active_price_id ON products (price, id) WHERE is_active IS TRUE",
                    f"CREATE INDEX {ORDER_INDEX} ON orders (user_id, created_at DESC, id DESC)",
                    "CREATE INDEX ix_orders_created_at ON orders (created_at)",
                    "ANALYZE products",
                ):
                    await connection.exec_driver_sql(ddl)
                indexed = await phase(connection, "indexed", queries, args.runs)
                sizes = await index_sizes(
                    connection,
                    (
                        *PRODUCT_INDEXES,
                        ORDER_INDEX,
                        ANALYTICS_INDEX,
                        "ix_orders_user_id",
                        "ix_bench_products_category_price_id",
                        "ix_bench_products_name_trgm",
                    ),
                )

                await connection.exec_driver_sql(f"DROP INDEX {schema}.{ORDER_INDEX}")
                await connection.exec_driver_sql(
                    "CREATE INDEX ix_orders_covering_probe ON orders (user_id, created_at DESC, id DESC) INCLUDE (status, total_amount)"
                )
                covering = await phase(
                    connection,
                    "covering",
                    {
                        name: query
                        for name, query in queries.items()
                        if name.startswith("orders_")
                    },
                    args.runs,
                )
                sizes.update(
                    await index_sizes(connection, ("ix_orders_covering_probe",))
                )
                return {
                    "application": app.title,
                    "postgresql": (
                        await connection.exec_driver_sql("SHOW server_version")
                    ).scalar_one(),
                    "settings": {
                        name: (
                            await connection.exec_driver_sql(f"SHOW {name}")
                        ).scalar_one()
                        for name in (
                            "shared_buffers",
                            "work_mem",
                            "track_io_timing",
                            "max_parallel_workers_per_gather",
                            "jit",
                        )
                    },
                    "dataset": {
                        "bench_products": args.bench_rows,
                        "products": args.products,
                        "orders": args.orders,
                        "order_items": args.orders * 2,
                        "offset": depth,
                    },
                    "warm_runs_per_query": args.runs,
                    "queries": {name: sql for name, (sql, _) in queries.items()},
                    "index_bytes": sizes,
                    "pg_stat_statements": await statement_statistics(
                        connection, queries["catalog_keyboard_count"]
                    ),
                    "baseline": baseline,
                    "indexed": indexed,
                    "covering": covering,
                }
            finally:
                await connection.exec_driver_sql("SET search_path TO public")
                await connection.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark Lesson 9 on disposable PostgreSQL."
    )
    parser.add_argument("--bench-rows", type=int, default=1_000_000)
    parser.add_argument("--products", type=int, default=200_000)
    parser.add_argument("--orders", type=int, default=240_000)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (
        not 100 <= args.products <= args.bench_rows
        or args.orders < 100
        or args.runs < 2
    ):
        parser.error(
            "Use at least 100 products and orders, bench-rows >= products, and at least two warm runs."
        )
    report = asyncio.run(benchmark(args))
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
