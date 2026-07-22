# src/db/engine.py
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import (AsyncSession, async_sessionmaker,
                                    create_async_engine)

from src.shared.config import DATABASE_URL, LOG_LEVEL


def _json_default(obj: Any) -> Any:
    """JSON-сериализатор для типов, которые `json.dumps` не умеет.

    Нужен для JSONB-колонок (matcher_session, organization, revenue, …)
    — без него Pydantic-модели с date/Decimal/UUID валятся в 500 при PATCH.
    """
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, UUID):
        return str(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def _json_serializer(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=_json_default)


# 🔌 Создание движка
engine = create_async_engine(
    DATABASE_URL,
    echo=LOG_LEVEL == "DEBUG",
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800,
    json_serializer=_json_serializer,
)

# 🌀 Фабрика асинхронных сессий
SessionFactory = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)

# Alias for compatibility with web API
async_session_maker = SessionFactory


# Session generator for bot handlers (async generator)
async def get_async_session():
    """
    Async session generator for dependency injection in bot handlers.

    Usage:
        async for session in get_async_session():
            # use session
            break
    """
    async with SessionFactory() as session:
        yield session


# Опциональные утилиты для graceful startup/shutdown
async def init_engine() -> None:
    """
    Явная инициализация движка.
    Может пригодиться для warmup коннектов.
    """
    async with engine.begin() as conn:
        await conn.run_sync(lambda _: None)


async def close_engine() -> None:
    """
    Закрытие коннектов при остановке приложения.
    """
    await engine.dispose()
