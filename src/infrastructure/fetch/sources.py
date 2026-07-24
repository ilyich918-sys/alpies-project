"""Загрузка списка источников из config/sources.yaml."""
from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel

# src/infrastructure/fetch/sources.py → repo root
PROJECT_ROOT = Path(__file__).resolve().parents[3]
SOURCES_PATH = PROJECT_ROOT / "config" / "sources.yaml"


class Source(BaseModel):
    """Описание RSS-источника."""

    id: str
    name: str
    rss_url: str | None = None
    # Не-RSS сайты: метод сбора + URL listing-страницы (для content_extractor).
    method: str = "rss"               # rss | site
    listing_url: str | None = None
    # Опц. regex статейных ссылок (выводится из примера статьи) — если задан,
    # discovery берёт его напрямую, без LLM-угадывания.
    article_pattern: str | None = None
    # Двухуровневый обход (хаб-каталог): regex разделов. Если задан — listing_url это
    # хаб, discover идёт хаб → разделы (section_pattern) → статьи (article_pattern).
    section_pattern: str | None = None
    # Тело статьи лежит в PDF (HTML — пустой каркас): брать PDF-ссылку со страницы.
    body_from_pdf: bool = False
    reliability_tier: str = "medium"  # high | medium | low
    language: str = "ru"              # ru | en (проставляется в SourceItem.lang)
    # Часовой пояс источника для определения «сегодня» (IANA, напр. Europe/Moscow).
    # None → дефолт по языку (ru→Europe/Moscow, en→UTC). См. shared/dates.py.
    timezone: str | None = None
    # Метаданные для сигнального движка (типизация), как в alpies.
    source_type: str = "media"        # official | media | rating_agency | ...
    primary_status: str = "media"     # official | media | newswire | aggregator | ...
    enabled: bool = True


def load_sources(path: Path | str | None = None) -> list[Source]:
    """Прочитать все источники из YAML."""
    p = Path(path) if path else SOURCES_PATH
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return [Source(**entry) for entry in data.get("sources", [])]


def enabled_sources(path: Path | str | None = None) -> list[Source]:
    """Только включённые RSS-источники."""
    return [s for s in load_sources(path)
            if s.enabled and s.rss_url and s.method != "site"]


def site_sources(path: Path | str | None = None) -> list[Source]:
    """Включённые не-RSS site-источники (с listing_url) — для content_extractor."""
    return [s for s in load_sources(path)
            if s.enabled and s.method == "site" and s.listing_url]
