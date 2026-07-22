"""Шаг Signal — сигнальный движок: типизация + новизна (порт из alpies).

Диагностический слой: определяет ТИП сигнала (official/news/…) и НОВИЗНУ
(new_turn/continuation/…). Как в оригинале — НЕ влияет на балл, только размечает.
Чистые функции; типизация — из метаданных источника, новизна — из заголовка+дедупа.
"""
from __future__ import annotations

from src.domain.pipeline.models import Candidate, StepResult, StepTrace, TraceEntry

STEP_NAME = "signal"

# Маркеры новизны (из alpies signal_novelty).
_CONTINUATION = ["continues", "again", "still", "снова", "продолж", "очередн", "вновь"]
_STALE = ["без новых данных", "ничего нового", "same story", "no new", "old debate"]


def _infer_signal_type(cand: Candidate) -> str:
    """Тип сигнала по метаданным источника (порт infer_signal_type)."""
    st = cand.item.source_type.lower()
    ps = cand.item.primary_status.lower()
    if st in ("official", "market_infrastructure", "industry_body"):
        return "official"
    if ps in ("official", "filing", "press_release") and st != "media":
        return "official"
    if st in ("media", "company_release", "rating_agency"):
        return "news"
    if ps in ("media", "newswire", "aggregator"):
        return "news"
    return "other"


def _infer_novelty(cand: Candidate) -> str:
    """Новизна сигнала по заголовку + телу статьи и результату дедупа."""
    text = f"{cand.clean_title or cand.item.title} {cand.item.text or ''}".lower()
    if any(m in text for m in _STALE):
        return "stale_repetition"
    if any(m in text for m in _CONTINUATION):
        return "continuation"
    if cand.merged_ids:  # событие пришло из нескольких источников
        return "repeated_signal"
    return "new_turn"


def signal_step(candidates: list[Candidate]) -> StepResult[list[Candidate]]:
    out: list[Candidate] = []
    types: dict[str, int] = {}
    novelties: dict[str, int] = {}
    for cand in candidates:
        sig_type = _infer_signal_type(cand)
        novelty = _infer_novelty(cand)
        types[sig_type] = types.get(sig_type, 0) + 1
        novelties[novelty] = novelties.get(novelty, 0) + 1
        trace = StepTrace(
            step=STEP_NAME,
            entries=[
                TraceEntry(rule="signal_type", detail=sig_type),
                TraceEntry(rule="novelty", detail=novelty),
            ],
            summary=f"{sig_type} · {novelty}",
        )
        out.append(cand.with_trace(trace, signal_type=sig_type, novelty=novelty))

    types_str = ", ".join(f"{k}={v}" for k, v in sorted(types.items()))
    nov_str = ", ".join(f"{k}={v}" for k, v in sorted(novelties.items()))
    return StepResult(output=out, notes=[f"типы: {types_str}", f"новизна: {nov_str}"])
