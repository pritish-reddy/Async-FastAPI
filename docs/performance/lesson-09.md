# Lesson 9 · PostgreSQL index audit and benchmarks

## Index audit and candidate rationale

The audit covers all five application tables and the migration chain through `ab12ef479d63`. The initial catalog revision creates the product constraints. `bea84da97ff0` adds the user, inventory, order, and order-item tables. `2e2edda050f8` adds no DDL, `d36f169d13c8` backfills inventory, and `ab12ef479d63` adds the order-history index.

| Table | Existing indexes and access paths | Assessment |
| --- | --- | --- |
| `products` | PK on `id` and unique index on `sku` | Keep both. They support identity, FK references, and SKU uniqueness. Neither supports literal substring searches or the catalog’s price ordering. |
| `users` | PK on `id` and unique index on `email` | Keep both. Checkout looks up and locks a buyer by primary key. |
| `inventory` | PK on `product_id`, which is also the FK to `products.id` | Keep the shared path. It enforces at most one inventory row per product and supports the join, upsert, and stock updates. A second index on `product_id` would duplicate it. |
| `orders` | PK on `id`, B-tree on `status`, B-tree on `user_id`, and B-tree on `(user_id, created_at DESC, id DESC)` | The composite covers the customer FK access path and the history ordering. `ix_orders_user_id` overlaps its leading key, although the narrower index can still be useful for buyer-only scans. The status index alone cannot narrow a date range. |
| `order_items` | PK on `id`, unique index on `(order_id, product_id)`, and B-tree on `product_id` | The unique index covers the order FK and the history filter. The product index supports lookups starting from a product and product FK checks. Neither FK needs a duplicate index. |

Candidates and their intended workloads:

- On `bench_products`, `(category, price, id)` should turn equality on category and a price range into an ordered index scan. The application has no category field or filter, so this candidate belongs only in the benchmark.
- On `products`, a partial B-tree on `(price, id)` should serve price ranges and price-sorted pages while excluding inactive rows. The first trigram candidate used `lower(name)` and had little effect. The generated Psycopg SQL confirmed `products.name ILIKE ... ESCAPE '/'`, so the matching GIN expression is `name gin_trgm_ops`. Both final candidates match the existing active-product predicate.
- For order history, compare the existing composite index with the older buyer-only index. Test including `status` and `total_amount` because the parent query projects those columns. Evaluate the gain on keyset pages and the cost in index size.
- For analytics, a B-tree on `orders.created_at` should help narrow reporting periods. Compare it with the broad report before deciding. The broad report may legitimately favor a sequential scan.

## Method

PostgreSQL **18.7** ran in a disposable local cluster with `shared_buffers=128MB`, `work_mem=16MB`, `track_io_timing=on`, up to two parallel workers per gather, and JIT disabled. The run seeded 1,000,000 skewed `bench_products`, 200,000 application products, 240,000 orders, and 480,000 order items. One customer owns 120,000 orders. The application fixtures have active and inactive products, some missing stock rows, a year of orders, and historical line prices distinct from catalog prices.

The runner vacuums and analyzes the seeded tables, captures the SQL and bound parameters from the real catalog, history, and analytics services, and runs `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` on read statements. In each phase it records the first run separately and takes the median of five subsequent runs. OS and PostgreSQL caches were not flushed. First runs reflect the cache state at that point, and repeated runs can still register PostgreSQL buffer reads. Times below are server execution times from `EXPLAIN`, excluding API, network, and JSON serialization latency. [Raw plans, SQL templates, buffer and row counts, and all timings](lesson-09-plans.json) · [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/18/using-explain.html)

Reproduce from the repository root against a disposable local database. The runner creates and removes its own benchmark schema. Its extension setup requires database `CREATE` privileges and leaves any enabled extensions installed in that database.

```bash
API_COURSE_BENCHMARK_DATABASE_URL='postgresql+psycopg://localhost/catalog_benchmark' \
  uv run python scripts/benchmark_queries.py --output /tmp/lesson-09-plans.json
```

Use `--bench-rows 100000 --products 20000 --orders 40000` for a smaller run. The results below use the default dataset. The seed and runner are in [`scripts/`](../../scripts/).

## Product catalog

