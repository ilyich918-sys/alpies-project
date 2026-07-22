"""Оркестратор: прогон всех шагов пайплайна с фиксацией снимка на каждом шаге.

Каждый шаг возвращает НОВЫЕ копии кандидатов, поэтому снимки в `RunResult.steps`
независимы — UI показывает состояние ровно после соответствующего шага.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from src.app.pipeline.ingest import SourceStat
from src.domain.pipeline.config import PipelineConfig
from src.domain.pipeline.models import Candidate, SourceItem
from src.domain.pipeline.steps.decide import decide_step
from src.domain.pipeline.steps.dedup import dedup_step
from src.domain.pipeline.steps.format import format_step
from src.domain.pipeline.steps.normalize import normalize_step
from src.domain.pipeline.steps.score import score_step
from src.domain.pipeline.steps.signal import signal_step


class StepView(BaseModel):
    """Снимок одного шага для отображения."""

    name: str
    title: str          # человекочитаемое имя шага
    description: str = ""  # что делает шаг (для подсказки в UI)
    count: int
    notes: list[str] = Field(default_factory=list)
    candidates: list[Candidate] = Field(default_factory=list)
    sources: list[SourceStat] = Field(default_factory=list)  # отчёт по источникам (только ingest)


class RunResult(BaseModel):
    """Результат прогона: снимки по всем шагам, по порядку."""

    steps: list[StepView] = Field(default_factory=list)
    # «Кастраты» — материалы без дочитанного тела: в конвейер НЕ идут, показываются
    # отдельным списком (видно, что упустили). Оценивать нечего — тела нет.
    dropped: list[SourceItem] = Field(default_factory=list)
    # Карта id → исходная статья (для показа оригиналов, в т.ч. поглощённых дедупом).
    items_by_id: dict[str, SourceItem] = Field(default_factory=dict)


_STEP_TITLES = {
    "ingest": "1 · Ingest",
    "normalize": "2 · Normalize",
    "dedup": "3 · Dedup",
    "signal": "4 · Signal",
    "score": "5 · Score",
    "decide": "6 · Decide",
    "format": "7 · Format",
}

_STEP_DESCRIPTIONS = {
    "ingest": "Сбор материалов из живых RSS-лент (config/sources.yaml). Ниже — таблица "
              "источников с числом материалов. Дальше по пайплайну идёт то, что попало сюда.",
    "normalize": "Приведение к единому виду: чистит заголовок и извлекает числовые "
                 "сигналы (проценты, суммы). На баллы не влияет — готовит данные для следующих шагов.",
    "dedup": "Склейка похожих заголовков в одно событие (порог схожести слева). "
             "Уменьшает поток: чем ниже порог, тем агрессивнее склейка.",
    "signal": "Сигнальный движок (как в alpies): тип сигнала (official/news) по метаданным "
              "источника и новизна (new/repeated/…) по заголовку и дедупу. Диагностика — "
              "на балл НЕ влияет, только размечает.",
    "score": "Оценка значимости по маркерам, весам и типу материала (критерии Score слева). "
             "Балл определяет всё дальнейшее решение. Порог отделяет «прошёл/не прошёл».",
    "decide": "Редакционное решение по баллу: publish / watchlist / digest / skip "
              "(пороги Decide слева). Это ключевой выбор «писать или нет».",
    "format": "Выбор редакционного блока по маркерам в заголовке; если ни одно правило "
              "не сработало — формат по умолчанию.",
}


def _view(
    name: str,
    candidates: list[Candidate],
    notes: list[str],
    sources: list[SourceStat] | None = None,
) -> StepView:
    return StepView(
        name=name,
        title=_STEP_TITLES.get(name, name),
        description=_STEP_DESCRIPTIONS.get(name, ""),
        count=len(candidates),
        notes=notes,
        candidates=candidates,
        sources=sources or [],
    )


def run_pipeline(
    items: list[SourceItem],
    config: PipelineConfig,
    ingest_notes: list[str] | None = None,
    sources: list[SourceStat] | None = None,
) -> RunResult:
    """Прогнать материалы через весь эвристический пайплайн.

    В конвейер идут ТОЛЬКО материалы с дочитанным телом — судим статью, а не заголовок.
    Материалы без тела откладываются в `dropped` (показываются отдельно, не оцениваются).
    """
    steps: list[StepView] = []

    usable = [it for it in items if (it.text or "").strip()]
    dropped = [it for it in items if not (it.text or "").strip()]

    ingested = [Candidate(item=item) for item in usable]
    base_notes = ingest_notes or [f"{len(items)} материалов из источников"]
    notes = base_notes + [
        f"в конвейер: {len(ingested)} с телом · отложено без тела: {len(dropped)}"
    ]
    steps.append(_view("ingest", ingested, notes, sources=sources))

    normalized = normalize_step(ingested)
    steps.append(_view("normalize", normalized.output, normalized.notes))

    deduped = dedup_step(normalized.output, config.dedup)
    steps.append(_view("dedup", deduped.output, deduped.notes))

    signaled = signal_step(deduped.output)
    steps.append(_view("signal", signaled.output, signaled.notes))

    scored = score_step(signaled.output, config.scoring)
    steps.append(_view("score", scored.output, scored.notes))

    decided = decide_step(scored.output, config.decide)
    steps.append(_view("decide", decided.output, decided.notes))

    formatted = format_step(decided.output, config.fmt)
    steps.append(_view("format", formatted.output, formatted.notes))

    items_by_id = {it.id: it for it in items}  # для показа оригиналов (в т.ч. поглощённых)
    return RunResult(steps=steps, dropped=dropped, items_by_id=items_by_id)
