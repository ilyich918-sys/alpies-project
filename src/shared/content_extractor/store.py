"""Хранилище рецептов по доменам (JSON-файл; легко заменить своим бэкендом)."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from .models import SiteRecipe


class RecipeStore:
    """Простой файловый стор: {domain: SiteRecipe}. Для другого бэкенда — свой класс
    с методами get/put (напр. поверх PostgreSQL)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._data: dict[str, dict] = {}
        if self.path.exists():
            self._data = json.loads(self.path.read_text(encoding="utf-8"))

    def get(self, domain: str) -> SiteRecipe | None:
        raw = self._data.get(domain)
        return SiteRecipe(**raw) if raw else None

    def put(self, recipe: SiteRecipe) -> None:
        self._data[recipe.domain] = asdict(recipe)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def all_domains(self) -> list[str]:
        return list(self._data.keys())


class SeenStore:
    """Реестр уже виденных URL (дедуп между прогонами) — только НОВЫЕ статьи за день.

    Хранит упорядоченный список с потолком (старые вытесняются). Для другого
    бэкенда (Redis/Postgres) — свой класс с is_new/add_many.
    """

    def __init__(self, path: str | Path, cap: int = 5000):
        self.path = Path(path)
        self.cap = cap
        self._order: list[str] = []
        if self.path.exists():
            self._order = json.loads(self.path.read_text(encoding="utf-8"))
        self._seen = set(self._order)

    def is_new(self, url: str) -> bool:
        return url not in self._seen

    def add_many(self, urls: list[str]) -> None:
        changed = False
        for u in urls:
            if u not in self._seen:
                self._seen.add(u)
                self._order.append(u)
                changed = True
        while len(self._order) > self.cap:  # вытесняем самые старые
            old = self._order.pop(0)
            self._seen.discard(old)
            changed = True
        if changed:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._order, ensure_ascii=False), encoding="utf-8")