| Workload | Baseline plan → indexed plan | First run, before → after (ms) | Warm median, before → after (ms) | Shared hits / reads, before → after |
| --- | --- | ---: | ---: | ---: |
| Category equality, price range, first 20 on 1M rows | Parallel scan and top-N sort → ordered index scan | 46.694 → 0.085 | 50.687 → 0.028 | 1,662 / 7,132 → 23 / 0 |
| `ILIKE '%keyboard%'` on 1M rows | Parallel scan → trigram bitmap heap scan | 53.310 → 22.037 | 51.830 → 8.830 | 2,648 / 6,056 → 8,751 / 0 |
| `ILIKE '%product%'` on 1M rows | Sequential scan in both phases | 159.886 → 154.381 | 149.885 → 164.274 | 3,306 / 5,398 → 8,704 / 0 |
| API count for `keyboard` | Sequential scan → trigram bitmap heap scan | 21.776 → 1.730 | 22.899 → 1.373 | 1,958 / 0 → 1,872 / 0 |
| API page for `keyboard`, including stock | Parallel scan and sort → bitmap scan and top-N sort | 16.048 → 11.352 | 14.942 → 4.657 | 2,083 / 0 → 9,484 / 0 |
| API count for `product` | Parallel sequential scan in both phases | 19.699 → 19.672 | 20.080 → 20.188 | 1,958 / 0 → 1,958 / 0 |
| API page for `product`, including stock | Parallel scans, hash join, and top-N sort in both phases | 72.265 → 83.683 | 69.413 → 73.642 | 3,029 / 0 → 3,029 / 0 |
| API count for prices 1,000–2,000 | Parallel scan → index-only scan | 14.784 → 0.249 | 13.947 → 0.210 | 1,958 / 0 → 11 / 0 |
| API ascending price page, including stock | Parallel scan and sort → ordered B-tree scan | 14.197 → 0.092 | 14.707 → 0.060 | 2,082 / 0 → 103 / 0 |

The category baseline scan estimated 420 matches per loop and emitted about 334 per loop across three loops, removing about 333,000 rows per loop. The candidate index estimated 1,009 matches and only had to emit 20 rows under the limit. The selective standalone trigram scan estimated 10,101 matches and found 10,000. The broad term matched 990,000 rows, and PostgreSQL continued to scan sequentially. The standalone category and trigram indexes measured 41.90 MiB and 23.05 MiB respectively.

