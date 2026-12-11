# E-commerce Backend API

A FastAPI and PostgreSQL backend built as part of an async backend engineering course. The project has a local product catalog and now supports inventory management and atomic order creation.

**Course progress** · 5 of 12 lessons completed (41.7%). Lesson 6 covers transactions, isolation, and concurrency. The implementation is in place and final acceptance is pending. Once verified, progress reaches 6 of 12 lessons (50%), followed by joins, relationships, and eager loading in Lesson 7. [Full course roadmap](COURSE_PROGRESS.md)

## What’s implemented

- **Async database access** with a shared SQLAlchemy engine and connection pool, one session per request, and engine cleanup on shutdown.
- **Product catalog** with separate Pydantic request and response schemas, partial updates, and paginated reads that show only active products.
- **Inventory management** with a zero-stock row created in the same transaction as each new product and atomic restocking with PostgreSQL upserts.
- **Atomic checkout** with one transaction for stock deductions, the order, and its line items. Checkout uses PostgreSQL’s default `READ COMMITTED` isolation, locks active product rows, and deducts stock in ascending product ID order using conditional `UPDATE … RETURNING`.
- **Historical prices** with server-side `Decimal` calculations and PostgreSQL `NUMERIC`. Each order item stores its unit price at checkout. Database constraints enforce unique SKUs, positive product prices and order quantities, and nonnegative stock.
- **Related reads** with customer-scoped order details and history, historical line prices, and stock on product detail.
- **Application error responses** with a readable `detail` and a stable `error_code`, such as `DUPLICATE_SKU` or `PRODUCT_NOT_FOUND`.
- **Alembic revisions** for the catalog, users, inventory, orders, and order items.

## Run locally

You’ll need `uv`, Python 3.15, and a running PostgreSQL instance with an empty development database. Use a database role that can create tables in that database.

Install the locked dependencies from the repository root.

```bash
uv sync --locked
```

Create a `.env` file in the repository root. Replace the example credentials and database name with your local values.

```dotenv
DATABASE_URL=postgresql+psycopg://catalog_user:local_password@127.0.0.1:5432/catalog_dev
```

Run the migration before starting the development server.

```bash
uv run alembic upgrade head
uv run uvicorn api_course.main:app --reload
```

