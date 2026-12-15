# E-commerce Backend API

A FastAPI and PostgreSQL backend built as part of an async backend engineering course. The project has a local product catalog and now supports inventory management and atomic order creation.

**Engineering checkpoint** · Lesson 9 indexes, query timing, and PostgreSQL benchmark verification are complete. [Course roadmap](COURSE_PROGRESS.md) · [Performance report](docs/performance/lesson-09.md)

## What’s implemented

- **Async database access** with a shared SQLAlchemy engine and connection pool, one session per request, and engine cleanup on shutdown.
- **Product catalog** with literal name search, price and stock filters, validated sorting, and numbered pages of active products.
- **Inventory management** with a zero-stock row created in the same transaction as each new product and atomic restocking with PostgreSQL upserts.
- **Atomic checkout** with one transaction for stock deductions, the order, and its line items. Checkout uses PostgreSQL’s default `READ COMMITTED` isolation, locks active product rows, and deducts stock in ascending product ID order using conditional `UPDATE … RETURNING`.
- **Historical prices** with server-side `Decimal` calculations and PostgreSQL `NUMERIC`. Each order item stores its unit price at checkout. Database constraints enforce unique SKUs, positive product prices and order quantities, and nonnegative stock.
- **Related reads** with customer-scoped order details, cursor-paginated order history, historical line prices, and stock on product detail.
- **Hybrid authentication** with short-lived Bearer JWTs, rotating PostgreSQL-backed refresh sessions, and peppered Argon2id password hashing.
- **Sales analytics** with gross historical merchandise totals and dense product rankings for administrators.
- **Application error responses** with a readable `detail` and a stable `error_code`, such as `DUPLICATE_SKU` or `PRODUCT_NOT_FOUND`.
- **Alembic revisions** for the catalog, users, inventory, orders, order items, and authentication.

## Run locally

You’ll need `uv`, Python 3.15, and a running PostgreSQL instance. Use a development database and a role with permission to apply migrations.

Install the locked dependencies from the repository root.

```bash
uv sync --locked
```

Create a `.env` file in the repository root. Replace the example database URL with your local values, and generate two independent secrets by running `openssl rand -hex 32` twice. Keep the file out of Git. Use `AUTH_COOKIE_SECURE=false` only for local HTTP testing. Cookies default to `Secure` over HTTPS.

```dotenv
DATABASE_URL=postgresql+psycopg://catalog_user:local_password@127.0.0.1:5432/catalog_dev
DB_SLOW_QUERY_MS=100
AUTH_JWT_SECRET=<first-generated-secret>
AUTH_PASSWORD_PEPPER=<second-generated-secret>
AUTH_COOKIE_SECURE=false
```

Application settings are loaded by Pydantic from `.env` in the working directory. Process environment variables take precedence, including those supplied by Docker. `BACKEND_CORS_ORIGINS` accepts a JSON array of origins and defaults to an empty list.

Alembic can run with `DATABASE_URL` alone. The API requires both auth secrets at startup.

Run the migration before starting the development server.

```bash
uv run alembic upgrade head
uv run uvicorn api_course.main:app --reload
```

