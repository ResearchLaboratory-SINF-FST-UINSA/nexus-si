"""
Nexus-SI — database.py
Session factory, dependency injection, dan lifecycle database.
"""

import logging
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from models import Base
# Mengimpor settings dari core config
from app.core.config import settings 

logger = logging.getLogger("nexus_si.database")

# ─────────────────────────────────────────────
# Konfigurasi Engine (Mengambil dari Settings)
# ─────────────────────────────────────────────

# URL sekarang bersifat reaktif terhadap .env melalui pydantic
# DATABASE_URL = settings.ASYNC_DATABASE_URL
DATABASE_URL: str = settings.ASYNC_DATABASE_URL

engine: AsyncEngine = create_async_engine(
    DATABASE_URL,
    echo=False,           # Set ke True untuk melihat raw SQL di console
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,   # Cek koneksi mati akibat restart DB otomatis
    pool_recycle=3600,    # Daur ulang koneksi setiap 1 jam
)

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)

async def get_db():
    async with async_session() as session:
        yield session

# ─────────────────────────────────────────────
# Lifecycle — init & teardown
# ─────────────────────────────────────────────

async def init_db() -> None:
    """Inisialisasi tabel saat startup (IF NOT EXISTS)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("✅ Database tables initialised via SQLAlchemy metadata.")


async def dispose_db() -> None:
    """Menutup koneksi pool saat aplikasi dimatikan."""
    await engine.dispose()
    logger.info("🔌 Database connection pool disposed.")


# ─────────────────────────────────────────────
# Dependency Injection — get_db
# ─────────────────────────────────────────────

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency: Menyediakan sesi database per-request.
    Rollback otomatis jika ada error, close otomatis setelah request selesai.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# Annotated type alias — memudahkan penulisan di router
DbSession = Annotated[AsyncSession, Depends(get_db)]


# ─────────────────────────────────────────────
# Utilitas Monitoring
# ─────────────────────────────────────────────

async def check_db_connection() -> bool:
    """Health check koneksi database (dipakai di /health endpoint)."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("❌ Database health check failed: %s", exc)
        return False


async def get_db_stats() -> dict:
    """Informasi status connection pool untuk admin dashboard."""
    pool = engine.pool
    return {
        "pool_size": pool.size(),
        "checked_in": pool.checkedin(),
        "checked_out": pool.checkedout(),
        "overflow": pool.overflow(),
    }