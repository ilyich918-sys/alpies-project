# src/db/repositories/base.py
from __future__ import annotations

from typing import Any, Generic, List, Optional, TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar("T")


class AsyncRepository(Generic[T]):
    """
    Базовый async-репозиторий: get / add / list / delete.
    Коммит — по умолчанию снаружи (в вызывающем use-case).
    """

    model_cls: type[T]

    def __init__(self, session: AsyncSession, model_cls: type[T]):
        self.session = session
        self.model_cls = model_cls

    async def get(self, pk: Any) -> Optional[T]:
        return await self.session.get(self.model_cls, pk)

    async def add(
        self,
        obj: T,
        *,
        flush: bool = True,
        refresh: bool = False,
        commit: bool = False,
    ) -> T:
        self.session.add(obj)  # sync метод
        if flush or refresh or commit:
            await self.session.flush()
        if refresh:
            await self.session.refresh(obj)
        if commit:
            await self.session.commit()
        return obj

    async def list(self, *, offset: int = 0, limit: int = 100) -> list[T]:
        stmt = select(self.model_cls).offset(offset).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def delete(self, obj: T, *, flush: bool = True, commit: bool = False) -> None:
        await self.session.delete(obj)  # <-- ВАЖНО: await
        if flush or commit:
            await self.session.flush()
        if commit:
            await self.session.commit()

    async def bulk_add(
        self,
        objects: List[T],
        *,
        flush: bool = True,
        commit: bool = False,
    ) -> List[T]:
        """
        Add multiple objects in bulk for better performance.

        Args:
            objects: List of objects to add
            flush: Whether to flush after adding
            commit: Whether to commit after adding

        Returns:
            List of added objects
        """
        self.session.add_all(objects)
        if flush or commit:
            await self.session.flush()
        if commit:
            await self.session.commit()
        return objects
