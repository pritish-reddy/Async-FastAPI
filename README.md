# E-commerce Catalog API

A FastAPI and PostgreSQL backend built as part of an async backend engineering course. The current milestone is a working local product catalog with CRUD, soft deletion, and a versioned database schema.

**Course progress** · 5 of 12 lessons completed. The next lesson covers transactions, isolation, and concurrency. [Full course roadmap](COURSE_PROGRESS.md)

## What’s implemented

- **Async database access** with a shared SQLAlchemy engine and connection pool, one session per request, and engine cleanup on shutdown.
- **Product catalog** with separate Pydantic request and response schemas, partial updates, and paginated reads that show only active products.
- **Database constraints** for unique SKUs and positive prices. Prices use Python `Decimal` and PostgreSQL `NUMERIC(12, 2)`.
- **Application error responses** with a readable `detail` and a stable `error_code`, such as `DUPLICATE_SKU` or `PRODUCT_NOT_FOUND`.
- **Initial Alembic migration** that creates the `products` table.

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

## API endpoints

| Method | Path | Success | Behavior |
| --- | --- | --- | --- |
| `GET` | `/health/db` | `200` | Check PostgreSQL connectivity. |
| `POST` | `/products` | `201` | Create a product. Send `description` as text or `null`. |
| `GET` | `/products` | `200` | List active products in ascending ID order. `limit` defaults to `20` and accepts `1–100`. `offset` defaults to `0`. |
| `GET` | `/products/{product_id}` | `200` | Fetch an active product. Missing or inactive products return `404`. |
| `PATCH` | `/products/{product_id}` | `200` | Update supplied fields. Send `description: null` to clear the description. |
| `DELETE` | `/products/{product_id}` | `200` | Mark a product inactive and return a confirmation message. |

Soft-deleted products disappear from catalog reads, and their SKUs remain reserved by the database’s unique constraint.

## Project structure

| Path | Responsibility |
| --- | --- |
| [`src/api_course/main.py`](src/api_course/main.py) | FastAPI app, lifespan, and database health endpoint |
| [`src/api_course/db.py`](src/api_course/db.py) | Async engine, session factory, and shared ORM base |
| [`src/api_course/products/`](src/api_course/products/) | Product routes, schemas, model, and database operations |
| [`src/api_course/exception_handlers.py`](src/api_course/exception_handlers.py) | JSON responses for application errors |
| [`src/api_course/users/`](src/api_course/users/) | User ORM model |
| [`alembic/versions/`](alembic/versions/) | Database migration revisions |

## Current limits

- Product responses currently omit `id`, so the create and list responses alone can’t supply the ID required by the detail, update, and delete routes.
- PATCH validation for `is_active: null` and classification of database constraint errors still need work.
- Catalog writes are unauthenticated and intended for local development. The migration covers the catalog table, and automated integration tests are pending.
