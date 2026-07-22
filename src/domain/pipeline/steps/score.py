"""Шаг Score — оценка значимости материала по настраиваемым критериям.

Чистая функция над Candidate: копит score и подробную трассу (какое правило
сколько добавило), сортирует по убыванию балла.
"""
from __future__ import annotations

from src.domain.pipeline.config import ScoringConfig
from src.domain.pipeline.models import Candidate, StepResult, StepTrace, TraceEntry

STEP_NAME = "score"


def _score_one(cand: Candidate, config: ScoringConfig) -> Candidate:
    # Судим ПО ТЕЛУ вместе с заголовком — материал без тела сюда не попадает.
    title = (cand.clean_title or cand.item.title).lower()
    haystack = f"{title} {cand.item.text or ''}".lower()
    source = cand.item.source_name.lower()
    entries: list[TraceEntry] = []
    score = 0

    # 1. Тип материала.
    type_score = config.content_type_scores.get(cand.item.content_type, 0)
    if type_score:
        score += type_score
        entries.append(
            TraceEntry(rule="content_type", detail=cand.item.content_type, contribution=type_score)
        )

    # 2. Группы маркеров — по заголовку + телу статьи (каждый маркер разово, полный вес).
    for group in config.marker_groups:
        for marker in group.markers:
            if marker and marker.lower() in haystack:
                score += group.weight
                entries.append(
                    TraceEntry(rule=f"marker:{group.name}", detail=marker, contribution=group.weight)
                )

    # 3. Бонус за приоритетный источник.
    if any(name.lower() in source for name in config.tier1_sources):
        score += config.tier1_bonus
        entries.append(
            TraceEntry(rule="tier1_source", detail=cand.item.source_name, contribution=config.tier1_bonus)
        )
    elif any(name.lower() in source for name in config.tier2_sources):
        score += config.tier2_bonus
        entries.append(
            TraceEntry(rule="tier2_source", detail=cand.item.source_name, contribution=config.tier2_bonus)
        )

    # 4. Issuer watchlist (голубые фишки) — по заголовку + телу, бонус РАЗОВО, tier1 > tier2.
    t1_hits = [n for n in config.issuer_tier1 if n.lower() in haystack]
    t2_hits = [n for n in config.issuer_tier2 if n.lower() in haystack]
    if t1_hits:
        score += config.issuer_tier1_bonus
        entries.append(
            TraceEntry(rule="issuer_tier1", detail=", ".join(t1_hits[:5]), contribution=config.issuer_tier1_bonus)
        )
    elif t2_hits:
        score += config.issuer_tier2_bonus
        entries.append(
            TraceEntry(rule="issuer_tier2", detail=", ".join(t2_hits[:5]), contribution=config.issuer_tier2_bonus)
        )

    passed = score >= config.threshold
    trace = StepTrace(
        step=STEP_NAME,
        entries=entries,
        summary=f"score={score} (порог {config.threshold}) → {'passed' if passed else 'below'}",
    )
    return cand.with_trace(trace, score=score, passed=passed)


def score_step(
    candidates: list[Candidate], config: ScoringConfig
) -> StepResult[list[Candidate]]:
    scored = [_score_one(c, config) for c in candidates]
    scored.sort(key=lambda c: c.score or 0, reverse=True)
    passed = sum(1 for c in scored if c.passed)
    notes = [f"{len(scored)} материалов, прошли порог: {passed}"]
    return StepResult(output=scored, notes=notes)
