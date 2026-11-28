"""
SQLite dan PostgreSQL ga BARCHA ma'lumotlarni ko'chirish skripti.

Modeldagi barcha jadvallar (foydalanuvchilar, seyf, moliya, eslatmalar, xavfsizlik jadvallari va h.k.)
bog'liqlik tartibida ko'chiriladi, so'ng PostgreSQL ID ketma-ketliklari (sequence) to'g'rilanadi va
Alembic versiyasi belgilanadi.

Foydalanish:
    python scripts/migrate_sqlite_to_pg.py --sqlite bot.db --pg-url postgresql://user:pass@host:5432/dbname
    yoki .env dagi DATABASE_URL (PostgreSQL) dan foydalanish:
    python scripts/migrate_sqlite_to_pg.py --sqlite bot.db

Eslatma: ENCRYPTION_KEY o'zgarmasligi shart — parollar shifrlangan holda ko'chiriladi.
"""

import argparse
import asyncio
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from sqlalchemy import func, select, text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from config.settings import settings  # noqa: E402
from core.database.base import Base  # noqa: E402
import core.database.models  # noqa: E402,F401  (barcha modellarni ro'yxatga olish)

CHUNK = 500


def normalize_pg_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


def alembic_head() -> str:
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    return ScriptDirectory.from_config(cfg).get_current_head()


async def migrate(sqlite_path: Path, pg_url: str, force: bool) -> None:
    if not sqlite_path.exists():
        raise SystemExit(f"❌ SQLite fayli topilmadi: {sqlite_path}")
    if not pg_url.startswith("postgresql+asyncpg://"):
        raise SystemExit("❌ Maqsad bazasi PostgreSQL bo'lishi kerak (postgresql://...)")

    src = create_async_engine(f"sqlite+aiosqlite:///{sqlite_path}")
    dst = create_async_engine(pg_url)

    async with src.connect() as s:
        existing = set(
            r[0] for r in (await s.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))).all()
        )

    async with dst.begin() as d:
        await d.run_sync(Base.metadata.create_all)
        users = Base.metadata.tables["users"]
        count = (await d.execute(select(func.count()).select_from(users))).scalar()
        if count and not force:
            raise SystemExit(
                f"❌ PostgreSQL bazasida allaqachon {count} ta foydalanuvchi bor. "
                "Ustiga yozish uchun --force bilan ishga tushiring (avval zaxira oling!)."
            )
        if count and force:
            for table in reversed(Base.metadata.sorted_tables):
                await d.execute(table.delete())

    total = 0
    for table in Base.metadata.sorted_tables:
        if table.name not in existing:
            print(f"  – {table.name}: SQLite da yo'q, o'tkazib yuborildi")
            continue
        async with src.connect() as s:
            src_cols = {
                r[1] for r in (await s.execute(text(f'PRAGMA table_info("{table.name}")'))).all()
            }
            cols = [c for c in table.columns if c.name in src_cols]
            rows = (await s.execute(select(*cols))).mappings().all()

        async with dst.begin() as d:
            for i in range(0, len(rows), CHUNK):
                batch = [dict(r) for r in rows[i:i + CHUNK]]
                if batch:
                    await d.execute(table.insert(), batch)
        total += len(rows)
        print(f"  ✓ {table.name}: {len(rows)} ta yozuv")

    # Integer ID ketma-ketliklarini to'g'rilash (aks holda yangi yozuvlar ID to'qnashuviga uchraydi)
    async with dst.begin() as d:
        for table in Base.metadata.sorted_tables:
            pk = list(table.primary_key.columns)
            if len(pk) != 1 or not pk[0].autoincrement or pk[0].type.python_type is not int:
                continue
            col = pk[0].name
            seq = (await d.execute(
                text("SELECT pg_get_serial_sequence(:t, :c)"), {"t": table.name, "c": col}
            )).scalar()
            if seq:
                await d.execute(text(
                    f'SELECT setval(:seq, COALESCE((SELECT MAX("{col}") FROM "{table.name}"), 0) + 1, false)'
                ), {"seq": seq})

        # Alembic versiyasini belgilash (bot ishga tushganda migratsiyani qayta urinmasligi uchun)
        await d.execute(text(
            "CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
        ))
        await d.execute(text("DELETE FROM alembic_version"))
        await d.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": alembic_head()})

    await src.dispose()
    await dst.dispose()
    print(f"\n🎉 Tayyor: jami {total} ta yozuv ko'chirildi.")


def main() -> None:
    parser = argparse.ArgumentParser(description="SQLite → PostgreSQL migratsiyasi")
    parser.add_argument("--sqlite", default=str(BASE_DIR / "bot.db"), help="SQLite fayl yo'li")
    parser.add_argument("--pg-url", default=None, help="PostgreSQL URL (standart: .env dagi DATABASE_URL)")
    parser.add_argument("--force", action="store_true", help="Maqsad bazadagi mavjud ma'lumotlarni o'chirib yozish")
    args = parser.parse_args()

    pg_url = normalize_pg_url(args.pg_url or settings.DATABASE_URL)
    asyncio.run(migrate(Path(args.sqlite).resolve(), pg_url, args.force))


if __name__ == "__main__":
    main()
