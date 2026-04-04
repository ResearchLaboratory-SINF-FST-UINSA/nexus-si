"""
Nexus-SI — reset_db.py
Drop semua tabel lalu recreate dari awal (development only).

⚠️  PERINGATAN: Script ini menghapus SEMUA DATA. Jangan dijalankan di production!

Jalankan:
    python reset_db.py              # Reset saja (tanpa seed)
    python reset_db.py --seed       # Reset + isi data demo
    python reset_db.py --seed --yes # Reset + seed tanpa konfirmasi interaktif
"""

import asyncio
import logging
import sys

from sqlalchemy import text

from database import AsyncSessionLocal, engine, init_db
from models import Base
from app.core.config import settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger("nexus_si.reset")


async def check_environment() -> bool:
    """
    Pastikan tidak dijalankan di production menggunakan sistem settings terpusat.
    """
    # 1. Cek berdasarkan APP_ENV dari .env
    app_env = settings.APP_ENV.lower()
    
    if app_env == "production":
        logger.error("❌  APP_ENV=production terdeteksi di .env!")
        logger.error("    reset_db.py SECARA OTOMATIS DIBLOKIR untuk keamanan data prodi.")
        return False

    # 2. Cek pola URL database (Safety Net tambahan)
    db_url = settings.ASYNC_DATABASE_URL.lower()
    production_hints = ["prod", "live", "railway", "render", "heroku", "supabase", "10.6.0."] # Tambahkan IP kampus jika perlu
    
    if any(hint in db_url for hint in production_hints):
        logger.warning("⚠️  DATABASE_URL (di .env) tampak mengarah ke server luar/production.")
        logger.warning(f"    Target: {db_url[:40]}...")
        
        # Jika di development tapi akses DB prod, minta konfirmasi ekstra
        confirm = input("\nAPAKAH ANDA YAKIN? Ini akan menghapus data di server tersebut (yes/no): ")
        if confirm.strip().lower() != "yes":
            logger.info("Reset dibatalkan oleh pengguna.")
            return False

    return True


async def drop_all_tables() -> None:
    """Drop semua tabel dengan urutan yang benar (CASCADE)."""
    logger.info("🗑️  Menghapus semua tabel...")

    async with engine.begin() as conn:
        # Drop dengan CASCADE untuk menghindari constraint error
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
        await conn.execute(text("GRANT ALL ON SCHEMA public TO PUBLIC"))

    logger.info("✅  Semua tabel berhasil dihapus.")


async def create_all_tables() -> None:
    """Buat ulang semua tabel dari model SQLAlchemy."""
    logger.info("🏗️  Membuat ulang tabel dari models.py...")
    await init_db()
    logger.info("✅  Semua tabel berhasil dibuat.")


async def verify_tables() -> None:
    """Verifikasi tabel yang telah dibuat."""
    async with engine.connect() as conn:
        result = await conn.execute(
            text("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name
            """)
        )
        tables = [row[0] for row in result.fetchall()]

    expected_tables = [
        "assets",
        "audit_logs",
        "cloudflare_tunnels",
        "credential_vaults",
        "network_interfaces",
        "subdomain_records",
        "system_configs",
        "tunnel_permissions",
        "users",
    ]

    logger.info("")
    logger.info("📋 Verifikasi Tabel:")
    all_ok = True
    for table in expected_tables:
        if table in tables:
            logger.info(f"  ✅  {table}")
        else:
            logger.error(f"  ❌  {table} — TIDAK DITEMUKAN!")
            all_ok = False

    extra_tables = [t for t in tables if t not in expected_tables]
    if extra_tables:
        for t in extra_tables:
            logger.info(f"  ℹ️   {t} (extra)")

    logger.info("")
    if all_ok:
        logger.info(f"✅  Semua {len(expected_tables)} tabel berhasil diverifikasi.")
    else:
        logger.error("❌  Beberapa tabel tidak ditemukan. Periksa models.py.")


async def run_seed() -> None:
    """Jalankan seeder setelah reset."""
    logger.info("")
    logger.info("🌱 Menjalankan seed_db.py...")
    logger.info("-" * 40)
    from seed_db import main as seed_main
    await seed_main()


async def main(with_seed: bool = False, auto_confirm: bool = False) -> None:
    logger.info("=" * 60)
    logger.info("  Nexus-SI Database Reset Tool")
    logger.info("  ⚠️  DEVELOPMENT ONLY — Semua data akan dihapus!")
    logger.info("=" * 60)
    logger.info("")

# 1. Cek environment (Lock 1 & 2)
    env_ok = await check_environment()
    if not env_ok:
        sys.exit(1)

    # 2. Logika Konfirmasi
    if auto_confirm:
        # Jika pakai --yes, beri jeda 3 detik untuk pencegahan terakhir
        logger.warning("🚀 Menjalankan reset otomatis dalam 3 detik... Tekan Ctrl+C untuk batal!")
        await asyncio.sleep(3)
    else:
        # Konfirmasi interaktif manual
        logger.warning("⚠️  PERINGATAN: Operasi ini akan MENGHAPUS SEMUA DATA di database!")
        if with_seed:
            logger.info("    Setelah reset, database akan diisi dengan data demo (seed).")
        
        confirm = input("\nKetik 'RESET' untuk melanjutkan: ")
        if confirm.strip() != "RESET":
            logger.info("Reset dibatalkan.")
            sys.exit(0)

    logger.info("")

    try:
        # 1. Drop semua tabel
        await drop_all_tables()

        # 2. Buat ulang tabel
        await create_all_tables()

        # 3. Verifikasi
        await verify_tables()

        # 4. Seed (opsional)
        if with_seed:
            await run_seed()

        logger.info("")
        logger.info("=" * 60)
        logger.info("  ✅ Reset selesai!")
        if with_seed:
            logger.info("  Database sudah terisi data demo.")
        else:
            logger.info("  Database kosong dan siap digunakan.")
            logger.info("  Jalankan `python seed_db.py` untuk mengisi data demo.")
        logger.info("")
        logger.info("  📖 Swagger UI: http://localhost:8000/docs")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"❌ Reset gagal: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    args = sys.argv[1:]
    with_seed = "--seed" in args
    auto_confirm = "--yes" in args

    asyncio.run(main(with_seed=with_seed, auto_confirm=auto_confirm))