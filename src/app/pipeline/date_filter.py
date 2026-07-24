"""Фильтр материалов по дате публикации (по умолчанию — только сегодня).

Дата берётся послойно: из URL (для ресурсов, где она в адресе — дёшево, ДО дочитки),
затем из метаданных статьи (trafilatura) для site и из <pubDate> для RSS.

Политика: дата обязательна. Материал без определённой даты в конвейер не идёт —
он попадает в отдельную корзину «дата не определена» (сигнал, что ресурс надо дорабатывать).
«Сегодня» считается в часовом поясе источника (см. shared/dates.py).
"""
from __future__ import annotations

import re
from datetime import date

from src.domain.pipeline.models import SourceItem
from src.infrastructure.fetch.sources import Source
from src.shared.dates import published_date, source_timezone, today_in

# Дата прямо в URL (по убыванию специфичности). Дёшево — до дочитки тела.
_URL_DATE_PATTERNS = (
    re.compile(r"/(\d{4})(\d{2})(\d{2})/"),          # Прайм: /20260724/
    re.compile(r"-(\d{4})-(\d{2})-(\d{2})(?:/|$)"),   # Reuters: ...-2026-07-24/
    re.compile(r"/(\d{4})/(\d{2})/(\d{2})/"),         # частый вид: /2026/07/24/
)


def date_from_url(url: str | None) -> date | None:
    """Извлечь дату публикации из URL, если она там закодирована. Иначе None."""
    if not url:
        return None
    for rx in _URL_DATE_PATTERNS:
        m = rx.search(url)
        if m:
            y, mo, d = (int(g) for g in m.groups())
            try:
                return date(y, mo, d)
            except ValueError:
                continue
    return None


def article_published(url: str | None, meta_date: str | None) -> date | None:
    """Дата site-статьи: сначала из URL (дёшево), затем из метаданных (trafilatura)."""
    return date_from_url(url) or published_date(meta_date or "")


def classify(item: SourceItem, source: Source, *, on: date | None = None) -> str:
    """'keep' | 'old' | 'nodate' — попадает ли материал в целевое окно (по умолчанию сегодня)."""
    if item.published is None:
        return "nodate"
    target = on or today_in(source_timezone(timezone=source.timezone, language=source.language))
    return "keep" if item.published == target else "old"
