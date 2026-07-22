"""Дочитывание полного текста статьи для кандидатов (обёртка content_extractor).

Строит singleton ContentExtractor, подключённый к нашему OpenAI (LLM-fallback +
выбор ссылок) и тирам браузера (Playwright, опц. camoufox через CE_CAMOUFOX=1).
Заполняет `SourceItem.text` — дальше он идёт в факт-брифы.

Тяжёлое — по требованию, для топ publish-кандидатов, с кэшем min_tier по домену.
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

from src.domain.pipeline.models import Candidate, SourceItem
from src.providers.llm import Message, OpenAIClient
from src.shared.content_extractor import (
    CamoufoxFetcher,
    ContentExtractor,
    PlaywrightFetcher,
    RecipeStore,
    SeenStore,
)
from src.shared.log_config import get_logger

logger = get_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
_CE_DIR = PROJECT_ROOT / "data" / "content_extractor"
_RECIPES_PATH = _CE_DIR / "recipes.json"
_SEEN_PATH = _CE_DIR / "seen.json"
_TEXT_LIMIT = 4000  # сколько символов текста тащить в бриф

_EXTRACTOR: ContentExtractor | None = None


def _insecure() -> bool:
    return os.getenv("RSS_INSECURE_SSL", "").lower() in ("1", "true", "yes")


async def _llm_article(url: str, html: str) -> dict:
    """LLM-fallback извлечения статьи (когда trafilatura вернула огрызок)."""
    from src.app.web.services.llm_usage_tracker import collect_usage
    client = OpenAIClient(model="gpt-5.4-mini")
    schema = {
        "type": "object",
        "properties": {"title": {"type": "string"}, "text": {"type": "string"},
                       "date": {"type": "string"}},
        "required": ["title", "text", "date"], "additionalProperties": False,
    }
    with collect_usage("Парсинг"):
        return await client.chat_json(
        [Message(role="user", content=f"URL {url}\n\n{html}")],
        schema=schema, temperature=0, max_tokens=1500,
        system="Извлеки из HTML заголовок, тело статьи и дату. Только контент, без меню/рекламы.",
    )


async def _llm_link_select(site_url: str, hrefs: list[str]) -> list:
    """LLM выбирает из списка ссылок только ссылки-статьи (для discovery site-источников)."""
    from src.app.web.services.llm_usage_tracker import collect_usage
    client = OpenAIClient(model="gpt-5.4-mini")
    schema = {
        "type": "object",
        "properties": {"urls": {"type": "array", "items": {"type": "string"}}},
        "required": ["urls"], "additionalProperties": False,
    }
    with collect_usage("Парсинг"):
        r = await client.chat_json(
            [Message(role="user", content=f"Сайт {site_url}. Ссылки:\n" + "\n".join(hrefs))],
            schema=schema, temperature=0, max_tokens=1500,
            system=("Верни в urls ТОЛЬКО ссылки на отдельные статьи/пресс-релизы/новости "
                    "(обычно с датой или id в пути). НЕ включай разделы, меню, теги, соцсети, "
                    "«о нас». Ссылки — дословно как в списке."),
        )
    return r["urls"]


def _get_extractor() -> ContentExtractor:
    global _EXTRACTOR
    if _EXTRACTOR is None:
        tiers = [PlaywrightFetcher(insecure_ssl=_insecure(), wait_until="domcontentloaded")]
        if os.getenv("CE_CAMOUFOX", "").lower() in ("1", "true", "yes") and CamoufoxFetcher:
            tiers.append(CamoufoxFetcher(wait_until="domcontentloaded", insecure_ssl=_insecure()))
        _EXTRACTOR = ContentExtractor(
            store=RecipeStore(_RECIPES_PATH),
            seen_store=SeenStore(_SEEN_PATH),
            render_tiers=tiers,
            llm_article=_llm_article,
            llm_link_select=_llm_link_select,
            insecure_ssl=_insecure(),
            min_chars=200,
        )
    return _EXTRACTOR


def get_extractor() -> ContentExtractor:
    """Публичный доступ к singleton-экстрактору (для site-ингеста)."""
    return _get_extractor()


# --- Прогресс фоновой работы (прогресс-бар на странице) ---
# Общий индикатор для долгих этапов: дочитка тел RSS + сбор site-источников.
# total — сколько «единиц» надо сделать; done — сколько сделано; phase — что идёт.
_ENRICH: dict = {"phase": "", "total": 0, "done": 0, "active": False}


def enrich_status() -> dict:
    """Снимок прогресса для UI (прогресс-бар)."""
    st = dict(_ENRICH)
    st["pct"] = round(100 * st["done"] / st["total"]) if st["total"] else 100
    st["failed"] = 0 if st["active"] else st.get("failed_final", 0)
    return st


def progress_start(total: int, phase: str = "") -> None:
    _ENRICH.update(total=total, done=0, phase=phase, active=total > 0)
    _ENRICH.pop("failed_final", None)


def progress_tick(n: int = 1) -> None:
    _ENRICH["done"] = min(_ENRICH["done"] + n, _ENRICH["total"])


def progress_finish(failed: int = 0) -> None:
    _ENRICH["failed_final"] = failed
    _ENRICH["done"] = _ENRICH["total"]
    _ENRICH["active"] = False


async def enrich_static(items: list[SourceItem], *, concurrency: int = 10) -> int:
    """Дочитать тело статическим тиром, параллельно (быстро, INLINE — без прогресс-бара).

    Возвращает сколько тел получено. Остальное дочитывается в фоне (см. ingest).
    """
    ext = _get_extractor()
    targets = [it for it in items if it.url and not it.text]
    if not targets:
        return 0
    sem = asyncio.Semaphore(concurrency)

    async def _one(it: SourceItem) -> None:
        async with sem:
            try:
                art = await asyncio.to_thread(ext.extract_static, it.url)
            except Exception:  # noqa: BLE001
                return
        if art.ok and art.text:
            it.text = art.text[:_TEXT_LIMIT]

    await asyncio.gather(*(_one(it) for it in targets))
    return sum(1 for it in targets if it.text)


async def render_body(item: SourceItem) -> bool:
    """Дочитать тело ОДНОГО материала браузером (Playwright→camoufox). True если получилось."""
    ext = _get_extractor()
    use_llm = bool(os.getenv("OPENAI_API_KEY"))
    try:
        art = await ext.extract_article(item.url, min_tier=1, use_llm_fallback=use_llm)
    except Exception:  # noqa: BLE001
        return False
    if art and art.ok and art.text:
        item.text = art.text[:_TEXT_LIMIT]
        return True
    return False


async def enrich_texts(candidates: list[Candidate], *, limit: int = 4) -> list[str]:
    """Дочитать полный текст для первых `limit` кандидатов (с URL). Мутирует item.text."""
    ext = _get_extractor()
    notes: list[str] = []
    done = 0
    for cand in candidates[:limit]:
        if cand.item.text or not cand.item.url:
            continue
        try:
            art = await ext.extract_article(cand.item.url)
        except Exception as exc:  # noqa: BLE001
            notes.append(f"⚠ {cand.item.source_name}: {exc}")
            continue
        if art.ok:
            cand.item.text = art.text[:_TEXT_LIMIT]
            done += 1
    notes.insert(0, f"дочитано статей: {done}/{min(limit, len(candidates))}")
    return notes
