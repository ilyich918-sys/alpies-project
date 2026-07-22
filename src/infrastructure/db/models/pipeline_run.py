"""ORM-модель сохранённого прогона пайплайна.

Прогон хранит СНИМОК входа (`input_items`) и критериев (`config`) — этого
достаточно, чтобы позже воспроизвести результат на тех же данных, даже если
критерии поменяли (rerun по снимку). `summary` — компактная сводка для истории.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.db.models.base import Base


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    item_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    # Снимок критериев (PipelineConfig.model_dump).
    config: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # Снимок входа (list[SourceItem.model_dump]).
    input_items: Mapped[list] = mapped_column(JSONB, nullable=False)
    # Компактная сводка результата (счётчики шагов/решений) для истории.
    summary: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
