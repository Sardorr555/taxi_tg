import logging
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text
from app.config import settings
from app.database.models.base import Base

logger = logging.getLogger(__name__)

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=10
)

async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for FastAPI routes to obtain an async database session."""
    async with async_session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """Initialize database extensions and tables (if running in bootstrap mode)."""
    # 1. Check and enable PostGIS if available
    try:
        async with engine.connect() as conn:
            res = await conn.execute(text("SELECT 1 FROM pg_available_extensions WHERE name = 'postgis'"))
            if res.scalar() == 1:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
                await conn.commit()
                logger.info("PostGIS extension ensured.")
            else:
                logger.info("PostGIS not installed on host, using PostgreSQL native geospatial engine.")
    except Exception as e:
        logger.info(f"PostGIS check notice: {e}")

    # 2. Create all application tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized successfully.")
