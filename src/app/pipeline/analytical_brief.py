"""LLM-шаг Analytical Brief — факты → рыночный смысл (порт providers/llm).

По флоу оригинала идёт ПОСЛЕ factual brief и строится НА ЕГО ОСНОВЕ: берёт
нейтральные факты и объясняет рыночный смысл (контекст, механику влияния,
сценарии, затронутые активы, главный тезис).

Работает по топ publish-кандидатам, у которых уже собран факт-бриф. Настройки
(модель, промты, params) редактируются на странице. Кэш + graceful, как в factual.
"""
from __future__ import annotations

import asyncio
import hashlib

from pydantic import BaseModel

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
    "Ты рыночный аналитик. По НЕЙТРАЛЬНЫМ фактам объясни рыночный смысл события: "
    "контекст (почему это важно для рынка), механику (КОНКРЕТНЫЙ канал влияния — "
    "ставки, доходности, рубль, нефть, ликвидность, бюджет, облигации, акции, экспорт), "
    "возможные сценарии, затронутые активы и один главный тезис. Без воды и общих "
    "фраз вроде «может повлиять на рынок». Опирайся только на факты. Отвечай на русском."
)

DEFAULT_USER_TEMPLATE = (
    "Событие: {event}\n"
    "Факты: {facts}\n"
    "Цифры: {numbers}\n"
    "Участники: {participants}\n"
    "Затронутые активы (по фактам): {assets}\n"
    "Заголовок: {title} ({source})"
)

BRIEF_SCHEMA = {
    "type": "object",
    "properties": {
        "context": {"type": "string", "description": "почему это важно для рынка"},
        "mechanics": {"type": "string", "description": "конкретный канал влияния"},
        "scenarios": {"type": "array", "items": {"type": "string"}},
        "affected_assets": {"type": "array", "items": {"type": "string"}},
        "thesis": {"type": "string", "description": "один главный тезис поста"},
    },
    "required": ["context", "mechanics", "scenarios", "affected_assets", "thesis"],
    "additionalProperties": False,
}


class AnalyticalBriefConfig(BaseModel):
    """Настройки LLM-шага Analytical Brief (редактируются на странице)."""

    model: str = "gpt-5.4-mini"
    system_prompt: str = DEFAULT_SYSTEM
    user_template: str = DEFAULT_USER_TEMPLATE
    max_tokens: int = 1100   # русский «дорогой» по токенам — иначе JSON обрывается
    temperature: float = 0.3
    top_p: float = 1.0
    limit: int = 4

    def fingerprint(self) -> str:
        raw = (
            f"{self.model}|{self.system_prompt}|{self.user_template}|"
            f"{self.max_tokens}|{self.temperature}|{self.top_p}"
        )
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


def default_analytical_config() -> AnalyticalBriefConfig:
    return AnalyticalBriefConfig()


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render_user_prompt(template: str, cand: Candidate, factual: dict) -> str:
    ctx = _SafeDict(
        title=cand.clean_title or cand.item.title,
        source=cand.item.source_name,
        event=factual.get("event", ""),
        facts=factual.get("summary", ""),
        numbers=", ".join(factual.get("numbers", []) or []) or "—",
        participants=", ".join(factual.get("participants", []) or []) or "—",
        assets=", ".join(factual.get("assets", []) or []) or "—",
    )
    try:
        return template.format_map(ctx)
    except (ValueError, IndexError, KeyError):
        return template


# Кэш: {"<item_id>|<analytical_fp>|<factual_fp>": brief}.
_CACHE: dict[str, dict] = {}
# Последняя собранная аналитика по id материала (для связки с draft).
_LATEST_ANALYTICAL: dict[str, dict] = {}


def latest_analytical(item_id: str) -> dict | None:
    """Последняя собранная аналитика для материала (или None)."""
    return _LATEST_ANALYTICAL.get(item_id)


async def _one(cand: Candidate, factual: dict, client: OpenAIClient, config: AnalyticalBriefConfig) -> dict | None:
    factual_fp = hashlib.sha1(repr(sorted(factual.items())).encode()).hexdigest()[:8]
    key = f"{cand.item.id}|{config.fingerprint()}|{factual_fp}"
    if key in _CACHE:
        return _CACHE[key]
    try:
        brief = await client.chat_json(
            [Message(role="user", content=render_user_prompt(config.user_template, cand, factual))],
            schema=BRIEF_SCHEMA,
            system=config.system_prompt,
            max_tokens=config.max_tokens,
            temperature=config.temperature,
            top_p=config.top_p,
        )
    except LLMError as exc:
        logger.warning(f"analytical brief LLM error для {cand.item.id}: {exc}")
        return None
    _CACHE[key] = brief
    _LATEST_ANALYTICAL[cand.item.id] = brief
    return brief


async def build_analytical(candidates: list[Candidate], config: AnalyticalBriefConfig) -> dict:
    """Собрать аналитику по топ publish-кандидатам, у которых есть факт-бриф."""
    targets = candidates[: config.limit]
    if not targets:
        return {"status": "empty", "items": [], "note": "нет кандидатов", "config": config}

    # разделяем: у кого есть факт-бриф, у кого нет
    with_facts = [(c, latest_factual(c.item.id)) for c in targets]
    missing = [c for c, f in with_facts if not f]
    ready = [(c, f) for c, f in with_facts if f]

    if not ready:
        return {
            "status": "no_facts",
            "items": [],
            "note": "ни у одного кандидата нет факт-брифа — сначала нажми «Собрать факт-брифы»",
            "config": config,
        }

    try:
        client = OpenAIClient(model=config.model)
    except LLMError as exc:
        return {"status": "no_key", "items": [], "note": str(exc), "config": config}

    from src.app.web.services.llm_usage_tracker import collect_usage, format_cost
    with collect_usage("Analytical Brief") as usage:
        briefs = await asyncio.gather(*[_one(c, f, client, config) for c, f in ready])
    items = [{"cand": c, "factual": f, "brief": b} for (c, f), b in zip(ready, briefs)]
    ok = sum(1 for b in briefs if b)
    note = f"собрано аналитики: {ok}/{len(ready)}"
    if missing:
        note += f" · без факт-брифа пропущено: {len(missing)}"
    cost = format_cost(usage)
    if cost:
        note = f"{note} · {cost}"
    return {"status": "ok", "items": items, "note": note, "config": config}
