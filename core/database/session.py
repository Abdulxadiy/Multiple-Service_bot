import asyncio
import logging
from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy import event, inspect
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from config.settings import settings
from core.database.base import Base
from core.database import models  # noqa: F401  (modellar metadata ga ro'yxatdan o'tishi uchun)

logger = logging.getLogger("database")

BASE_DIR = Path(__file__).resolve().parent.parent.parent

engine_kwargs = {
    "echo": False,
}

# PostgreSQL uchun ulanish havzasi (connection pooling) va uzilishlardan himoya
if "postgresql" in settings.DATABASE_URL:
    engine_kwargs.update({
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": settings.DB_MAX_OVERFLOW,
        "pool_recycle": settings.DB_POOL_RECYCLE,
        "pool_pre_ping": True,  # Uzilgan yoki qotib qolgan sessiyalarni avtomatik qayta tiklaydi
    })

engine = create_async_engine(
    settings.DATABASE_URL,
    **engine_kwargs
)

if engine.dialect.name == "sqlite":
    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_pragmas(dbapi_connection, connection_record):
        # SQLite da FOREIGN KEY (ON DELETE CASCADE / SET NULL) standart holatda o'chiq bo'ladi
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


def _alembic_config():
    from alembic.config import Config
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    cfg.attributes["configure_logger"] = False
    return cfg


def _run_alembic_upgrade(has_version: bool, has_tables: bool) -> None:
    """Alembic migratsiyalarini ishga tushirish (alohida thread ichida, o'z event loop i bilan)."""
    from alembic import command
    cfg = _alembic_config()
    if has_tables and not has_version:
        # Eski o'rnatmalar: jadvallar create_all orqali yaratilgan, alembic_version yo'q.
        # Boshlang'ich sxemani "qo'llangan" deb belgilaymiz, keyingi migratsiyalarni qo'llaymiz.
        logger.info("Mavjud baza aniqlandi: Alembic boshlang'ich revisiyasi belgilanmoqda (stamp).")
        command.stamp(cfg, "407772fbad08")
    command.upgrade(cfg, "head")


async def init_db() -> None:
    """Ma'lumotlar bazasi sxemasini Alembic migratsiyalari orqali yangilash."""
    async with engine.connect() as conn:
        def _inspect(sync_conn):
            insp = inspect(sync_conn)
            tables = set(insp.get_table_names())
            has_version = False
            if "alembic_version" in tables:
                row = sync_conn.exec_driver_sql("SELECT version_num FROM alembic_version").first()
                has_version = row is not None
            return ("users" in tables), has_version
        has_tables, has_version = await conn.run_sync(_inspect)

    await asyncio.to_thread(_run_alembic_upgrade, has_version, has_tables)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Asinxron sessiyani olish uchun kontekst menejer"""
    async with async_session_maker() as session:
        yield session
