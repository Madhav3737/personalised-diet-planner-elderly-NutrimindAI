import asyncio
import logging
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base
from app.core.config import settings

logger = logging.getLogger(__name__)


def _postgres_dsn(db_url: str) -> str:
    return (
        db_url.replace("postgresql+asyncpg://", "postgresql://")
        .replace("postgres+asyncpg://", "postgresql://")
    )


def postgres_connection_ok(db_url: str, timeout: float = 3.0) -> bool:
    """Return True only if a real Postgres connection succeeds."""
    if not db_url or "sqlite" in db_url:
        return False
    dsn = _postgres_dsn(db_url)

    async def _ping() -> bool:
        import asyncpg
        conn = await asyncio.wait_for(asyncpg.connect(dsn), timeout=timeout)
        await conn.close()
        return True

    try:
        try:
            asyncio.get_running_loop()
            running = True
        except RuntimeError:
            running = False

        if running:
            # Import-time checks normally have no running loop; keep a safe fallback.
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(lambda: asyncio.run(_ping())).result(timeout=timeout + 1)
        return asyncio.run(_ping())
    except Exception:
        logger.warning("PostgreSQL connection failed.")
        return False


def resolve_database_url() -> str:
    db_url = settings.DATABASE_URL
    if db_url and "sqlite" in db_url:
        logger.info("Using SQLite database from DATABASE_URL.")
        return db_url

    if postgres_connection_ok(db_url):
        logger.info("Using PostgreSQL database.")
        return db_url

    if settings.USE_SQLITE_FALLBACK:
        logger.warning("PostgreSQL is unavailable. Falling back to SQLite.")
        return settings.SQLITE_DATABASE_URL

    logger.error("PostgreSQL connection failed and SQLite fallback is disabled.")
    return db_url


# Configure DB URL: SQLite fallback only after a real Postgres connection failure.
db_url = resolve_database_url()

# Create engine
# SQLite needs different connect args
connect_args = {}
if "sqlite" in db_url:
    connect_args = {"check_same_thread": False}
    # For SQLite we need aiosqlite package, which we'll install/expect
    engine = create_async_engine(db_url, connect_args=connect_args)
else:
    engine = create_async_engine(db_url, pool_pre_ping=True)

async_session_maker = async_sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False
)

Base = declarative_base()

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
