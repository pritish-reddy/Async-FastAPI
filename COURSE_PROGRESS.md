# Async SQLAlchemy and PostgreSQL Backend Course

## Project

Production-oriented e-commerce REST API.

Package: api_course

Architecture: src layout, feature-based modular monolith.

Technology: FastAPI, async SQLAlchemy 2.x, PostgreSQL, Psycopg 3, Pydantic v2, Pydantic Settings, uv.

## Current checkpoint

- Latest engineering milestone: Lesson 9 indexes, query optimization, and instrumentation complete.
- Lesson 9 verification: PostgreSQL benchmarks, migration round trip, and regression checks passed.
- Latest learner-reported completion: 6 of 12 lessons (50%). Later learner assessments are unrecorded.
- Next course topic: Pagination, bulk operations, and upserts.
- Production readiness: Not yet achieved.

Course progress represents learning milestones, not verified project completeness.

## Completed lessons

### Lesson 1 — Context managers and resource management

Covered:

- try, except, and finally.
- Context managers.
- Resource acquisition and cleanup.
- Why resource management matters in backend applications.

### Lesson 2 — Database engines and connection pooling

Covered:

- SQLAlchemy versus Psycopg versus PostgreSQL.
- Async engines and connections.
- Connection pooling and overflow.
- Pool timeouts and connection health checks.
- Connection reuse and cleanup.
- ORM versus Core versus raw SQL.
- Safe SQL parameter binding.

Expected implementation:

- Async engine configured through environment settings.
- Psycopg 3 PostgreSQL connection URL.
- Working database connectivity check.

### Lesson 3 — AsyncSession and dependency injection

Covered:

- Session factories.
- Request-scoped sessions.
- AsyncSession concurrency restrictions.
- expire_on_commit=False.
- Session identity map.
- Yield-based database dependencies.
- add, flush, commit, refresh, and rollback.
- Application lifespan.
- Explicit transaction ownership.

Expected implementation:

- db.py containing engine, session factory, and get_db.
- Reusable DBSession dependency alias.
- GET /health/db endpoint.
- Engine disposal during shutdown.

### Lesson 4 — ORM models and database constraints

Covered:

- DeclarativeBase.
- Mapped and mapped_column.
- SQLAlchemy metadata.
- Primary keys and foreign keys.
- Unique, CHECK, and NOT NULL constraints.
- Database defaults versus Python defaults.
- Decimal and Numeric for money.
- Timezone-aware creation timestamps.
- ForeignKey versus relationship.
- Defensive async relationship loading.
- Temporary local create_all workflow.

Expected User model:

- id: Integer primary key.
- email: Required, unique, max 255.
- password_hash: Required.
- full_name: Required, max 100.
- is_active: Database default true.
- created_at: Database-generated timestamp.

Expected Product model:

- id: Integer primary key.
- name: Required, max 200.
- sku: Required, unique, max 50.
- description: Optional text.
- price: Numeric(12, 2), positive.
- is_active: Database default true.
- created_at: Database-generated timestamp.

Expected implementation:

- Shared Declarative Base in db.py.
- User model in users/models.py.
- Product model in products/models.py.
- Named positive-price CHECK constraint.
- Tables created in a disposable local PostgreSQL database.

### Lesson 5 — CRUD, Pydantic and FastAPI integration

Covered:

- FastAPI application setup.
- Application lifespan.
- APIRouter and modular routing.
- Pydantic request and response schemas.
- from_attributes and model_validate.
- model_dump and exclude_unset.
- ORM inserts and change tracking.
- select, get, scalars, and result methods.
- Set-based UPDATE statements.
- Partial updates.
- Soft deletion.
- Business-specific exceptions.
- IntegrityError handling and rollback.
- HTTP status codes.
- Bounded query results.

Expected Product schemas:

- ProductCreate.
- ProductUpdate.
- ProductResponse.

Expected endpoints:

- POST /products — 201.
- GET /products — 200.
- GET /products/{id} — 200 or 404.
- PATCH /products/{id} — 200 or 404.
- DELETE /products/{id} — 204 or 404.

Expected behavior:

- Duplicate SKU returns 409.
- Invalid product price returns 422.
- Explicit null for non-nullable update fields returns 422.
- Omitted PATCH fields remain unchanged.
- Nullable descriptions can be cleared.
- Public catalog excludes inactive products.
- Product deletion is soft deletion.
- List operations have a bounded result size and deterministic ordering.
- Sensitive and internal attributes are not accidentally exposed.
- Expected database errors are translated safely.
- Unexpected failures are not disguised as client errors.

These endpoints are currently for local development. Authentication and authorization have not been implemented.

