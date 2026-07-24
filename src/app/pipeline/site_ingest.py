"""Ингест не-RSS site-источников через content_extractor.

Для каждого включённого site-источника: discover_new(listing_url) находит НОВЫЕ
ссылки на статьи (с self-heal рецепта + seen-store), extract_article дочитывает
текст. На выходе — SourceItem с заполненным text (как у RSS, только с телом).

Тяжёлое (браузер/LLM) → по требованию, с лимитом на источник.
"""
from __future__ import annotations

import hashlib

from urllib.parse import urlparse

from src.app.pipeline.article_text import get_extractor
from src.domain.pipeline.models import SourceItem
from src.infrastructure.fetch.sources import Source, site_sources
from src.shared.content_extractor import SiteRecipe
from src.shared.log_config import get_logger

logger = get_logger(__name__)


def _item_id(source_id: str, url: str) -> str:
    return f"{source_id}:{hashlib.sha1(url.encode()).hexdigest()[:10]}"


def _seed_recipes(sources: list[Source]) -> None:
    """Посев рецептов из конфига (готовый article_pattern и/или флаг body_from_pdf)."""
    ext = get_extractor()
    if not ext.store:
        return
    for s in sources:
        if not (s.article_pattern or s.body_from_pdf):
            continue
        domain = urlparse(s.listing_url).netloc.lower()
        rec = ext.store.get(domain)
        if rec and (rec.url_pattern or rec.prefer_pdf):
            continue  # уже есть — не перетираем
        ext.store.put(SiteRecipe(
            domain=domain, url_pattern=s.article_pattern or "", listing_url=s.listing_url,
            source="manual", verified=True, prefer_pdf=s.body_from_pdf,
            # источники с готовым паттерном обычно «злые» → сразу camoufox;
            # PDF-источники (Минэк) берутся статикой → тир 0.
            min_tier=2 if s.article_pattern else 0,
        ))


async def _collect_one(source: Source, per_source: int) -> tuple[list[SourceItem], str]:
    ext = get_extractor()
    try:
        urls = await ext.discover_new(source.listing_url, limit=per_source)
    except Exception as exc:  # noqa: BLE001
        return [], f"⚠ {source.name}: discover {exc}"
    items: list[SourceItem] = []
    for url in urls:
        try:
            art = await ext.extract_article(url)
        except Exception:  # noqa: BLE001
            continue
        if not art.ok:
            continue
        items.append(SourceItem(
            id=_item_id(source.id, url),
            source_id=source.id,
            source_name=source.name,
            title=art.title or url,
            url=url,
            lang=source.language,
            content_type="event",
            source_type=source.source_type,
            primary_status=source.primary_status,
            text=art.text,
        ))
    return items, f"{source.name}: {len(items)} новых"


def seed_recipes(sources: list[Source]) -> None:
    """Публично: посеять рецепты из article_pattern конфига (для фонового сбора)."""
    _seed_recipes(sources)


async def collect_one_source(source: Source, per_source: int) -> list[SourceItem]:
    """Публично: собрать материалы одного site-источника (для фонового сбора).

    Использует discover (ВСЕ текущие статьи листинга), а не discover_new — конструктору
    нужно показывать что на сайте сейчас, а не «только новое с прошлого раза».
    """
    ext = get_extractor()
    try:
        urls = await ext.discover(source.listing_url, limit=per_source)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"site discover {source.name}: {exc}")
        return []
    items: list[SourceItem] = []
    for url in urls:
        try:
            art = await ext.extract_article(url)
        except Exception:  # noqa: BLE001
            continue
        if not art.ok or not art.text:
            continue
        items.append(SourceItem(
            id=_item_id(source.id, url), source_id=source.id, source_name=source.name,
            title=art.title or url, url=url, lang=source.language, content_type="event",
            source_type=source.source_type, primary_status=source.primary_status,
            text=art.text,
        ))
    return items


async def collect_site_items(*, per_source: int = 3) -> tuple[list[SourceItem], list[str]]:
    """Собрать материалы со всех включённых site-источников. (items, notes)."""
    sources = site_sources()
    if not sources:
        return [], []
    _seed_recipes(sources)  # готовые паттерны из конфига → discovery без LLM
    all_items: list[SourceItem] = []
    notes: list[str] = []
    for source in sources:
        items, note = await _collect_one(source, per_source)
        all_items.extend(items)
        notes.append(note)
    notes.insert(0, f"site-источники: {len(all_items)} материалов из {len(sources)} сайтов")
    return all_items, notes
