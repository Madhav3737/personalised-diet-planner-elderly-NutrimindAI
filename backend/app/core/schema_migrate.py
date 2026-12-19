"""Best-effort schema upgrades for existing SQLite and Postgres databases."""
from __future__ import annotations

import logging
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

logger = logging.getLogger(__name__)


async def _sqlite_columns(conn: AsyncConnection, table: str) -> list[str]:
    result = await conn.execute(text(f"PRAGMA table_info({table})"))
    return [row[1] for row in result.fetchall()]


async def _postgres_columns(conn: AsyncConnection, table: str) -> list[str]:
    result = await conn.execute(
        text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = :table"
        ),
        {"table": table},
    )
    return [row[0] for row in result.fetchall()]


async def _add_sodium_column(conn: AsyncConnection, dialect: str) -> None:
    if dialect == "sqlite":
        columns = await _sqlite_columns(conn, "meals")
        if columns and "sodium_mg" not in columns:
            await conn.execute(text("ALTER TABLE meals ADD COLUMN sodium_mg FLOAT"))
            logger.info("Added meals.sodium_mg to existing SQLite database.")
        return

    columns = await _postgres_columns(conn, "meals")
    if columns and "sodium_mg" not in columns:
        await conn.execute(text("ALTER TABLE meals ADD COLUMN IF NOT EXISTS sodium_mg DOUBLE PRECISION"))
        logger.info("Added meals.sodium_mg to existing Postgres database.")


async def _create_unique_index(conn: AsyncConnection, sql: str, label: str) -> None:
    try:
        await conn.execute(text(sql))
        logger.info("Ensured unique index %s.", label)
    except Exception as exc:
        # Duplicate rows in an existing DB must not crash startup or delete user data.
        logger.warning("Could not create unique index %s: %s", label, exc)


async def migrate_existing_schema(conn: AsyncConnection, database_url: str) -> None:
    """Add missing columns/indexes on already-created databases. Never drops data."""
    dialect = "sqlite" if "sqlite" in (database_url or "") else "postgresql"
    try:
        await _add_sodium_column(conn, dialect)
    except Exception as exc:
        logger.warning("Could not add meals.sodium_mg: %s", exc)

    if dialect == "sqlite":
        plan_sql = (
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_meal_plans_user_date "
            "ON meal_plans(user_id, date)"
        )
        log_sql = (
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_meal_logs_user_date_category "
            "ON meal_logs(user_id, date, meal_category)"
        )
    else:
        plan_sql = (
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_meal_plans_user_date "
            "ON meal_plans(user_id, date)"
        )
        log_sql = (
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_meal_logs_user_date_category "
            "ON meal_logs(user_id, date, meal_category)"
        )

    await _create_unique_index(conn, plan_sql, "uq_meal_plans_user_date")
    await _create_unique_index(conn, log_sql, "uq_meal_logs_user_date_category")
