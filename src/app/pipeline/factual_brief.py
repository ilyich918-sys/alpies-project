"""LLM-шаг Factual Brief — нейтральные факты из заголовка (порт providers/llm).

Модель, мастер-промт (system) и шаблон промта (user) — НАСТРАИВАЕМЫЕ (LLMBriefConfig),
редактируются на странице. Запуск по требованию для топ publish-кандидатов; результат
кэшируется по (id материала + отпечаток конфига), чтобы правка промта давала свежий бриф.
Ошибки/отсутствие ключа не роняют страницу.
"""
from __future__ import annotations

import asyncio
import hashlib

from pydantic import BaseModel

from src.domain.pipeline.models import Candidate
from src.providers.llm import LLMError, Message, OpenAIClient
from src.shared.log_config import get_logger

logger = get_logger(__name__)

# Актуальные модели (проверено по /v1/models на аккаунте). gpt-5.x — новейшие.
AVAILABLE_MODELS = [
    "gpt-5.4-mini", "gpt-5.4", "gpt-5",
    "gpt-4o-mini", "gpt-4o",
]

DEFAULT_SYSTEM = (
    "Ты выделяешь НЕЙТРАЛЬНЫЕ факты из финансовой новости. Только то, что прямо "
    "следует из текста: без интерпретаций, оценок и домыслов. Если данных нет — "
    "оставляй поле пустым. Отвечай на русском."
)

DEFAULT_USER_TEMPLATE = (
    "Заголовок: {title}\n"
    "Источник: {source} (язык: {lang})\n"
    "Числа из заголовка: {numbers}\n"
    "Ссылка: {url}\n"
    "Текст статьи (если дочитан): {text}"
)

# Строгая JSON-схема (OpenAI strict: все поля required + additionalProperties=false).
BRIEF_SCHEMA = {
    "type": "object",
    "properties": {
        "event": {"type": "string", "description": "что произошло, одной фразой"},
        "date": {"type": "string", "description": "дата/период или пусто"},
        "participants": {"type": "array", "items": {"type": "string"}},
        "numbers": {"type": "array", "items": {"type": "string"}},
        "assets": {"type": "array", "items": {"type": "string"},
                   "description": "затронутые активы/рынки"},
        "summary": {"type": "string", "description": "1-2 нейтральные фразы фактов"},
    },
    "required": ["event", "date", "participants", "numbers", "assets", "summary"],
    "additionalProperties": False,
}


class LLMBriefConfig(BaseModel):
    """Настройки LLM-шага Factual Brief (редактируются на странице)."""

    model: str = "gpt-5.4-mini"
    system_prompt: str = DEFAULT_SYSTEM
    user_template: str = DEFAULT_USER_TEMPLATE
    max_tokens: int = 1200   # русский «дорогой» по токенам — иначе JSON обрывается
    temperature: float = 0.2  # 0 = детерминизм, выше = разнообразнее
    top_p: float = 1.0        # nucleus sampling; 1.0 = выкл
    limit: int = 5            # сколько топ publish-кандидатов брифовать за раз

    def fingerprint(self) -> str:
        raw = (
            f"{self.model}|{self.system_prompt}|{self.user_template}|"
            f"{self.max_tokens}|{self.temperature}|{self.top_p}"
        )
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


def default_brief_config() -> LLMBriefConfig:
    return LLMBriefConfig()


class _SafeDict(dict):
    """Отсутствующий плейсхолдер оставляем как есть, а не роняем format."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render_user_prompt(template: str, cand: Candidate) -> str:
    ctx = _SafeDict(
        title=cand.clean_title or cand.item.title,
        source=cand.item.source_name,
        lang=cand.item.lang,
        numbers=", ".join(cand.numeric_signals) or "—",
        url=cand.item.url or "",
        text=cand.item.text or "—",
    )
    try:
        return template.format_map(ctx)
    except (ValueError, IndexError, KeyError):
        # кривой шаблон (незакрытая скобка и т.п.) — не роняем, отдаём как есть
        return template


# Кэш готовых брифов: {"<item_id>|<config_fingerprint>": brief_dict}.
_BRIEF_CACHE: dict[str, dict] = {}
# Последний собранный факт-бриф по id материала (для связки с analytical brief).
_LATEST_FACTUAL: dict[str, dict] = {}


def latest_factual(item_id: str) -> dict | None:
    """Последний собранный факт-бриф для материала (или None, если ещё не собран)."""
    return _LATEST_FACTUAL.get(item_id)


async def _one_brief(cand: Candidate, client: OpenAIClient, config: LLMBriefConfig) -> dict | str | None:
    key = f"{cand.item.id}|{config.fingerprint()}|t{len(cand.item.text)}"
    if key in _BRIEF_CACHE:
        return _BRIEF_CACHE[key]
    try:
        brief = await client.chat_json(
            [Message(role="user", content=render_user_prompt(config.user_template, cand))],
            schema=BRIEF_SCHEMA,
            system=config.system_prompt,
            max_tokens=config.max_tokens,
            temperature=config.temperature,
            top_p=config.top_p,
        )
    except LLMError as exc:
        logger.warning(f"factual brief LLM error для {cand.item.id}: {exc}")
        return str(exc)  # строка = ошибка (в build_briefs объяснится пользователю)
    _BRIEF_CACHE[key] = brief
    _LATEST_FACTUAL[cand.item.id] = brief
    return brief


def _explain_llm_error(raw: str, model: str) -> str:
    """Человеческое объяснение ошибки LLM для UI."""
    if "not a chat model" in raw:
        return f"модель «{model}» не поддерживает chat-режим — выбери другую"
    if "does not exist" in raw or "model_not_found" in raw or "404" in raw:
        return f"модель «{model}» недоступна для этого ключа"
    if "api_key" in raw.lower() or "authentication" in raw.lower():
        return "проблема с OpenAI-ключом"
    return f"ошибка LLM: {raw[:120]}"


async def build_briefs(candidates: list[Candidate], config: LLMBriefConfig) -> dict:
    """Собрать брифы для первых `config.limit` кандидатов. Возвращает payload для UI."""
    targets = candidates[: config.limit]
    if not targets:
        return {"status": "empty", "items": [], "note": "нет кандидатов для брифа", "config": config}

    try:
        client = OpenAIClient(model=config.model)
    except LLMError as exc:
        return {"status": "no_key", "items": [], "note": str(exc), "config": config}

    from src.app.web.services.llm_usage_tracker import collect_usage, format_cost
    with collect_usage("Factual Brief") as usage:
        results = await asyncio.gather(*[_one_brief(c, client, config) for c in targets])
    briefs = [r if isinstance(r, dict) else None for r in results]
    errors = [r for r in results if isinstance(r, str)]
    items = [{"cand": c, "brief": b} for c, b in zip(targets, briefs)]
    ok = sum(1 for b in briefs if b)
    note = f"собрано брифов: {ok}/{len(targets)}"
    status = "ok"
    if ok == 0 and errors:  # всё упало — показываем ПОЧЕМУ, а не молчим
        note = f"собрано брифов: 0/{len(targets)} — {_explain_llm_error(errors[0], config.model)}"
        status = "error"
    cost = format_cost(usage)
    if cost:
        note = f"{note} · {cost}"
    return {"status": status, "items": items, "note": note, "config": config}
