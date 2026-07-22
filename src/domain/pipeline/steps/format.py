"""Шаг Format — выбор редакционного блока по правилам.

Первое сработавшее правило (маркер в заголовке) назначает формат; иначе —
default_format. Обычно применяется к тем, кого не отфильтровали (decision != skip),
но шаг чист и назначает формат всем, а UI/следующие шаги решают, кому он нужен.
"""
from __future__ import annotations

from src.domain.pipeline.config import FormatConfig
from src.domain.pipeline.models import Candidate, StepResult, StepTrace, TraceEntry

STEP_NAME = "format"


def _format_one(cand: Candidate, config: FormatConfig) -> Candidate:
    title = (cand.clean_title or cand.item.title).lower()

    for rule in config.rules:
        for marker in rule.markers:
            if marker and marker.lower() in title:
                trace = StepTrace(
                    step=STEP_NAME,
                    entries=[TraceEntry(rule=f"format:{rule.fmt}", detail=marker)],
                    summary=f"формат {rule.fmt} (по маркеру «{marker}»)",
                )
                return cand.with_trace(trace, fmt=rule.fmt)

    trace = StepTrace(
        step=STEP_NAME,
        entries=[TraceEntry(rule="format:default", detail=config.default_format)],
        summary=f"формат {config.default_format} (по умолчанию)",
    )
    return cand.with_trace(trace, fmt=config.default_format)


def format_step(
    candidates: list[Candidate], config: FormatConfig
) -> StepResult[list[Candidate]]:
    formatted = [_format_one(c, config) for c in candidates]
    counts: dict[str, int] = {}
    for c in formatted:
        counts[c.fmt or "?"] = counts.get(c.fmt or "?", 0) + 1
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    return StepResult(output=formatted, notes=[summary])
