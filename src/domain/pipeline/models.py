"""Доменные модели пайплайна и контракт результата шага.

Через весь пайплайн течёт единый `Candidate`: каждый шаг возвращает НОВЫЕ копии
(иммутабельно), добавляя свои поля и трассу под `traces[step_name]`. Иммутабельность
даёт корректные снимки на каждом шаге для UI.
"""
from __future__ import annotations

from datetime import date
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

# --- Вход пайплайна ---------------------------------------------------------


class SourceItem(BaseModel):
    """Сырой материал из источника."""

    id: str
    source_id: str
    source_name: str
    title: str
    url: str | None = None
    lang: str = "ru"
    # Дата публикации (локальная календарная дата источника). None — не определена:
    # такой материал в конвейер не идёт, показывается отдельно («дата не определена»).
    published: date | None = None
    # event | weak_event | non_event — грубый тип материала.
    content_type: str = "event"
    # Полный текст статьи (заполняется дочитыванием через content_extractor).
    text: str = ""
    # Метаданные источника (для сигнального движка), как в alpies.
    source_type: str = "other"       # official | media | rating_agency | ...
    primary_status: str = "unknown"  # official | media | newswire | aggregator | ...


# --- Трассировка (почему шаг решил так) -------------------------------------


class TraceEntry(BaseModel):
    """Один сработавший критерий: правило, деталь, вклад (для баллов)."""

    rule: str          # "marker:positive", "content_type", "decision:threshold", ...
    detail: str        # "ставк", "event", "score>=7", ...
    contribution: int = 0  # вклад в балл (0 для нескоринговых шагов)


class StepTrace(BaseModel):
    """Трасса по одному кандидату в рамках одного шага."""

    step: str
    entries: list[TraceEntry] = Field(default_factory=list)
    summary: str = ""


# --- Единый кандидат, текущий по пайплайну ----------------------------------


class Candidate(BaseModel):
    """Материал, обогащаемый шагами. Поля заполняются по мере прохождения."""

    item: SourceItem
    # Normalize:
    clean_title: str | None = None
    numeric_signals: list[str] = Field(default_factory=list)
    # Dedup:
    merged_ids: list[str] = Field(default_factory=list)  # id поглощённых дублей
    # Signal engine (типизация + новизна; диагностический слой, не влияет на балл):
    signal_type: str | None = None  # official | news | opinion | context | other
    novelty: str | None = None      # new_turn | continuation | repeated_signal | stale_repetition
    # Score:
    score: int | None = None
    passed: bool | None = None
    # Decide:
    decision: str | None = None  # publish | watchlist | digest | skip
    # Format:
    fmt: str | None = None       # редакционный блок
    # Трассы по шагам: step_name -> StepTrace
    traces: dict[str, StepTrace] = Field(default_factory=dict)

    def with_trace(self, trace: StepTrace, **updates) -> "Candidate":
        """Иммутабельно вернуть копию с обновлёнными полями и добавленной трассой."""
        new_traces = {**self.traces, trace.step: trace}
        return self.model_copy(update={**updates, "traces": new_traces})


# --- Единый контракт результата любого шага ---------------------------------

Output = TypeVar("Output")


class StepResult(BaseModel, Generic[Output]):
    """Результат шага: output (артефакт) + короткие заметки о прогоне шага."""

    output: Output
    notes: list[str] = Field(default_factory=list)
