# src/db/alembic/env.py
from __future__ import annotations

import asyncio
import os
import sys
from logging.config import fileConfig
from pathlib import Path
from typing import Any, Literal, cast

from alembic import context
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.schema import SchemaItem

# --- PYTHONPATH: repo + src (на случай запуска из корня) ---
THIS = Path(__file__).resolve()
REPO = THIS.parents[3]
SRC = REPO / "src"
for p in (str(REPO), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)

# --- Alembic config / logging ---
config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)

# --- Импорт Base и ВСЕХ модулей с моделями ---
from src.infrastructure.db.models.base import Base
import src.infrastructure.db.models.pipeline_run  # noqa: F401

target_metadata = Base.metadata

# --- URL: сначала из окружения, иначе из DATABASE_URL ---
_temp_url = os.getenv("ALEMBIC_DATABASE_URL") or os.getenv("DATABASE_URL")
if not _temp_url:
    raise ValueError("DATABASE_URL environment variable is required for migrations")

# Type annotation for mypy - after check, we know it's str
alembic_url: str = _temp_url


# (опционально) защита от нежелательных drop'ов при autogenerate
def include_object(
    obj: SchemaItem,
    name: str | None,
    type_: Literal['schema', 'table', 'column', 'index', 'unique_constraint', 'foreign_key_constraint'],
    reflected: bool,
    compare_to: SchemaItem | None
) -> bool:
    # если объект есть в БД (reflected True), но отсутствует в metadata (compare_to is None),
    # не генерим его удаление
    if reflected and compare_to is None:
        return False
    return True


def run_migrations_offline() -> None:
    """Генерация SQL без подключения (sync-URL)."""
    sync_url = alembic_url.replace("+asyncpg", "+psycopg")
    context.configure(
        url=sync_url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        compare_server_default=True,
        include_object=include_object,
        dialect_name="postgresql",
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Применение миграций через async engine."""
    connectable: AsyncEngine = create_async_engine(
        alembic_url,
        pool_pre_ping=True,
    )
    async with connectable.connect() as connection:

        def do_migrations(sync_connection: Any) -> None:
            context.configure(
                connection=sync_connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
                include_object=include_object,
                dialect_name="postgresql",
            )
            with context.begin_transaction():
                context.run_migrations()

        # Требуется greenlet для мостика sync Alembic внутри async соединения
        await connection.run_sync(do_migrations)


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
