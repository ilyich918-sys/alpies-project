"""Сбор входных материалов для пайплайна (шаг Ingest).

Живой RSS (13 лент) + не-RSS site-источники (21 сайт: Reuters, АКРА, Минфин…).
RSS фетчится синхронно (быстро). Тела статей и сбор site-источников — тяжело
(браузер), поэтому идут в ФОНЕ под общий прогресс-бар: страница открывается сразу,
материалы «подъезжают» в конвейер по мере готовности.

Результат кэшируется (правки критериев пересчитываются на тех же данных). Сброс —
force_refresh=True (кнопка «Обновить из источников»).
"""
from __future__ import annotations

import asyncio

from pydantic import BaseModel

from src.domain.pipeline.models import SourceItem
from src.infrastructure.fetch.rss import fetch_source
from src.infrastructure.fetch.sources import Source, enabled_sources, site_sources
from src.shared.log_config import get_logger

logger = get_logger(__name__)

SITE_PER_SOURCE = 15   # сколько статей тянуть с каждого site-источника


class SourceStat(BaseModel):
    """Итог фетча одного источника — для отображения «что откуда пришло»."""

    id: str
    name: str
    rss_url: str | None = None
    count: int = 0          # прошло фильтр даты (сегодня)
    dropped_old: int = 0    # отсеяно как не сегодняшнее
    no_date: int = 0        # дата не определена (в конвейер не идёт — ресурс дорабатывать)
    error: str | None = None


class IngestReport(BaseModel):
    """Результат сбора: notes (сводка) + постатейный отчёт по источникам."""

    notes: list[str] = []
    sources: list[SourceStat] = []


# Кэш: (mutable список материалов, RSS-статистика). Фоновая задача ДОПОЛНЯЕТ список
# site-материалами и дочитывает тела — те же объекты видны при пересчёте.
_LIVE_CACHE: tuple[list[SourceItem], list[SourceStat]] | None = None
_BG_TASK: "asyncio.Task | None" = None


async def _fetch_live(limit_per_source: int) -> tuple[list[SourceItem], list[SourceStat]]:
    """RSS-фетч всех лент ПАРАЛЛЕЛЬНО (в потоках), чтобы ответ был быстрым."""
    sources = enabled_sources()
    results = await asyncio.gather(
        *(asyncio.to_thread(fetch_source, s, limit=limit_per_source) for s in sources)
    )
    all_items: list[SourceItem] = []
    stats: list[SourceStat] = []
    for source, (items, error) in zip(sources, results):
        kept, old, nodate = _split_by_date(items, source)
        stats.append(SourceStat(id=source.id, name=source.name, rss_url=source.rss_url,
                                count=len(kept), dropped_old=old, no_date=nodate, error=error))
        all_items.extend(kept)  # старьё/без-даты не дочитываем (в конвейер не идут)
    return all_items, stats


def _split_by_date(items: list[SourceItem], source: Source) -> tuple[list[SourceItem], int, int]:
    """Разложить материалы по дате: (сегодня, кол-во старых, кол-во без даты)."""
    from src.app.pipeline.date_filter import classify

    kept: list[SourceItem] = []
    old = nodate = 0
    for it in items:
        c = classify(it, source)
        if c == "keep":
            kept.append(it)
        elif c == "old":
            old += 1
        else:
            nodate += 1
    if nodate:
        logger.warning(f"{source.id}: {nodate} материалов без даты — источник нужно дорабатывать")
    return kept, old, nodate


