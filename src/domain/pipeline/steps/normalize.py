"""Шаг Normalize — привести материал к единому виду и извлечь сигналы.

Чистит заголовок (схлопывает пробелы) и вытаскивает числовые сигналы
(проценты, числа) из заголовка И из лида тела статьи (если тело дочитано).
Иммутабельно обогащает Candidate.
"""
from __future__ import annotations

import re

from src.domain.pipeline.models import Candidate, StepResult, StepTrace, TraceEntry

STEP_NAME = "normalize"

# Числа и проценты: 18%, 5.3%, 50 млрд, 3
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?\s?%?")

_BODY_SIGNAL_CAP = 12  # не больше стольких числовых сигналов из тела (чтобы не флудить UI)


def _clean_title(title: str) -> str:
    return " ".join(title.split())


def normalize_step(candidates: list[Candidate]) -> StepResult[list[Candidate]]:
    out: list[Candidate] = []
    total_signals = 0
    for cand in candidates:
        clean = _clean_title(cand.item.title)
        title_sigs = _NUMBER_RE.findall(clean)

        # Числа из тела статьи (материал уже с телом) — уточняющие факты. Уникальные, с капом.
        body_sigs: list[str] = []
        for s in _NUMBER_RE.findall(cand.item.text or ""):
            if s not in title_sigs and s not in body_sigs:
                body_sigs.append(s)
        body_sigs = body_sigs[:_BODY_SIGNAL_CAP]

        signals = title_sigs + body_sigs
        total_signals += len(signals)
        entries = [TraceEntry(rule="numeric_signal", detail=sig) for sig in title_sigs]
        entries += [TraceEntry(rule="numeric_signal:body", detail=sig) for sig in body_sigs]
        parts = []
        if title_sigs:
            parts.append(f"{len(title_sigs)} из заголовка")
        if body_sigs:
            parts.append(f"{len(body_sigs)} из тела")
        summary = ", ".join(parts) if parts else "без числовых сигналов"
        trace = StepTrace(step=STEP_NAME, entries=entries, summary=summary)
        out.append(cand.with_trace(trace, clean_title=clean, numeric_signals=signals))

    notes = [f"{len(out)} материалов, извлечено сигналов: {total_signals}"]
    return StepResult(output=out, notes=notes)
