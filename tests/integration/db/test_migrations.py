from contextlib import closing

import psycopg
from sqlalchemy.engine import URL, make_url


def _connect(url: URL) -> psycopg.Connection:
    return psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        autocommit=True,
        connect_timeout=5,
    )


def _apply(run_alembic, url: URL, *args: str) -> None:
    result = run_alembic(url, *args)
    assert result.returncode == 0, result.stderr


def test_alembic_accepts_percent_encoded_database_url(run_alembic) -> None:
    url = make_url("postgresql+psycopg://app:synthetic%40password@127.0.0.1/shop")
    result = run_alembic(url, "upgrade", "head", "--sql")
    assert result.returncode == 0, result.stderr
    assert "CREATE TABLE auth_sessions" in result.stdout


def test_fresh_migration_matches_models_and_creates_pg_trgm_indexes(
    empty_postgres_database: URL, run_alembic
) -> None:
    url = empty_postgres_database
    _apply(run_alembic, url, "upgrade", "head")
    _apply(run_alembic, url, "upgrade", "head")
    _apply(run_alembic, url, "check")

    with closing(_connect(url)) as connection:
        assert connection.execute(
            "SELECT extname FROM pg_extension WHERE extname = 'pg_trgm'"
        ).fetchone() == ("pg_trgm",)
        indexes = connection.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"
        ).fetchall()
        assert {
            "ix_products_active_name_trgm",
            "ix_products_active_price_id",
            "ix_orders_user_created_at_id",
            "ix_orders_created_at",
            "ix_auth_sessions_expires_at",
        }.issubset({name for (name,) in indexes})


def test_legacy_rows_survive_auth_round_trip_and_inventory_is_backfilled(
    empty_postgres_database: URL, run_alembic
) -> None:
    url = empty_postgres_database
    _apply(run_alembic, url, "upgrade", "2e2edda050f8")

    with closing(_connect(url)) as connection:
        connection.execute(
            "INSERT INTO users (email) VALUES (%s)", ("legacy@example.com",)
        )
        connection.execute(
            "INSERT INTO products (name, sku, price) VALUES (%s, %s, %s)",
            ("Legacy Lamp", "LEGACY", 10),
        )

        _apply(run_alembic, url, "upgrade", "head")
        assert connection.execute(
            "SELECT sku, available_quantity FROM products JOIN inventory ON products.id = inventory.product_id"
        ).fetchone() == ("LEGACY", 0)
        assert connection.execute("SELECT email, is_admin FROM users").fetchone() == (
            "legacy@example.com",
            False,
        )
        assert connection.execute(
            "SELECT count(*) FROM user_credentials"
        ).fetchone() == (0,)

        _apply(run_alembic, url, "downgrade", "37d8ef30b5a7")
        assert connection.execute("SELECT to_regclass('auth_sessions')").fetchone() == (
            None,
        )
        assert connection.execute("SELECT email FROM users").fetchone() == (
            "legacy@example.com",
        )

        _apply(run_alembic, url, "upgrade", "head")
        _apply(run_alembic, url, "check")
        assert connection.execute("SELECT email, is_admin FROM users").fetchone() == (
            "legacy@example.com",
            False,
        )