def _build_report(items: list[SourceItem], rss_stats: list[SourceStat]) -> IngestReport:
    """Отчёт по ВСЕМ источникам: RSS (со своими счётчиками) + site (счёт из items)."""
    from src.app.pipeline.article_text import enrich_status
    from src.app.pipeline.site_ingest import site_date_stats

    site_dates = site_date_stats()
    sources = list(rss_stats)
    for s in site_sources():
        cnt = sum(1 for it in items if it.source_id == s.id)
        old, nodate = site_dates.get(s.id, (0, 0))
        sources.append(SourceStat(id=s.id, name=s.name, rss_url=s.listing_url,
                                  count=cnt, dropped_old=old, no_date=nodate))

    ok = sum(1 for s in rss_stats if not s.error)
    with_body = sum(1 for it in items if it.text)
    dropped_old = sum(s.dropped_old for s in sources)
    no_date = sum(s.no_date for s in sources)
    st = enrich_status()
    notes = [f"источников: {len(sources)} (RSS {ok}/{len(rss_stats)} + site {len(site_sources())}); "
             f"материалов сегодня: {len(items)}, с телом: {with_body}; "
             f"отсеяно не по дате: {dropped_old}, без даты: {no_date}"]
    if st["active"]:
        notes.append(f"⏳ фон: {st.get('phase', '')} — {st['done']}/{st['total']} (см. прогресс-бар)")
    return IngestReport(notes=notes, sources=sources)


async def _background_ingest(items: list[SourceItem], rss_targets: list[SourceItem]) -> None:
    """ФОН (не блокирует запрос): статика → браузер по RSS + сбор site-источников.

    Фаза 1 — статика (быстро заполняет часть тел). Фаза 2 — браузер по непрошедшим
    статикой + сбор сайтов. Прогресс тикает по мере готовности статей.
    """
    from src.app.pipeline.article_text import (
        enrich_static, progress_finish, progress_tick, render_body,
    )
    from src.app.pipeline.site_ingest import collect_one_source, seed_recipes

    sites = site_sources()
    seed_recipes(sites)

    # Фаза 1: статический тир — быстро, параллельно.
    await enrich_static(rss_targets)
    for it in rss_targets:
        if it.text:
            progress_tick()

    # Фаза 2: непрошедшие статикой → браузер; сайты → discovery + дочитка.
    rss_misses = [it for it in rss_targets if not it.text]
    rss_sem = asyncio.Semaphore(5)
    site_sem = asyncio.Semaphore(3)

    async def _rss(it: SourceItem) -> None:
        async with rss_sem:
            await render_body(it)
        progress_tick()

    async def _site(source) -> None:
        async with site_sem:
            try:
                got = await collect_one_source(source, SITE_PER_SOURCE)
            except Exception:  # noqa: BLE001
                got = []
        items.extend(got)
        progress_tick(SITE_PER_SOURCE)

    try:
        await asyncio.gather(
            *(_rss(it) for it in rss_misses),
            *(_site(s) for s in sites),
        )
    finally:
        progress_finish(failed=sum(1 for it in items if it.url and not it.text))


async def collect_items(
    *, limit_per_source: int = 15, force_refresh: bool = False
) -> tuple[list[SourceItem], IngestReport]:
    """Собрать материалы: RSS (sync) + site (в фоне). Тела дочитываются в фоне."""
    global _LIVE_CACHE, _BG_TASK

    if _LIVE_CACHE is not None and not force_refresh:
        items, rss_stats = _LIVE_CACHE
        return items, _build_report(items, rss_stats)

    from src.app.pipeline.article_text import progress_start

    # RSS-фетч (параллельно) — единственная тяжёлая часть в запросе, дальше всё в фоне.
    items, rss_stats = await _fetch_live(limit_per_source)

    # Вся дочитка тел (статика + браузер) и сбор сайтов — в ФОНЕ, запрос не блокируем.
    rss_targets = [it for it in items if it.url and not it.text]
    # total в СТАТЬЯХ: RSS-тела + сайты×15 — чтобы число совпадало с ожиданием.
    progress_start(total=len(rss_targets) + len(site_sources()) * SITE_PER_SOURCE,
                   phase="Собираю сайты и дочитываю тела статей")
    if _BG_TASK and not _BG_TASK.done():
        _BG_TASK.cancel()
    _BG_TASK = asyncio.create_task(_background_ingest(items, rss_targets))

    _LIVE_CACHE = (items, rss_stats)
    return items, _build_report(items, rss_stats)
