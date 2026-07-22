# src/infrastructure/db/wait_for_postgres.py

import asyncio
import os

import asyncpg
from src.shared.log_config import get_logger

logger = get_logger(__name__)


async def wait_for_postgres():
    host = os.getenv("POSTGRES_HOST", "postgres")
    port = int(os.getenv("POSTGRES_PORT", 5432))
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "")
    database = os.getenv("POSTGRES_DB", "postgres")

    logger.info(f"⏳ Подключение к PostgreSQL: {host}:{port} ({database})...")
    while True:
        try:
            conn = await asyncpg.connect(
                host=host, port=port, user=user, password=password, database=database
            )
            await conn.close()
            logger.success("PostgreSQL готов к работе!")
            break
        except Exception as e:
            logger.warning(f"🔄 Ожидание PostgreSQL: {e}")
            await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(wait_for_postgres())
