"""Учёт расхода токенов LLM и стоимость в рублях.

`record_openai_response(model, response)` вызывается из OpenAIClient после КАЖДОГО
ответа (и chat, и chat_json). Здесь мы считаем токены и стоимость. Через
`collect_usage()` вокруг батча вызовов (напр. сбор факт-брифов) собираем расход
именно этого этапа, чтобы показать «сколько токенов и рублей» прямо в UI.

Цены — приблизительные (USD за 1M токенов), правь под факт. Курс USD→RUB — из env
USD_RUB_RATE (по умолчанию 95).
"""
from __future__ import annotations

import contextlib
import os
from contextvars import ContextVar

# USD за 1 000 000 токенов: (input, output). Прайс OpenAI, сверено 2026-07-21:
#   gpt-5.4 / gpt-5.4-mini — со страницы developers.openai.com/api/docs/pricing;
#   gpt-4o / gpt-4o-mini — устоявшийся прайс; gpt-5 — прайс запуска.
PRICING_USD_PER_1M: dict[str, tuple[float, float]] = {
    "gpt-5.4": (2.50, 15.00),
    "gpt-5.4-mini": (0.75, 4.50),
    "gpt-5": (1.25, 10.00),
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
}
_DEFAULT_PRICE = (1.25, 10.00)  # если модель не в прайсе — как gpt-5


# Курс USD→RUB: тянем из ЦБ РФ по API, кэшируем на день. Фолбэк — env/последний/95.
_RATE: dict = {"value": None, "day": None, "source": "нет"}
_FALLBACK_RATE = 95.0
_CBR_URL = "https://www.cbr-xml-daily.ru/daily_json.js"


async def ensure_rate(today: str) -> float:
    """Обновить курс из ЦБ РФ (раз в день). Вызывать из async-хэндлеров перед показом.

    today — строка YYYY-MM-DD (передаём снаружи, чтобы не звать Date внутри)."""
    env = os.getenv("USD_RUB_RATE")
    if env:  # явный override окружения — приоритетнее API
        try:
            _RATE.update(value=float(env), day=today, source="env")
            return _RATE["value"]
        except ValueError:
            pass
    if _RATE["value"] is not None and _RATE["day"] == today:
        return _RATE["value"]
    try:
        import httpx
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(_CBR_URL)
            usd = float(r.json()["Valute"]["USD"]["Value"])
        _RATE.update(value=usd, day=today, source="ЦБ РФ")
        return usd
    except Exception:  # noqa: BLE001
        # оставляем последний известный курс, иначе дефолт
        if _RATE["value"] is None:
            _RATE.update(value=_FALLBACK_RATE, source="дефолт (API недоступен)")
        return _RATE["value"]


def usd_rub_rate() -> float:
    """Текущий кэшированный курс (обновляется через ensure_rate)."""
    return _RATE["value"] if _RATE["value"] is not None else _FALLBACK_RATE


def rate_source() -> str:
    return _RATE["source"]


# Сборщик расхода для текущего батча (устанавливается через collect_usage()).
_COLLECTOR: ContextVar[list | None] = ContextVar("llm_usage_collector", default=None)
# Текущий этап (для накопления по этапам: Парсинг / Factual / Analytical / Draft).
_STAGE: ContextVar[str] = ContextVar("llm_usage_stage", default="Прочее")

# Накопленные итоги по ЭТАПАМ за жизнь процесса.
_STAGE_TOTALS: dict[str, dict] = {}


def _cost_usd(model: str, prompt: int, completion: int) -> float:
    pin, pout = PRICING_USD_PER_1M.get(model, _DEFAULT_PRICE)
    return prompt / 1_000_000 * pin + completion / 1_000_000 * pout


def record_openai_response(model: str, response) -> None:
    """Хук: учесть токены одного ответа OpenAI. Не роняет вызов при любой форме ответа."""
    usage = getattr(response, "usage", None)
    if usage is None:
        return
    prompt = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion = int(getattr(usage, "completion_tokens", 0) or 0)
    usd = _cost_usd(model, prompt, completion)

    st = _STAGE_TOTALS.setdefault(_STAGE.get(), {"calls": 0, "prompt": 0, "completion": 0, "usd": 0.0})
    st["calls"] += 1
    st["prompt"] += prompt
    st["completion"] += completion
    st["usd"] += usd

    col = _COLLECTOR.get()
    if col is not None:
        col.append({"model": model, "prompt": prompt, "completion": completion, "usd": usd})


@contextlib.contextmanager
def collect_usage(stage: str = "Прочее"):
    """Собрать расход LLM-вызовов внутри блока и отнести их к указанному ЭТАПУ.

    Работает и в asyncio.gather-тасках (контекст копируется в таск, список общий).
    """
    col: list = []
    t_col = _COLLECTOR.set(col)
    t_stage = _STAGE.set(stage)
    try:
        yield col
    finally:
        _COLLECTOR.reset(t_col)
        _STAGE.reset(t_stage)


def batch_cost(collector: list) -> dict:
    """Итог по собранному батчу: токены, USD, RUB."""
    prompt = sum(c["prompt"] for c in collector)
    completion = sum(c["completion"] for c in collector)
    usd = sum(c["usd"] for c in collector)
    return {
        "calls": len(collector),
        "prompt": prompt,
        "completion": completion,
        "tokens": prompt + completion,
        "usd": usd,
        "rub": usd * usd_rub_rate(),
    }


def format_cost(collector: list) -> str:
    """Короткая строка для UI: «12 500 ток. (in 9k/out 3.5k) · ≈ 3.20 ₽»."""
    b = batch_cost(collector)
    if not b["calls"]:
        return ""
    return (f"{b['tokens']:,} ток. (in {b['prompt']:,} / out {b['completion']:,}) "
            f"· ≈ {b['rub']:.2f} ₽").replace(",", " ")


def stage_totals() -> dict:
    """Разбивка расходов по этапам + общий итог (для плашки на вебе)."""
    rate = usd_rub_rate()
    rows = []
    grand = {"calls": 0, "tokens": 0, "usd": 0.0}
    for name, st in _STAGE_TOTALS.items():
        tokens = st["prompt"] + st["completion"]
        rows.append({
            "stage": name, "calls": st["calls"],
            "prompt": st["prompt"], "completion": st["completion"],
            "tokens": tokens, "rub": st["usd"] * rate,
        })
        grand["calls"] += st["calls"]
        grand["tokens"] += tokens
        grand["usd"] += st["usd"]
    rows.sort(key=lambda r: r["rub"], reverse=True)
    return {
        "rows": rows,
        "total": {"calls": grand["calls"], "tokens": grand["tokens"], "rub": grand["usd"] * rate},
        "rate": rate,
        "rate_source": rate_source(),
    }


async def notify_openai_quota_exhausted(error_message: str) -> None:
    """Заглушка хука уведомления об исчерпании квоты (алертов пока нет)."""
    return