## Lessons 6–12 roadmap

### Lesson 6 — Transactions, isolation, and concurrency

Goal: Prevent inconsistent data and overselling.

Implementation:

- Introduce Inventory, Order, and OrderItem models.
- Build atomic order creation.
- Deduct inventory safely.
- Preserve purchase-time product prices.
- Roll back complete orders when an operation fails.
- Simulate concurrent customers purchasing limited inventory.

Engineering concepts:

- ACID.
- SQLAlchemy autobegin.
- Explicit transaction boundaries.
- PostgreSQL isolation levels.
- Race conditions.
- SELECT FOR UPDATE.
- Atomic conditional updates.
- Deadlocks and retry considerations.
- Transaction duration.

### Lesson 7 — Joins, relationships, and eager loading

Goal: Efficiently retrieve related business data.

Implementation:

- User-to-orders relationship.
- Order-to-order-items relationship.
- Product-to-order-items relationship.
- Order details endpoint.
- Nested Pydantic response schemas.

Engineering concepts:

- One-to-many and many-to-one relationships.
- SQL joins.
- Explicit ORM relationship loading.
- selectinload and joinedload.
- Result.unique where required.
- N+1 query detection.
- MissingGreenlet.
- ORM relationship cascades versus database cascades.

### Lesson 8 — Alembic migrations

Goal: Introduce reliable schema evolution.

Implementation:

- Initialize Alembic using an appropriate asynchronous setup.
- Configure migrations to discover shared Base.metadata and all feature models.
- Create and verify initial migration.
- Review autogenerated migrations.
- Handle existing local development schema safely.
- Introduce a subsequent schema change.

Engineering concepts:

- Upgrade and downgrade.
- Migration revision history.
- Autogeneration limitations.
- Naming conventions.
- Data migrations.
- Safe schema changes.
- Replacing create_all with migration-based workflows.

### Lesson 9 — Indexes and query optimization

Goal: Understand database performance using evidence.

Implementation and verification are complete. The index audit, million-row experiment, captured plans, migration round trip, `pg_stat_statements` evidence, and regression results are recorded in the [Lesson 9 performance report](docs/performance/lesson-09.md).

Implementation:

- Seed representative test data.
- Inspect PostgreSQL query plans.
- Evaluate product, order, and foreign key indexes.
- Compare queries before and after appropriate indexing.

Engineering concepts:

- B-tree indexes.
- Composite indexes.
- Partial indexes.
- Index selectivity.
- EXPLAIN and EXPLAIN ANALYZE.
- Sequential scans versus index scans.
- Index maintenance costs.

### Lesson 10 — Pagination, bulk operations, and upserts

Goal: Build APIs that remain efficient with larger datasets.

Implementation:

- Product filtering and sorting.
- Offset pagination.
- Cursor or keyset pagination.
- Bulk product import.
- PostgreSQL ON CONFLICT operations.
- Aggregate queries.

Engineering concepts:

- Deterministic ordering.
- Pagination consistency.
- Offset performance tradeoffs.
- Set-based operations.
- ORM versus Core versus raw SQL.

### Lesson 11 — Production architecture

Goal: Refine the project into a maintainable modular backend.

Planned scope:

- Feature boundaries.
- Reusable dependencies.
- Business-specific error handling.
- Authentication and authorization integration.
- Secure configuration.
- Structured logging.
- Request tracing.
- Connection pool configuration.
- Payment records and idempotency concepts.
- Redis only where justified.

Avoid unnecessary enterprise abstractions.

### Lesson 12 — Testing and production readiness

Goal: Establish a reliable, deployable backend foundation.

Planned scope:

- pytest and pytest-asyncio.
- Real PostgreSQL integration tests.
- Isolated test database configuration.
- FastAPI dependency overrides.
- HTTP endpoint tests.
- Transaction rollback tests.
- Concurrent inventory tests.
- Ruff linting and formatting.
- Docker and local development services.
- CI checks.
- Deployment configuration.
- Documentation and interview preparation.

Authentication, payments, Redis, deployment, and operational hardening may require additional lessons beyond the core SQLAlchemy roadmap.

## Definition of done for each lesson

- Developer understands why the selected approach is used.
- Developer independently implements the required functionality.
- Code review has been performed.
- Important findings have been addressed.
- Relevant checks have been executed where available.
- Remaining limitations are documented.
- Developer can explain engineering tradeoffs.
- Progress is updated explicitly.

## Immediate next action

Use the Lesson 9 report for the learner walkthrough and record the assessment. The catalog filtering and order cursor exercises are already implemented. Use the Lesson 10 scope to identify the remaining bulk operation and upsert exercises.
