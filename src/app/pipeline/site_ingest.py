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
        if s.section_pattern:
            continue  # двухуровневый хаб — паттерны идут в discover_hub напрямую, рецепт не нужен
        if not (s.article_pattern or s.body_from_pdf):
            continue
        domain = urlparse(s.listing_url).netloc.lower()
        desired = SiteRecipe(
            domain=domain, url_pattern=s.article_pattern or "", listing_url=s.listing_url,
            source="manual", verified=True, prefer_pdf=s.body_from_pdf,
            # источники с готовым паттерном обычно «злые» → сразу camoufox;
            # PDF-источники (Минэк) берутся статикой → тир 0.
            min_tier=2 if s.article_pattern else 0,
        )
        rec = ext.store.get(domain)
        # Конфиг — источник правды: обновляем рецепт, если его нет или он расходится
        # (старый LLM-выученный или другой listing/паттерн/флаг). Идемпотентно.
        if rec and rec.source == "manual" and rec.url_pattern == desired.url_pattern \
                and rec.listing_url == desired.listing_url and rec.prefer_pdf == desired.prefer_pdf:
            continue
        ext.store.put(desired)


async def _discover_urls(ext, source: Source, per_source: int, *, new_only: bool) -> list[str]:
    """Найти URL статей источника: двухуровневый хаб (section_pattern) или обычный listing."""
    if source.section_pattern:
        urls = await ext.discover_hub(
            source.listing_url, section_pattern=source.section_pattern,
            article_pattern=source.article_pattern or "", limit=per_source,
        )
        if new_only and ext.seen_store:
            urls = [u for u in urls if ext.seen_store.is_new(u)]
            ext.seen_store.add_many(urls)
        return urls
    if new_only:
        return await ext.discover_new(source.listing_url, limit=per_source)
    return await ext.discover(source.listing_url, limit=per_source)


# Счётчики отсева по дате для site-источников (source_id → (old, nodate)) — для отчёта.
_SITE_DATE_STATS: dict[str, tuple[int, int]] = {}


def site_date_stats() -> dict[str, tuple[int, int]]:
    """Копия счётчиков отсева по дате (old, nodate) по site-источникам."""
    return dict(_SITE_DATE_STATS)


async def _extract_filtered(ext, source: Source, urls: list[str]) -> list[SourceItem]:
    """Дочитать URL с фильтром по дате (только сегодня). Пред-фильтр по дате в URL — до дочитки."""
    from src.app.pipeline.date_filter import article_published, classify, date_from_url
    from src.shared.dates import source_timezone, today_in

    target = today_in(source_timezone(timezone=source.timezone, language=source.language))
    kept: list[SourceItem] = []
    old = nodate = 0
    for url in urls:
        du = date_from_url(url)
        if du is not None and du != target:  # дата в URL и не сегодня → не дочитываем
            old += 1
            continue
        try:
            art = await ext.extract_article(url)
        except Exception:  # noqa: BLE001
            continue
        if not art.ok or not art.text:
            continue
        item = SourceItem(
            id=_item_id(source.id, url), source_id=source.id, source_name=source.name,
            title=art.title or url, url=url, lang=source.language,
            published=article_published(url, art.date),
            content_type="event", source_type=source.source_type,
            primary_status=source.primary_status, text=art.text,
        )
        c = classify(item, source, on=target)
        if c == "keep":
            kept.append(item)
        elif c == "old":
            old += 1
        else:
            nodate += 1
    _SITE_DATE_STATS[source.id] = (old, nodate)
    if nodate:
        logger.warning(f"{source.id}: {nodate} site-материалов без даты — источник дорабатывать")
    return kept


async def _collect_one(source: Source, per_source: int) -> tuple[list[SourceItem], str]:
    ext = get_extractor()
    try:
        urls = await _discover_urls(ext, source, per_source, new_only=True)
    except Exception as exc:  # noqa: BLE001
        return [], f"⚠ {source.name}: discover {exc}"
    items = await _extract_filtered(ext, source, urls)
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
        urls = await _discover_urls(ext, source, per_source, new_only=False)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"site discover {source.name}: {exc}")
        return []
    return await _extract_filtered(ext, source, urls)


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
