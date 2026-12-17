# Async FastAPI E-commerce API

An e-commerce backend built with **FastAPI, async SQLAlchemy, PostgreSQL, and Psycopg 3**. The course project is complete. It takes a request from validation and authentication through checkout, database transactions, query optimization, and automated deployment checks.

The [Forma storefront](frontend/README.md) adds a Next.js shop and admin dashboard. [Preview the shop](frontend/docs/storefront.webp) or run the full local demo with `cd frontend && npm ci && npm run demo` after installing the [prerequisites](frontend/README.md#local-demo).

[![CI on main](https://github.com/pritish-reddy/Async-FastAPI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pritish-reddy/Async-FastAPI/actions/workflows/ci.yml)

[Run locally](#run-locally) · [Try checkout](#try-checkout) · [API reference](#api-reference) · [Learn from the code](#learn-from-the-code) · [Run the tests](#run-the-tests)

## What the API does

- **Catalog and inventory.** Browse and search active products, filter by price and stock, and restock as an administrator.
- **Checkout and order history.** Deduct stock and create an order in one transaction. Each line keeps its purchase-time price. Customers can read their own orders, including paginated history.
- **Authentication.** Sign in with a password, use a Bearer JWT for API requests, and renew it through a rotating refresh cookie backed by PostgreSQL.
- **Sales reporting.** Administrators can review order totals, revenue based on historical item prices, and best-selling products for a date range.

## Run locally

Clone the repository and enter it.

```bash
git clone https://github.com/pritish-reddy/Async-FastAPI.git
cd Async-FastAPI
```

### Docker Compose

Use Docker with Compose and OpenSSL. [`compose.yaml`](compose.yaml) starts a local PostgreSQL container, waits for it to become healthy, runs Alembic, and starts the API from a pinned published image. The `pgdata` volume holds the database.

Generate the local secret files once from the repository root. The directory is Git-ignored.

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

Start the stack and check its database connection.

```bash
docker compose up -d --wait
docker compose ps -a
curl -fsS http://127.0.0.1:8000/health/db
```

Expect `db` and `api` to be healthy, `migrate` to show `Exited (0)`, and the health endpoint to return `{"database":true}`. Open [local Swagger UI](http://127.0.0.1:8000/docs). If your local HTTP client drops the Secure refresh cookie, start this local stack with `COMPOSE_AUTH_COOKIE_SECURE=false docker compose up -d --wait`. Use `docker compose down` to stop the stack while retaining its volume. Keep the same secret files with that volume.

### Run from source with uv

Use Python 3.15, [uv](https://docs.astral.sh/uv/getting-started/installation/), and a local PostgreSQL database. The database role running Alembic needs permission to create schema objects and install `pg_trgm`.

Create a Git-ignored `.env` in the repository root. Use your own database connection and generate two independent secrets with `openssl rand -hex 32`.

```dotenv
DATABASE_URL=postgresql+psycopg://catalog_user:local_password@127.0.0.1:5432/catalog_dev
AUTH_JWT_SECRET=<first-generated-secret>
AUTH_PASSWORD_PEPPER=<second-generated-secret>
AUTH_COOKIE_SECURE=false
```

```bash
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked uvicorn api_course.main:app --reload
```

Pydantic reads configuration from `.env` and gives process environment variables precedence. `DB_SLOW_QUERY_MS` defaults to `100`. `BACKEND_CORS_ORIGINS` accepts a JSON array of origins and defaults to empty. The API needs both auth secrets at startup. Alembic can run with just the database URL. [Application settings](src/api_course/config.py)

## Try checkout

Use [Swagger UI](http://127.0.0.1:8000/docs), Apidog, or another HTTP client.

1. **Register and sign in.** Send `POST /auth/register` with `{"email":"shopper@example.com","password":"sample-long-passphrase"}`. Save the returned user ID. Send the same JSON to `POST /auth/login` with `X-CSRF-Protection: 1`. Paste the returned `access_token` into Swagger’s **Authorize** dialog, or send it as `Authorization: Bearer <access_token>`. Try `GET /auth/me` to confirm the token works.
2. **Seed the catalog as a local administrator.** Follow the setup below. With the admin token, create a product with `POST /products` using `{"name":"Desk Lamp","sku":"LAMP-001","description":null,"price":"29.95"}`. Use its returned ID in `POST /inventory` with `{"product_id":1,"available_quantity":5}`. Substitute your actual product ID.
3. **Sign in as the shopper again.** This gives the client the shopper’s access token and refresh cookie. Call `POST /orders/{id}` with the shopper’s **user ID** in the URL and `{"items":[{"product_id":1,"quantity":2}]}` in the body. Use the actual product ID. Expect `201` and a pending order with a total of `"59.90"`. Call `GET /orders/{id}` with the returned **order ID** and check remaining stock on `GET /products/{product_id}`.
4. **Refresh and sign out.** Keep the shopper’s `refresh_session` cookie. Call `POST /auth/refresh` with that cookie and `X-CSRF-Protection: 1`. Use the new access token and replacement cookie. Call `POST /auth/logout` with the same header and current cookie. Swagger requires you to update or clear **Authorize** yourself.

### Set up a local administrator

Register a separate account such as `admin@example.com`. In Compose, open the local database with `docker compose exec db psql -U postgres -d api_course`. If running from source, use your local SQL client with a database operator role. Grant the role to the account you just registered, then sign in as that account.

```sql
UPDATE users
SET is_admin = true
WHERE email = 'admin@example.com'
  AND EXISTS (SELECT 1 FROM user_credentials WHERE user_id = users.id)
RETURNING id, email, is_admin;
```

### How the session works

The access JWT lasts **10 minutes**. The refresh session has a **30-day deadline** from login. The refresh cookie is scoped to `/auth`, is `HttpOnly` and `SameSite=Strict`, and defaults to `Secure`. PostgreSQL stores a digest of each refresh token. Refresh rotates the cookie, and reuse of an old token revokes the session. Send one refresh at a time per session. Logout revokes the refresh session and clears its cookie. An access JWT issued earlier can work until its own expiry. Protected routes check the account’s current active status and admin routes check its current role.

## API reference

Use [Swagger UI](http://127.0.0.1:8000/docs) for request schemas, field examples, and interactive calls. The machine-readable spec is at [`/openapi.json`](http://127.0.0.1:8000/openapi.json).

| Route | Access | Behavior |
| --- | --- | --- |
| `GET /health/db` | Public | Check the PostgreSQL connection. |
| `POST /auth/register`, `POST /users` | Public | Register an account. Passwords must be 15–128 characters. |
| `POST /auth/login` | Credentials and CSRF header | Get an access token and a refresh cookie. |
| `POST /auth/refresh`, `POST /auth/logout` | Refresh cookie and CSRF header | Rotate or revoke the session. Logout returns `204`. |
| `GET /auth/me` | Bearer token | Read your profile. |
| `GET /products`, `GET /products/{product_id}` | Public | Browse or read active products. If the stock row is absent, the product has `inventory: null`. |
| `POST /products`, `PATCH /products/{product_id}`, `DELETE /products/{product_id}` | Admin Bearer token | Manage products. Deleting marks a product inactive and reserves its SKU. |
| `GET /inventory`, `GET /inventory/{product_id}` | Public | List inventory with `limit` and `offset`, or look up stock for an active product. |
| `POST /inventory` | Admin Bearer token | Add units to a product’s stock. |
| `POST /orders/{id}` | Buyer’s Bearer token | Create a pending order for the user ID in the path. |
| `GET /orders`, `GET /orders/{id}` | Bearer token | Read your paginated order history or the order with that ID. A missing or out-of-scope order returns `404`. |
| `GET /admin/analytics/sales` | Admin Bearer token | Report historical merchandise revenue, order counts, and ranked products. |

- **Catalog.** Use `search`, `min_price`, `max_price`, `in_stock`, `sort`, `page`, and `limit`. Search is case-insensitive and treats `%` and `_` literally. Price bounds are inclusive. Use `in_stock=true` for positive stock or `in_stock=false` for zero stock or an absent stock row. Sort options are `newest`, `price_asc`, and `price_desc`. Pages start at 1. `limit` defaults to 20 and accepts up to 100.
- **Order history.** Orders sort newest first, with ID breaking ties. Send the returned `next_cursor` as `cursor` on the next request. Keep the same `product_id` filter when reusing the cursor. Filtered orders still include all their items.
- **Checkout errors.** A stock shortage returns `409 INSUFFICIENT_STOCK`. Duplicate product IDs return `422`. A total above `9,999,999,999.99` returns `422 ORDER_TOTAL_TOO_LARGE`. Application errors include a stable `error_code`.
- **Sales reporting.** Use UTC dates with inclusive `start_date` and exclusive `end_date`. The range can span 1–366 days. The report includes orders with `paid`, `processing`, `shipped`, or `delivered` status. Revenue uses the stored item price times quantity before taxes, fees, discounts, or refunds. `top_n` defaults to 5 and accepts 1–100.

## Learn from the code

Start with one request and trace it through the router, service, response schema, and database. The app is a feature-based modular monolith. Each feature owns its routes and business operations, and the app shares configuration, error handling, and database infrastructure.

| Learn | Read and try |
| --- | --- |
| **Async sessions and dependency injection** | Start with [`main.py`](src/api_course/main.py), [`db.py`](src/api_course/db.py), and the [product router](src/api_course/products/routers.py). Follow `GET /products/{product_id}` from its request-scoped session to its response. |
| **Transactions and concurrent writes** | Read the [checkout service](src/api_course/orders/services.py) and [stock deduction](src/api_course/inventory/services.py). The order operation locks active product rows in a consistent order and uses a conditional update to deduct stock. Run the [checkout concurrency tests](tests/integration/orders/test_checkout_concurrency.py) to see two buyers compete for the last unit. |
| **Relationships, pricing, and pagination** | Compare the order detail and history queries with the [relationship-loading tests](tests/integration/orders/test_relationship_loading.py). Follow the [cursor code](src/api_course/orders/cursor.py) to see how the next page stays scoped to the customer and product filter. Change a catalog price locally and check that past order prices remain accurate. |
| **Migrations and query plans** | Follow the [Alembic revisions](alembic/versions/) for inventory backfill and indexes. Use the [PostgreSQL benchmark report](docs/performance/lesson-09.md) to compare plans, execution time, and buffer use for different query shapes. |
| **Authentication and failure recovery** | Read [password hashing and JWT validation](src/api_course/auth/security.py) and the [refresh transaction](src/api_course/auth/services.py). The [auth transaction tests](tests/integration/auth/test_auth_transactions.py) show how a failed rotation rolls back. |
| **Release checks** | Read the [checkout end-to-end test](tests/e2e/test_checkout_journey.py), [Dockerfile](Dockerfile), and [CI workflow](.github/workflows/ci.yml). Trace how a source change gets tested against PostgreSQL before the image is built. |

The [course notes and roadmap](COURSE_PROGRESS.md) capture earlier milestones, concepts, and exercises from the build.

## Run the tests

Run the unit tests without PostgreSQL.

```bash
uv run --locked pytest -m unit
```

For the full suite, point `API_COURSE_TEST_DATABASE_URL` at a **disposable PostgreSQL instance** with a test role that has `CREATEDB` and can install `pg_trgm`. Pytest creates a migrated template, gives each integration test a fresh database, and cleans up the databases it creates.

```bash
API_COURSE_TEST_DATABASE_URL='postgresql+psycopg://test_user:test_password@127.0.0.1:5432/postgres' \
  uv run --locked pytest --require-postgres
```

The [integration suite](tests/integration/) verifies real lock contention, rollback, authorization, query budgets, and migrations. The [end-to-end suite](tests/e2e/) runs multi-step user journeys through the ASGI app. The query-budget tests count the service reads and serialization, with the authenticated user lookup excluded. The existing budgets are two SELECTs for order detail or nonempty history, one for empty history, one for product detail, and one reporting statement for sales analytics.

## Build and deploy

The [Dockerfile](Dockerfile) installs production dependencies from `uv.lock`, packages the API and migrations, and runs Uvicorn on port `8000` as a non-root user.

```bash
docker build -t api-course:local .
```

GitHub Actions runs Ruff, mypy, the full PostgreSQL-backed pytest suite, and the Docker build on pull requests to `main` and pushes to `main`. With **Wait for CI** enabled, Railway uses the workflow result to gate GitHub autodeploys. [CI workflow](.github/workflows/ci.yml) · [Railway deployment gate](https://docs.railway.com/deployments/github-autodeploys#wait-for-ci)

Supply `DATABASE_URL`, `AUTH_JWT_SECRET`, and `AUTH_PASSWORD_PEPPER` to the deployed API at runtime. Use `AUTH_COOKIE_SECURE=true` with HTTPS. Apply Alembic against the deployment database with a migration role before starting the API. When TLS terminates at a reverse proxy, configure Uvicorn to trust that proxy’s forwarded scheme so the auth origin check sees the public HTTPS URL. Verify database health and the login and refresh flow on the deployed hostname. [Uvicorn proxy settings](https://uvicorn.dev/settings/)

## Current limits

- Orders start as pending. Payments, fulfillment workflows, order idempotency, and stock reservation expiry are outside the completed course project.
- Password reset, email verification, and login rate limiting are follow-up work. Legacy email-only accounts need password enrollment before signing in.
- Two strict expected failures track inventory integer overflow. An unusually large restock can return `500` if the input or resulting stock exceeds PostgreSQL’s integer range. [Regression tests](tests/integration/inventory/test_stock_limits.py)
