"""LLM-шаг Draft — текст поста по брифам (кульминация флоу оригинала).

Writer работает ТОЛЬКО по брифам (factual + analytical) + формату — не по исходной
статье, без перевода. Выдаёт готовый короткий авторский Telegram-пост (свободный
текст, не JSON). Нужны собранные факт-бриф и аналитика кандидата.
"""
from __future__ import annotations

import asyncio
import hashlib

from pydantic import BaseModel

from src.app.pipeline.analytical_brief import latest_analytical
from src.app.pipeline.author import AuthorProfile, default_author_profile, render_persona
from src.app.pipeline.factual_brief import latest_factual
from src.domain.pipeline.models import Candidate
from src.providers.llm import LLMError, Message, OpenAIClient
from src.shared.log_config import get_logger

logger = get_logger(__name__)

AVAILABLE_MODELS = [
    "gpt-5.4-mini", "gpt-5.4", "gpt-5",
    "gpt-4o-mini", "gpt-4o",
]

DEFAULT_SYSTEM = (
    "Ты пишешь короткий авторский пост для Telegram-канала про финансовые рынки. "
    "Пиши СРАЗУ на русском, живо и по делу: не как RSS-новость и не как перевод. "
    "Опирайся ТОЛЬКО на брифы (факты и аналитику), ничего не выдумывай сверх них. "
    "Структура: сначала коротко зафиксируй, что произошло, затем рыночный смысл и "
    "главный тезис. 2–4 коротких абзаца, без канцелярита и воды."
)

DEFAULT_USER_TEMPLATE = (
    "Заголовок: {title} ({source})\n"
    "Редакционный формат: {format}\n\n"
    "ФАКТЫ:\n"
    "- событие: {event}\n"
    "- выжимка: {facts}\n"
    "- цифры: {numbers}\n\n"
    "АНАЛИТИКА:\n"
    "- главный тезис: {thesis}\n"
    "- контекст: {context}\n"
    "- механика влияния: {mechanics}\n"
    "- затронутые активы: {assets}\n\n"
    "Напиши пост."
)


class DraftConfig(BaseModel):
    """Настройки LLM-шага Draft (редактируются на странице)."""

    model: str = "gpt-5.4"
    system_prompt: str = DEFAULT_SYSTEM
    user_template: str = DEFAULT_USER_TEMPLATE
    max_tokens: int = 900
    temperature: float = 0.6
    top_p: float = 1.0
    limit: int = 3

    def fingerprint(self) -> str:
        raw = (
            f"{self.model}|{self.system_prompt}|{self.user_template}|"
            f"{self.max_tokens}|{self.temperature}|{self.top_p}"
        )
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


def default_draft_config() -> DraftConfig:
    return DraftConfig()


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render_user_prompt(template: str, cand: Candidate, factual: dict, analytical: dict) -> str:
    ctx = _SafeDict(
        title=cand.clean_title or cand.item.title,
        source=cand.item.source_name,
        format=cand.fmt or "market_navigation",
        event=factual.get("event", ""),
        facts=factual.get("summary", ""),
        numbers=", ".join(factual.get("numbers", []) or []) or "—",
        thesis=analytical.get("thesis", ""),
        context=analytical.get("context", ""),
        mechanics=analytical.get("mechanics", ""),
        assets=", ".join(analytical.get("affected_assets", []) or []) or "—",
    )
    try:
        return template.format_map(ctx)
    except (ValueError, IndexError, KeyError):
        return template


# Кэш: {"<item_id>|<draft_fp>|<inputs_fp>": text}.
_CACHE: dict[str, str] = {}


async def _one(cand: Candidate, factual: dict, analytical: dict, client: OpenAIClient, config: DraftConfig, persona: str) -> str | None:
    inputs_fp = hashlib.sha1(
        (repr(sorted(factual.items())) + repr(sorted(analytical.items())) + persona).encode()
    ).hexdigest()[:8]
    key = f"{cand.item.id}|{config.fingerprint()}|{inputs_fp}"
    if key in _CACHE:
        return _CACHE[key]
    # Персона автора идёт первой в system-промте — writer пишет «в характере».
    system = f"{persona}\n\n{config.system_prompt}" if persona else config.system_prompt
    try:
        text = await client.chat(
            [Message(role="user", content=render_user_prompt(config.user_template, cand, factual, analytical))],
            system=system,
            max_tokens=config.max_tokens,
            temperature=config.temperature,
            top_p=config.top_p,
        )
    except LLMError as exc:
        logger.warning(f"draft LLM error для {cand.item.id}: {exc}")
        return None
    text = (text or "").strip()
    _CACHE[key] = text
    return text


async def build_drafts(
    candidates: list[Candidate], config: DraftConfig, author: AuthorProfile | None = None
) -> dict:
    """Сгенерировать посты по кандидатам, у которых есть факт-бриф И аналитика."""
    author = author or default_author_profile()
    persona = render_persona(author)
    targets = candidates[: config.limit]
    if not targets:
        return {"status": "empty", "items": [], "note": "нет кандидатов", "config": config}

    ready = []
    missing = 0
    for c in targets:
        f, a = latest_factual(c.item.id), latest_analytical(c.item.id)
        if f and a:
            ready.append((c, f, a))
        else:
            missing += 1

    if not ready:
        return {
            "status": "no_briefs",
            "items": [],
            "note": "нужны факт-бриф И аналитика — сначала собери оба шага выше",
            "config": config,
        }

    try:
        client = OpenAIClient(model=config.model)
    except LLMError as exc:
        return {"status": "no_key", "items": [], "note": str(exc), "config": config}

    from src.app.web.services.llm_usage_tracker import collect_usage, format_cost
    with collect_usage("Draft") as usage:
        texts = await asyncio.gather(*[_one(c, f, a, client, config, persona) for c, f, a in ready])
    items = [{"cand": c, "text": t} for (c, f, a), t in zip(ready, texts)]
    ok = sum(1 for t in texts if t)
    note = f"сгенерировано постов: {ok}/{len(ready)} · автор «{author.name}»"
    if missing:
        note += f" · без брифов пропущено: {missing}"
    cost = format_cost(usage)
    if cost:
        note = f"{note} · {cost}"
    return {"status": "ok", "items": items, "note": note, "config": config}
