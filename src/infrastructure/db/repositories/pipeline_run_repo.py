"""Репозиторий сохранённых прогонов пайплайна."""
from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.db.models.pipeline_run import PipelineRun


class PipelineRunRepository:
    """Сохранение и чтение прогонов. Коммит — снаружи (в вызывающем коде)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def save(
        self,
        *,
        item_count: int,
        note: str,
        config: dict,
        input_items: list,
        summary: dict,
    ) -> PipelineRun:
        run = PipelineRun(
            item_count=item_count,
            note=note,
            config=config,
            input_items=input_items,
            summary=summary,
        )
        self.session.add(run)
        await self.session.flush()
        await self.session.refresh(run)
        return run

    async def get(self, run_id: int) -> PipelineRun | None:
        return await self.session.get(PipelineRun, run_id)

    async def list_recent(self, limit: int = 20) -> list[PipelineRun]:
        stmt = select(PipelineRun).order_by(desc(PipelineRun.created_at)).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