The production-compatible trigram index matches `products.name ILIKE '%' || :term || '%' ESCAPE '/'`. The value is bound and SQLAlchemy escapes literal `%`, `_`, and the escape character. The partial predicate matches `products.is_active IS TRUE`. Before indexing, the selective catalog count scan estimated 1,932 matches, found 1,914, and filtered 198,086 rows. The indexed bitmap scan found the same 1,914 rows from an estimate of 19 in this run, so the estimate is worth watching as data changes. The broader term still matched most of the catalog. The indexed selective page hit more buffers because the plan joined inventory before sorting, even though elapsed time improved. [SQLAlchemy literal escaping](https://docs.sqlalchemy.org/en/21/orm/internals.html) · [PostgreSQL trigram index support](https://www.postgresql.org/docs/18/pgtrgm.html#PGTRGM-INDEX)

**Retained:** the active-product GIN index on `name` (4.91 MiB) and the active-only `(price, id)` B-tree (5.77 MiB). The category index stays in the benchmark schema. The migrations add no index combinations for the other optional filters.

## Customer order history

The baseline temporarily removes the existing history composite index from the benchmark schema and retains the older `user_id` index. The indexed phase restores `(user_id, created_at DESC, id DESC)`. Both the OFFSET reference and the captured keyset query use the same buyer, ordering, and 21-row fetch. The harness verifies the returned IDs agree at offset 50,000. HTTP regression tests separately verify customer scoping and timestamp ties. Timings below measure the parent SELECT. Nested items and product summaries still load in a second service SELECT for a nonempty page.

| Parent query | Baseline median (ms) | Composite median (ms) | Covering median (ms) | Shared hits with composite / covering | Rows visited by ordered scan |
| --- | ---: | ---: | ---: | ---: | ---: |
| Early page | 9.863 | 0.020 | 0.015 | 24 / 4 | 21 |
| Deep OFFSET | 33.281 | 10.710 | 4.853 | 50,270 / 349 | 50,021 |
| Equivalent deep keyset page | 8.900 | 0.019 | 0.018 | 24 / 4 | 21 |

The baseline used parallel sequential scans and top-N sorting for the early and keyset pages. For deep OFFSET, it used the buyer-only index through a bitmap scan, read 120,000 matching rows, and sorted. The composite supplied ordering directly for all three queries. First-run times for the composite were `0.039`, `15.416`, and `0.045` ms respectively.

The covering candidate included `status` and `total_amount`. It gave index-only scans with zero heap fetches after vacuum and helped the synthetic OFFSET workload. The shipped endpoint uses keyset pagination, where the measured benefit was about one microsecond at depth. The candidate was 13.05 MiB versus 9.30 MiB for the existing index and would duplicate status and amount updates in its leaf pages. **Retain the existing composite.** The overlapping buyer-only index remains in place. This experiment did not evaluate removal against the full workload or measure its write cost. [PostgreSQL indexes and ordering](https://www.postgresql.org/docs/18/indexes-ordering.html)

## Sales analytics

| Reporting period | Orders and lines processed | Warm median, before → after (ms) | Root shared hits / reads, before → after |
| --- | --- | ---: | ---: |
| One UTC day | 328 qualifying orders and 656 lines | 7.542 → 2.220 | 6,032 / 0 → 4,926 / 0 |
| Full seeded year | 168,000 qualifying orders and 336,000 lines | 404.777 → 422.010 | 6,781 / 0 → 6,781 / 0 |

For the narrow report, the date index produced a bitmap scan of 657 rows. The status filter removed 329, leaving 328 compared with 413 estimated. The planner kept a nested loop through the order-item unique index, finding two lines per qualifying order. The product ranking's main sort used 55 KiB and the hash aggregate used 89 KiB. First-run times were `7.842 → 6.686` ms.

For the broad report, both plans scanned orders and order items sequentially and used a hash join. After indexing, the planner estimated 168,504 orders and 332,281 joined lines, compared with 168,000 and 336,000 actual. Grouping produced 160,000 product groups. The ranking sort used about 12.7 MiB and the hash aggregate about 11.0 MiB with no disk spill. The unchanged scan shape and buffer counts give no evidence of a broad-report improvement. **Retain `orders(created_at)` (5.16 MiB)** for the measured narrow-report gain.

Revenue uses `order_items.unit_price × quantity` inside the `sales_lines` CTE. Qualifying orders are counted independently of line count. The PostgreSQL API test changed a catalog price and verified that historical revenue stayed fixed. Successful statuses and UTC reporting boundaries follow the existing sales contract. [Sales query](../../src/api_course/analytics/services.py#L23)

## Instrumentation and regression evidence

- `DB_SLOW_QUERY_MS` defaults to `100`. Set it to `0` in a local run to see every timed statement. The centralized engine listeners time cursor execution with a monotonic clock and emit the structured log fields `event`, `duration_ms`, and `outcome`. SQL text and bound parameters are excluded. Timing covers execution or failure rather than pool checkout or ORM serialization.
- The temporary benchmark cluster preloaded `pg_stat_statements`. Its normalized catalog count entry recorded **7 calls**, **7 aggregate rows**, **6.29 ms mean execution time**, **13,268 shared hits**, and **8 shared reads** across the captured calls and probes. It combines values for the same query shape and is an aggregate signal rather than a selective-search benchmark. Cluster configuration was isolated. [PostgreSQL pg_stat_statements](https://www.postgresql.org/docs/18/pgstatstatements.html)
- On a disposable database, both Lesson 9 revisions upgraded, downgraded to `ab12ef479d63`, and reapplied successfully. The three indexes were removed and restored in the expected steps, and a sentinel product kept its inventory quantity of seven. Downgrade leaves the shared `pg_trgm` extension installed. `alembic check` found no new upgrade operations. These are transactional index builds. On a populated deployment they can block writes during index creation, so schedule them accordingly.
- Five PostgreSQL tests passed for catalog, authorization, relationship loading, cursor pagination, analytics, and instrumentation. A separate run on the migrated schema verified product CRUD, multi-item stock rollback, and two concurrent checkouts for the last unit. It observed one `201`, one `409`, zero stock, one persisted order and line, and all connections returned. The correctness checks make no millisecond assertions.
