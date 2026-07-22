"""Контракт шага пайплайна.

Любой шаг реализует Protocol `Step`: имя + чистая функция
`run(items, config) -> StepResult`. Реализации живут в `steps/`.
"""
from __future__ import annotations

from typing import Protocol, TypeVar

from src.domain.pipeline.models import StepResult

Input = TypeVar("Input", contravariant=True)
Config = TypeVar("Config", contravariant=True)
Output = TypeVar("Output", covariant=True)


class Step(Protocol[Input, Config, Output]):
    """Единый интерфейс шага. Реализация ДОЛЖНА быть чистой (без I/O)."""

    name: str

    def run(self, items: Input, config: Config) -> StepResult[Output]:
        ...