Use a second terminal to check database connectivity and list the public catalog. You can also explore the routes in your browser. [Swagger UI](http://127.0.0.1:8000/docs)

```bash
curl -fsS http://127.0.0.1:8000/health/db

curl -fsS 'http://127.0.0.1:8000/products?search=lamp&in_stock=false&sort=price_asc&page=1&limit=10'
```

The health check returns `{"database":true}` when PostgreSQL responds.

### Run locally with Docker Compose

`compose.yaml` starts PostgreSQL on this machine, runs Alembic against it, and then starts the API. The `pgdata` volume holds the local data. On the first run, create separate credentials for this stack from the repository root.

```bash
(
  set -eu
  umask 077
  mkdir .env.compose-secrets
  for secret in postgres_admin_password migration_db_password api_db_password auth_jwt_secret auth_password_pepper; do
    openssl rand -hex 32 > ".env.compose-secrets/$secret"
    chmod 0444 ".env.compose-secrets/$secret"
  done
)
```

Keep the secret files with the volume. Start the stack and check its database connection.

```bash
docker compose up -d --wait
curl -fsS http://127.0.0.1:8000/health/db
```

### Sign in and try checkout in Apidog

1. Send `POST /auth/register` with `{"email":"shopper@example.com","password":"sample-long-passphrase"}` and save the returned user ID. Registration requires a password of 15–128 characters.
2. Send the same JSON to `POST /auth/login` with `X-CSRF-Protection: 1`. Save `access_token` from the JSON response and let Apidog retain the `refresh_session` cookie. Use the same host across requests.
3. Set `Authorization: Bearer <access_token>` on `GET /auth/me` and order requests. With active stock in the catalog, submit `POST /orders/{id}` using your user ID and `{"items":[{"product_id":1,"quantity":1}]}`, substituting an actual product ID. `GET /orders/{id}` uses the returned order ID.
4. To renew the access token, send `POST /auth/refresh` with `X-CSRF-Protection: 1` and the cookie. Use the new access token and the rotated cookie. Serialize refresh requests for the same session. `POST /auth/logout` takes the same header and cookie and returns `204`.

The access JWT lasts 10 minutes. The refresh session lasts up to 30 days from login. Its opaque cookie is `HttpOnly`, `SameSite=Strict`, and scoped to `/auth`. PostgreSQL stores token digests and detects reuse of a rotated token. Logout and replay revoke the refresh session. Access JWTs already issued can still work until their 10-minute expiry. Protected routes check the account’s current active state, and admin routes also check the current role.

To try admin routes locally, register a separate account and have the database operator grant it the role. For example, after signing up `admin@example.com`, run the following in your development database. Then sign in as that user and use its Bearer token to create products, add stock, and call sales analytics.

```sql
UPDATE users
SET is_admin = true
WHERE email = 'admin@example.com'
  AND EXISTS (SELECT 1 FROM user_credentials WHERE user_id = users.id);
```

Upgrading preserves existing email-only accounts and their orders. Those accounts need a trusted password-enrollment flow before they can sign in. Use a newly registered account to try authentication locally.

## Deploy with Azure Container Apps and Supabase

Deploy the published API image to Azure Container Apps. Configure ingress for HTTPS on container port `8000`. Azure resolves Key Vault references with a managed identity and injects the values as environment variables for Pydantic Settings. Keep `AUTH_COOKIE_SECURE=true` in Azure. [Configure Azure ingress](https://learn.microsoft.com/en-us/azure/container-apps/ingress-how-to) · [Key Vault references](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets?tabs=azure-portal)

| Key Vault secret | Environment variable | Consumer |
| --- | --- | --- |
| `database-url` | `DATABASE_URL` | API. Use a Supabase PostgreSQL login scoped to the application's tables and sequences. |
| `auth-jwt-secret` | `AUTH_JWT_SECRET` | API. Generate a separate signing secret for this deployment. |
| `auth-password-pepper` | `AUTH_PASSWORD_PEPPER` | API. Generate a separate pepper and retain it for existing password hashes. |
| `migration-database-url` | `DATABASE_URL` | Migration job. Use a login with schema and extension permissions. |

1. In the Supabase project's **Connect** panel, copy the PostgreSQL URL. Use **Direct** where the deployment can reach it and **Session pooler** for an IPv4-only backend. Change the scheme to `postgresql+psycopg://` and URL-encode special characters in the password. Use `sslmode=verify-full` and set `sslrootcert` to the downloaded Supabase CA certificate's path inside the container. The API connects over PostgreSQL, so you can disable the Supabase Data API when the project has no other consumers of it. [PostgreSQL connection options](https://supabase.com/docs/guides/database/connecting-to-postgres) · [Disable the Data API](https://supabase.com/docs/guides/api/securing-your-api#disable-the-data-api)
2. In Key Vault, add the secret values. For an RBAC-enabled vault, grant the API's managed identity **Key Vault Secrets User** access to the three API secrets. Add Key Vault references in the Container App and bind them to the variables in the table. Give the migration job its own identity and access to the migration URL. [Azure secret configuration](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets?tabs=azure-portal)
3. Run a manual Container Apps Job from the same image with the command `alembic upgrade head`. The migration creates `pg_trgm` for catalog search. Confirm the job succeeds before sending traffic to the new API. [Azure jobs](https://learn.microsoft.com/en-us/azure/container-apps/jobs) · [Catalog index migration](alembic/versions/b962ed0f4a31_index_active_product_catalog.py)
4. Over the Azure HTTPS hostname, check `/health/db`, then test signup, login, `/auth/me`, refresh, and logout. The browser auth routes compare the request origin to the API URL, so verify that the app sees the public HTTPS scheme through ingress.

## API endpoints

| Method | Path | Success | Behavior |
| --- | --- | --- | --- |
| `GET` | `/health/db` | `200` | Check PostgreSQL connectivity. |
| `POST` | `/auth/register`, `/users` | `201` | Create an account with an email and password. |
| `POST` | `/auth/login` | `200` | Sign in, return a Bearer JWT, and set the refresh cookie. |
| `POST` | `/auth/refresh` | `200` | Rotate the refresh cookie and return a new access JWT. |
| `POST` | `/auth/logout` | `204` | Revoke the refresh session and clear its cookie. |
| `GET` | `/auth/me` | `200` | Return the authenticated user’s profile. |
| `POST` | `/products` | `201` | Create a product as an administrator. Send `description` as text or `null`. |
| `GET` | `/products` | `200` | Filter and sort active products. Returns `items`, `total`, `page`, `limit`, and `total_pages`. |
| `GET` | `/products/{product_id}` | `200` | Fetch an active product and its inventory. A missing stock row appears as `inventory: null`. Missing or inactive products return `404`. |
| `PATCH` | `/products/{product_id}` | `200` | Update supplied fields as an administrator. Send `description: null` to clear the description. An explicit `is_active: null` returns `422`. |
| `DELETE` | `/products/{product_id}` | `200` | Mark a product inactive as an administrator. |
| `POST` | `/inventory` | `201` | Add `available_quantity` units to the given `product_id` as an administrator. |
| `GET` | `/inventory` | `200` | List inventory rows with `limit` and `offset`. |
| `GET` | `/inventory/{product_id}` | `200` | Read stock for an active product. A missing stock row returns `404 INVENTORY_NOT_FOUND`. |
| `POST` | `/orders/{id}` | `201` | Create a pending order and deduct stock atomically. The buyer ID must match the Bearer token. Each product ID may appear once. |
| `GET` | `/orders/{id}` | `200` | Use an order ID to fetch the customer’s order with all items and their product summaries. Missing or out-of-scope orders return `404`. |
| `GET` | `/orders` | `200` | List the customer’s orders newest first. Returns `items`, `has_more`, and `next_cursor`. Supports the `product_id` filter. |
| `GET` | `/admin/analytics/sales` | `200` | Get gross historical sales metrics for a UTC date range. Requests require verified admin authorization. |

Soft-deleted products disappear from catalog reads, and their SKUs remain reserved by the database’s unique constraint.

### Catalog and order pages

- `GET /products` searches names case-insensitively and treats `%` and `_` literally. Price bounds are inclusive. Sort values are `newest` (default), `price_asc`, and `price_desc`, with product ID breaking ties. `page` starts at `1`, and `limit` defaults to `20` with a maximum of `100`. Send `in_stock=true` for positive stock or `in_stock=false` for zero stock or a missing inventory row. Omit the parameter for both. A missing inventory row appears as `null`.
- `GET /orders` uses descending `(created_at, id)` order. Pass `next_cursor` as `cursor` to continue, keeping the same `product_id` filter. Malformed cursors and cursors from another customer or filter return `400 INVALID_ORDER_CURSOR`. The query scopes every page to the verified customer. The B-tree index on `(user_id, created_at DESC, id DESC)` supports this access pattern.

### Sales reporting rules

Use inclusive `start_date` and exclusive `end_date` in `YYYY-MM-DD` format. Reports group by the order's creation time at UTC day boundaries because payment and completion timestamps are unavailable. The range must span 1–366 days. Qualifying statuses are `paid`, `processing`, `shipped`, and `delivered`.

Revenue sums each qualifying line’s stored `unit_price × quantity` before any adjustments for taxes, discounts, refunds, or fees. Each qualifying order counts once, and average order value rounds to two decimal places. Empty reports return zero totals and an empty ranking. `top_n` defaults to `5` and accepts 1–100. The report returns up to that many products, with dense ranks by units sold and ascending product ID deciding which products fit at a tie cutoff.

The admin route returns `401` for missing or invalid authentication and `403` for a signed-in customer without the administrator role.

## Project structure

| Path | Responsibility |
| --- | --- |
| [`src/api_course/main.py`](src/api_course/main.py) | FastAPI app, lifespan, and database health endpoint |
| [`src/api_course/db.py`](src/api_course/db.py) | Async engine, session factory, and shared ORM base |
| [`src/api_course/auth/`](src/api_course/auth/) | Password credentials, Bearer tokens, refresh sessions, and authorization dependencies |
| [`src/api_course/products/`](src/api_course/products/) | Product routes, schemas, model, and database operations |
| [`src/api_course/inventory/`](src/api_course/inventory/) | Inventory model, stock adjustments, and atomic deductions |
| [`src/api_course/orders/`](src/api_course/orders/) | Order and line-item models, checkout transaction, and API schemas |
| [`src/api_course/analytics/`](src/api_course/analytics/) | Admin sales reporting and response schemas |
| [`src/api_course/exception_handlers.py`](src/api_course/exception_handlers.py) | JSON responses for application errors |
| [`src/api_course/users/`](src/api_course/users/) | User ORM model, public user schema, and registration alias |
| [`alembic/versions/`](alembic/versions/) | Database migration revisions |

## Lesson 6 verification

Manual checks on PostgreSQL confirmed that a new product gets a zero-stock row and that a concurrent duplicate SKU returns `409` with `DUPLICATE_SKU`. Two overlapping checkouts for the last unit created one order and left zero stock. A shortage on the second item rolled back the first deduction and left no order. An earlier run also verified that checkout rejected a product after waiting for its deactivation to commit.

Checkout returns `409 INSUFFICIENT_STOCK` for a shortage, `404 BUYER_NOT_FOUND` for an unknown buyer, and `422 ORDER_TOTAL_TOO_LARGE` for totals above `9,999,999,999.99`. Repeated product IDs return `422` during request validation. The pytest suite exercises these guarantees alongside real PostgreSQL lock contention and rollback.

## Test suite

The pytest suite covers auth and permissions, catalog and inventory CRUD, customer-scoped order reads, historical pricing, analytics, database constraints, and query budgets. Concurrent requests are checked against actual PostgreSQL lock waits. The migration tests cover a fresh upgrade, legacy data preservation, an auth downgrade and re-upgrade, and schema drift. The measured read budgets include serialization and exclude the current-user lookup. [Performance measurements and index migration evidence](docs/performance/lesson-09.md)

| Directory | What runs there |
| --- | --- |
| `tests/unit/` | Request models, password hashing, JWTs, settings, cursor rules, and other Python behavior without a database or network. |
| `tests/integration/` | Feature-specific API, service, and PostgreSQL tests, including rollback, locking, permissions, query counts, and migrations. |
| `tests/e2e/` | Complete user journeys through the ASGI app with independent cookie jars and real PostgreSQL. Deployment-level TLS and reverse-proxy checks belong in the hosted smoke tests. |
| `tests/factories/` and `tests/fixtures/` | Shared test data builders and disposable database setup. |

| Read | SELECTs |
| --- | ---: |
| Order detail | 2 |
| Nonempty order history, with or without a product filter | 2 |
| Empty order history or out-of-scope order lookup | 1 |
| Product detail, including products without a stock row | 1 |
| Nonempty catalog page | 2 |
| Sales analytics | 1 statement |

Run the fast checks without a database.

```bash
uv run --locked pytest -m unit
```

Run the full suite against a **disposable PostgreSQL instance**. Use a role with `CREATEDB` and access to the `pg_trgm` extension. The database in the URL is used to connect to the instance. The fixture creates its own temporary databases, migrates an empty template with Alembic, and gives each integration test a fresh clone. It drops those generated databases at teardown. Each API request uses an independent session. Use `--require-postgres` in CI so a missing test URL fails the run.

```bash
API_COURSE_TEST_DATABASE_URL='postgresql+psycopg://test_user:test_password@127.0.0.1:5432/postgres' \
  uv run --locked pytest --require-postgres -q
```

With the test URL exported, run a layer with `uv run --locked pytest -m integration --require-postgres` or `uv run --locked pytest -m e2e --require-postgres`.

Two strict expected failures track PostgreSQL integer overflow during restocking. One covers a submitted quantity above the column limit, and the other covers an otherwise valid increase that would push stored stock over the limit. Use `pytest --runxfail tests/integration/inventory/test_stock_limits.py` with the disposable database to verify a fix.

## Current limits

- For an existing development database, apply the inventory backfill revision with `uv run alembic upgrade head` to create zero-stock rows for products that lack one.
- Password reset, email verification, and login rate limiting are pending.
- Payments, reservation expiry, request idempotency, and reusable transaction retries are deferred.