Use a second terminal to check database connectivity, create a product, and list the catalog. You can also explore the routes in your browser. [Swagger UI](http://127.0.0.1:8000/docs)

```bash
curl -fsS http://127.0.0.1:8000/health/db

curl -fsS http://127.0.0.1:8000/products \
  -H 'Content-Type: application/json' \
  --data '{"name":"Desk Lamp","sku":"LAMP-001","description":null,"price":"29.95"}'

curl -fsS 'http://127.0.0.1:8000/products?limit=10&offset=0'
```

The health check returns `{"database":true}` when PostgreSQL responds. The first create returns `201`, and the product appears in the list. Reusing the SKU returns `409`.

To try checkout in Swagger UI, use `POST /users` to create a local buyer and copy the returned `id`. Copy the product’s `id` from the catalog, add stock with `POST /inventory`, and submit `POST /orders/{id}` using the buyer ID and an `items` array containing that `product_id` and a positive `quantity`. A successful checkout returns `201` with the order ID, pending status, and total. `GET /products/{product_id}` shows the remaining stock in `inventory.stock`.

## API endpoints

| Method | Path | Success | Behavior |
| --- | --- | --- | --- |
| `GET` | `/health/db` | `200` | Check PostgreSQL connectivity. |
| `POST` | `/products` | `201` | Create a product. Send `description` as text or `null`. |
| `GET` | `/products` | `200` | List active products in ascending ID order. `limit` defaults to `20` and accepts `1–100`. `offset` defaults to `0`. |
| `GET` | `/products/{product_id}` | `200` | Fetch an active product and its inventory. A missing stock row appears as `inventory: null`. Missing or inactive products return `404`. |
| `PATCH` | `/products/{product_id}` | `200` | Update supplied fields. Send `description: null` to clear the description. An explicit `is_active: null` returns `422`. |
| `DELETE` | `/products/{product_id}` | `200` | Mark a product inactive and return a confirmation message. |
| `POST` | `/users` | `201` | Create a local buyer with an email address. |
| `POST` | `/inventory` | `201` | Add `available_quantity` units to the given `product_id`. |
| `GET` | `/inventory` | `200` | List inventory rows with `limit` and `offset`. |
| `GET` | `/inventory/{product_id}` | `200` | Read stock for an active product. A missing stock row returns `404 INVENTORY_NOT_FOUND`. |
| `POST` | `/orders/{id}` | `201` | Use a buyer ID to create a pending order and deduct stock atomically. Each product ID may appear once. |
| `GET` | `/orders/{id}` | `200` | Use an order ID to fetch the customer’s order with all items and their product summaries. Missing or out-of-scope orders return `404`. |
| `GET` | `/orders` | `200` | List the customer’s orders newest first, with descending order ID as the tie-breaker. `limit` defaults to `20` and accepts `1–100`. An optional `product_id` filters orders and preserves all their items. |

Soft-deleted products disappear from catalog reads, and their SKUs remain reserved by the database’s unique constraint.

## Project structure

| Path | Responsibility |
| --- | --- |
| [`src/api_course/main.py`](src/api_course/main.py) | FastAPI app, lifespan, and database health endpoint |
| [`src/api_course/db.py`](src/api_course/db.py) | Async engine, session factory, and shared ORM base |
| [`src/api_course/products/`](src/api_course/products/) | Product routes, schemas, model, and database operations |
| [`src/api_course/inventory/`](src/api_course/inventory/) | Inventory model, stock adjustments, and atomic deductions |
| [`src/api_course/orders/`](src/api_course/orders/) | Order and line-item models, checkout transaction, and API schemas |
| [`src/api_course/exception_handlers.py`](src/api_course/exception_handlers.py) | JSON responses for application errors |
| [`src/api_course/users/`](src/api_course/users/) | Local buyer creation and user ORM model |
| [`alembic/versions/`](alembic/versions/) | Database migration revisions |

## Lesson 6 verification

Manual checks on PostgreSQL confirmed that a new product gets a zero-stock row and that a concurrent duplicate SKU returns `409` with `DUPLICATE_SKU`. Two overlapping checkouts for the last unit created one order and left zero stock. A shortage on the second item rolled back the first deduction and left no order. An earlier run also verified that checkout rejected a product after waiting for its deactivation to commit.

Checkout returns `409 INSUFFICIENT_STOCK` for a shortage, `404 BUYER_NOT_FOUND` for an unknown buyer, and `422 ORDER_TOTAL_TOO_LARGE` for totals above `9,999,999,999.99`. Repeated product IDs return `422` during request validation. Full acceptance and automated regression tests are pending.

## Order read verification

Order reads return `401` in the running app until authentication supplies a verified customer identity. The integration test supplies identity through FastAPI’s dependency override, which is available only to the test harness. Customer IDs in request headers or query strings do not grant access.

The PostgreSQL regression test uses two customers with multiple orders and a third customer with no orders. It checks ownership, history order and limits, full item collections after filtering, historical prices after a catalog price change, and both responses for a product without stock. The measured SELECT counts include response serialization.

| Read | SELECTs |
| --- | ---: |
| Order detail | 2 |
| Nonempty order history, with or without a product filter | 2 |
| Empty order history or out-of-scope order lookup | 1 |
| Product detail, including products without a stock row | 1 |

Run the test against a disposable local PostgreSQL database with a role that can create schemas. The test creates an isolated schema inside a transaction and rolls it back when it finishes.

```bash
API_COURSE_TEST_DATABASE_URL='postgresql+psycopg://catalog_user:local_password@127.0.0.1:5432/catalog_test' \
  uv run pytest -q -s tests/test_related_reads.py
```

## Current limits

- For an existing development database, apply the inventory backfill revision with `uv run alembic upgrade head` to create zero-stock rows for products that lack one.
- Catalog and checkout routes are for local development and currently allow unauthenticated writes.
- Payments, reservation expiry, request idempotency, and reusable transaction retries are deferred.
