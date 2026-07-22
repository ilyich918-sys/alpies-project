"""Langfuse client bootstrap для проекта.

Best practices:
  1. Init Langfuse ДО первого LLM-вызова.
  2. Mask PII (ИНН, БИК, счёт, ФИО, адрес) до отправки в Langfuse.
  3. Вызывать flush() на shutdown.

В коде использовать drop-in импорт `from langfuse.openai import openai`.
"""
from __future__ import annotations

import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Dict, Iterator, Optional

from src.shared.log_config import get_logger

logger = get_logger(__name__)


# === Trace context (для пробрасывания draft_id/inn/session через стек) ===
#
# Заполняется на границе API-эндпоинта через `with langfuse_trace(...)`,
# читается внутри `OpenAIClient._create`. Снимает необходимость править
# 10+ сигнатур matcher-функций — они вызывают llm.chat_json как раньше,
# а контекст (session/draft/inn) автоматически приклеивается к trace.

_TRACE_CTX: ContextVar[Optional[Dict[str, Any]]] = ContextVar(
    "langfuse_trace_ctx", default=None
)


@contextmanager
def langfuse_trace(
    *,
    draft_id: Optional[int] = None,
    inn: Optional[str] = None,
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Iterator[Dict[str, Any]]:
    """Открывает trace-контекст для всех LLM-вызовов в этом scope.

    Использование:
        with langfuse_trace(draft_id=476, inn="500408869658"):
            await suggest_analyze(...)   # вызовы внутри подхватят draft_id
            await suggest_monthly(...)

    Если session_id не указан явно — он формируется из draft_id или inn:
    `draft-{draft_id}` / `inn-{inn}`. Это группирует все trace'ы одного
    пользовательского flow в Sessions view Langfuse.
    """
    ctx: Dict[str, Any] = {}
    if draft_id is not None:
        ctx["draft_id"] = draft_id
    if inn is not None:
        ctx["inn"] = inn
    if user_id is not None:
        ctx["user_id"] = user_id
    if session_id is not None:
        ctx["session_id"] = session_id
    elif draft_id is not None:
        ctx["session_id"] = f"draft-{draft_id}"
    elif inn is not None:
        ctx["session_id"] = f"inn-{inn}"
    if extra:
        ctx.update(extra)

    token = _TRACE_CTX.set(ctx)
    try:
        yield ctx
    finally:
        _TRACE_CTX.reset(token)


def get_trace_ctx() -> Dict[str, Any]:
    """Возвращает текущий trace-контекст (или пустой dict)."""
    return _TRACE_CTX.get() or {}


# === Prompt versions registry ===
#
# Версия — это идентификатор содержимого system-промпта.
# Каждая правка system-промпта (текст или schema) обязана бампнуть здесь
# соответствующий ключ. Версия автоматически попадает в metadata Langfuse-
# trace'а через OpenAIClient._create, что позволяет в UI фильтровать
# trace'ы по конкретной редакции промпта и сравнивать «было/стало».
#
# Формат: 2026-MM-DD-vN (дата последнего изменения + порядковый номер).

PROMPT_VERSIONS: Dict[str, str] = {
    # ─── Rationale (gpt-4o-mini, markdown output) ───
    "rationale-revenue":   "2026-05-16-v2",  # grounding anchor + placeholder template
    "rationale-criteria":  "2026-05-16-v2",  # grounding anchor + placeholder template
    "rationale-acquiring": "2026-05-16-v2",  # grounding anchor + placeholder template
    "rationale-payroll":   "2026-05-16-v3",  # ip/ul branching removed: единая логика для обоих типов
    # ─── Matcher (gpt-4o, structured JSON output) ───
    "matcher-analyze":                       "2026-05-18-v5",  # клиентские пакеты для опта (6 шаблонов: FMCG/стройка/одежда/IT/химия/мебель) — расширение customer_categories
    "matcher-expand-description":            "2026-05-18-v6",  # убрано terminals_count из revenue_sources (фронт не использует, downstream тоже)
    "matcher-monthly":                       "2026-05-15-v1",
    "matcher-criteria":                      "2026-05-18-v4",  # sno нормализован до УСН|ОСНО (другие спецрежимы маппятся в УСН)
    "matcher-acquiring":                     "2026-06-04-v4",  # убран purpose_template (генерация берёт стандартный шаблон) + merchant_id null (#690)
    "matcher-payroll":                       "2026-05-18-v5",  # sno нормализован до УСН|ОСНО + HARD-FLOOR profit ≥ 2% × monthly
    "matcher-rerank-subcategory":            "2026-05-15-v1",
    "matcher-evaluate-pair":                 "2026-05-15-v1",
    "matcher-build-portfolio-chunk":         "2026-06-05-v2",  # убран {date_full} (генератор его не раскрывает) + whitelist-валидация плейсхолдеров
    "matcher-build-portfolio-chunk-stream":  "2026-06-05-v2",  # убран {date_full} (генератор его не раскрывает) + whitelist-валидация плейсхолдеров
    "matcher-pick-incoming-contract-form":   "2026-05-15-v1",
}


def get_prompt_version(name: Optional[str]) -> Optional[str]:
    """Возвращает версию промпта по его имени (см. PROMPT_VERSIONS).
    Возвращает None если имя неизвестно — это не ошибка, просто новый
    промпт ещё не зарегистрирован."""
    if not name:
        return None
    return PROMPT_VERSIONS.get(name)


def bind_trace_ctx(
    *,
    draft_id: Optional[int] = None,
    inn: Optional[str] = None,
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
):
    """Императивная версия `langfuse_trace` — для случаев когда оборачивать
    эндпоинт в `with` слишком инвазивно (большое тело + try/except).

    Возвращает token. Обязательно вызвать `release_trace_ctx(token)` в
    блоке finally.

    Пример:
        token = bind_trace_ctx(draft_id=draft_id, inn=inn)
        try:
            ... # downstream LLM calls автоматически подхватят ctx
        finally:
            release_trace_ctx(token)
    """
    ctx: Dict[str, Any] = {}
    if draft_id is not None:
        ctx["draft_id"] = draft_id
    if inn is not None:
        ctx["inn"] = inn
    if user_id is not None:
        ctx["user_id"] = user_id
    if session_id is not None:
        ctx["session_id"] = session_id
    elif draft_id is not None:
        ctx["session_id"] = f"draft-{draft_id}"
    elif inn is not None:
        ctx["session_id"] = f"inn-{inn}"
    if extra:
        ctx.update(extra)
    return _TRACE_CTX.set(ctx)


def release_trace_ctx(token: Any) -> None:
    """Парная к bind_trace_ctx."""
    _TRACE_CTX.reset(token)

# Singleton state — Langfuse SDK сам кеширует client глобально, мы только
# инициализируем mask один раз.
_initialized: bool = False


# === PII-маскирование ===
#
# Маскируем чувствительные данные ДО отправки в Langfuse. Используется как
# `Langfuse(mask=...)` — функция вызывается на ВСЕХ inputs / outputs / metadata
# рекурсивно (dict, list, str).
#
# Подход: оставляем структуру и контекст, но скрываем конкретные значения.
# Это нужно чтобы trace оставался полезным для debug, но при этом не было
# утечки клиентских данных в observability-стэк.

_INN_RE = re.compile(r"\b\d{10}(?:\d{2})?\b")          # 10 (ЮЛ) или 12 (ИП) цифр
_BANK_ACCOUNT_RE = re.compile(r"\b\d{20}\b")            # БИК-счёт 20 цифр
_BIK_RE = re.compile(r"\b04\d{7}\b")                    # БИК банков РФ всегда 04xxxxxxx
_PHONE_RE = re.compile(r"\+7\d{10}\b|\b8\d{10}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")


def _mask_string(s: str) -> str:
    s = _INN_RE.sub("[INN]", s)
    s = _BANK_ACCOUNT_RE.sub("[ACCOUNT]", s)
    s = _BIK_RE.sub("[BIK]", s)
    s = _PHONE_RE.sub("[PHONE]", s)
    s = _EMAIL_RE.sub("[EMAIL]", s)
    return s


def mask_pii(data: Any, **_kwargs: Any) -> Any:
    """Рекурсивно маскирует ИНН/счета/БИК/телефоны/email в любых структурах.

    Сигнатура соответствует Langfuse mask API: `mask(data, **kwargs) -> Any`.
    Возвращает копию данных с заменёнными значениями.
    """
    if isinstance(data, str):
        return _mask_string(data)
    if isinstance(data, dict):
        return {k: mask_pii(v) for k, v in data.items()}
    if isinstance(data, list):
        return [mask_pii(v) for v in data]
    return data


# === Bootstrap ===


def init_langfuse() -> bool:
    """Инициализирует Langfuse SDK с mask-функцией.

    Идемпотентна — повторные вызовы no-op. Вызывать из FastAPI lifespan startup,
    из worker entrypoint, из CLI-скриптов перед первым LLM-вызовом.

    Returns: True если Langfuse активен, False если ключей нет или импорт упал.
    """
    global _initialized
    if _initialized:
        return True

    public_key = os.environ.get("LANGFUSE_PUBLIC_KEY")
    secret_key = os.environ.get("LANGFUSE_SECRET_KEY")
    host = os.environ.get("LANGFUSE_HOST") or os.environ.get("LANGFUSE_BASE_URL")

    if not (public_key and secret_key and host):
        logger.info(
            "langfuse_setup: LANGFUSE_* env not configured — tracing disabled"
        )
        _initialized = True  # чтобы не пытаться повторно
        return False

    try:
        from langfuse import Langfuse  # noqa: WPS433
    except ImportError:
        logger.warning("langfuse_setup: package not installed — tracing disabled")
        _initialized = True
        return False

    # Langfuse поддерживает оба имени env'а; для drop-in openai используется
    # глобальный singleton, который читает env сам. Но Langfuse(mask=...) ниже
    # переопределяет глобальный client.
    Langfuse(
        public_key=public_key,
        secret_key=secret_key,
        host=host,
        mask=mask_pii,
    )
    logger.info(
        f"langfuse_setup: initialized (host={host}, mask=on)"
    )
    _initialized = True
    return True


async def flush_langfuse() -> None:
    """Сброс отложенных событий в Langfuse. Вызывать перед shutdown."""
    if not _initialized:
        return
    try:
        from langfuse import get_client  # noqa: WPS433

        client = get_client()
        client.flush()
        logger.info("langfuse_setup: flushed pending events")
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"langfuse_setup: flush failed: {exc}")
