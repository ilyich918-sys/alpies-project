"""Клиент OpenAI Responses API.

Модель переключается константой `MODEL` в начале модуля.
"""
from __future__ import annotations

import json
import os
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx  # депенденси openai; ловим mid-stream обрывы (RemoteProtocolError)

# Langfuse drop-in: подменяет `openai` SDK так, чтобы каждый вызов
# `chat.completions.create()` автоматически создавал generation-span
# в Langfuse. Бэк-апит на обычный openai SDK, поэтому остальной код
# (типы, ошибки) не меняется.
#
# **Graceful degradation**: если пакет `langfuse` не установлен на
# окружении (например, production-image без обновлённых deps) —
# fallback на чистый `openai`, observability отключается, но
# pipeline работает. Это защищает прод от ImportError при rolling
# deploy, когда код деплоится раньше чем image пересобирается.
#
# Инициализация singleton'а Langfuse с PII-маской делается через
# init_langfuse() (см. langfuse_setup.py).
try:
    from langfuse.openai import openai
    _LANGFUSE_OPENAI = True
except ImportError:  # pragma: no cover
    import openai  # type: ignore[no-redef]
    _LANGFUSE_OPENAI = False

from src.shared.log_config import get_logger

from .base import Message
from .langfuse_setup import get_prompt_version, get_trace_ctx, init_langfuse
from .errors import (LLMAuthError, LLMBadRequestError, LLMError,
                     LLMRateLimitError, LLMServerError, LLMTimeoutError)

logger = get_logger(__name__)

# ==== Настройки модели — правь здесь ====
MODEL: str = "gpt-4o"
# ========================================


def _notify_quota_exhausted_safe(error_message: str) -> None:
    """Fire-and-forget уведомление админам об insufficient_quota OpenAI.

    Создаём asyncio task, чтобы не блокировать основной flow (мы всё
    равно raise дальше). Если notify-функция не доступна (импорт упал —
    например providers/llm используется из workers без app/web) —
    молча пропускаем.
    """
    try:
        import asyncio
        from src.app.web.services.llm_usage_tracker import (
            notify_openai_quota_exhausted,
        )
        # Создаём fire-and-forget task в текущем event loop
        try:
            asyncio.create_task(notify_openai_quota_exhausted(error_message))
        except RuntimeError:
            # Нет running loop (вызов из sync-кода) — пропускаем
            pass
    except Exception as e:
        logger.warning(f"[quota-alert] failed to schedule notify: {e}")


class OpenAIClient:
    """Async-клиент OpenAI поверх `openai.AsyncOpenAI`."""

    provider = "openai"

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        model: str = MODEL,
        timeout: float = 60.0,
        max_retries: Optional[int] = None,
    ) -> None:
        key = api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMAuthError(
                "OPENAI_API_KEY is not set",
                provider=self.provider,
            )
        kwargs: Dict[str, Any] = {"api_key": key, "timeout": timeout}
        if max_retries is not None:
            kwargs["max_retries"] = max_retries
        self._client = openai.AsyncOpenAI(**kwargs)
        self.model = model
        # Идемпотентная попытка поднять Langfuse — если env уже выставлены,
        # глобальный singleton с PII-маской зарегистрируется. Если нет —
        # langfuse.openai остаётся no-op'ом.
        init_langfuse()

    async def chat(
        self,
        messages: List[Message],
        *,
        system: Optional[str] = None,
        max_tokens: int = 16000,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> str:
        response = await self._create(
            messages=messages,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            name=name,
            metadata=metadata,
            session_id=session_id,
            user_id=user_id,
        )
        text = response.choices[0].message.content
        return text or ""

    async def chat_stream(
        self,
        messages: List[Message],
        *,
        system: Optional[str] = None,
        max_tokens: int = 16000,
        schema: Optional[Dict[str, Any]] = None,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Стримит chunks текста по мере генерации модели.

        Yields пары `(delta_text)` — incremental piece контента. После
        исчерпания stream'а внутри регистрируется usage по итоговой
        статистике (stream_options.include_usage).

        Если передана `schema` — включается structured output (JSON-Schema
        strict). Yielded chunks при этом — partial JSON (внутренний клиент
        обязан собирать буфер и парсить по мере готовности).
        """
        payload: List[Dict[str, str]] = []
        if system is not None:
            payload.append({"role": "system", "content": system})
        payload.extend({"role": m.role, "content": m.content} for m in messages)

        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": payload,
            "max_completion_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if schema is not None:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "response",
                    "schema": schema,
                    "strict": True,
                },
            }
        # Langfuse-аннотации (см. _create — те же поля, тот же merge с contextvar)
        # Langfuse-аннотации передаём в SDK ТОЛЬКО если drop-in активен
        # (чистый openai не примет `name`/`metadata` и упадёт TypeError).
        if _LANGFUSE_OPENAI:
            trace_ctx = get_trace_ctx()
            if name is not None:
                kwargs["name"] = name
            merged_metadata = dict(metadata) if metadata else {}
            for ctx_key in ("draft_id", "inn"):
                ctx_val = trace_ctx.get(ctx_key)
                if ctx_val is not None and ctx_key not in merged_metadata:
                    merged_metadata[ctx_key] = ctx_val
            effective_session_id = session_id or trace_ctx.get("session_id")
            if effective_session_id and "langfuse_session_id" not in merged_metadata:
                merged_metadata["langfuse_session_id"] = effective_session_id
            effective_user_id = user_id or trace_ctx.get("user_id")
            if effective_user_id and "langfuse_user_id" not in merged_metadata:
                merged_metadata["langfuse_user_id"] = effective_user_id
            # prompt_version — авто-подмешиваем из реестра PROMPT_VERSIONS.
            pv = get_prompt_version(name)
            if pv and "prompt_version" not in merged_metadata:
                merged_metadata["prompt_version"] = pv
            if merged_metadata:
                kwargs["metadata"] = merged_metadata

        try:
            stream = await self._client.chat.completions.create(**kwargs)
        except openai.AuthenticationError as e:
            raise LLMAuthError(str(e), provider=self.provider, status_code=401, cause=e)
        except openai.BadRequestError as e:
            raise LLMBadRequestError(str(e), provider=self.provider, status_code=400, cause=e)
        except openai.RateLimitError as e:
            if "insufficient_quota" in str(e).lower():
                _notify_quota_exhausted_safe(str(e))
            raise LLMRateLimitError(str(e), provider=self.provider, status_code=429, cause=e)
        except openai.APIStatusError as e:
            st = getattr(e, "status_code", None)
            if st and st >= 500:
                raise LLMServerError(str(e), provider=self.provider, status_code=st, cause=e)
            raise LLMError(str(e), provider=self.provider, status_code=st, cause=e)
        except (openai.APITimeoutError, openai.APIConnectionError) as e:
            raise LLMTimeoutError(str(e), provider=self.provider, cause=e)

        last_usage = None
        # Mid-stream обрыв (RemoteProtocolError/ReadError и пр.) раньше летел
        # СЫРЫМ мимо try-блока установки стрима — итерация была вне обработки.
        # Оборачиваем: обрыв соединения по ходу стрима → типизированный
        # retryable LLMTimeoutError (caller может ретрайнуть/фолбэкнуться).
        try:
            async for chunk in stream:
                # Финальный chunk содержит .usage (если stream_options.include_usage),
                # обычно с пустым choices. Пропускаем delta-yield для него.
                if getattr(chunk, "usage", None) is not None:
                    last_usage = chunk.usage
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                text = getattr(delta, "content", None) or ""
                if text:
                    yield text
        except (openai.APITimeoutError, openai.APIConnectionError) as e:
            raise LLMTimeoutError(str(e), provider=self.provider, cause=e)
        except httpx.HTTPError as e:
            raise LLMTimeoutError(
                f"stream interrupted: {type(e).__name__}: {e}",
                provider=self.provider, cause=e,
            )

        # Регистрируем usage в trackere после завершения stream'а.
        if last_usage is not None:
            try:
                from src.app.web.services.llm_usage_tracker import record_openai_response

                # Подделываем response-shape: трекеру важно response.usage с
                # полями prompt_tokens / completion_tokens.
                class _FakeRespForUsage:
                    pass
                fake = _FakeRespForUsage()
                fake.usage = last_usage  # type: ignore[attr-defined]
                record_openai_response(self.model, fake)
            except Exception:
                pass

    async def chat_json(
        self,
        messages: List[Message],
        *,
        schema: Dict[str, Any],
        system: Optional[str] = None,
        max_tokens: int = 16000,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        response = await self._create(
            messages=messages,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            name=name,
            metadata=metadata,
            session_id=session_id,
            user_id=user_id,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "response",
                    "schema": schema,
                    "strict": True,
                },
            },
        )
        text = response.choices[0].message.content
        if not text:
            raise LLMError(
                "OpenAI returned empty content for structured output",
                provider=self.provider,
            )
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            # Обрезанный/битый JSON (обычно max_tokens мал) — не роняем 500, отдаём LLMError.
            raise LLMError(
                f"OpenAI вернул неполный JSON (увеличь max_tokens): {exc}",
                provider=self.provider,
            ) from exc

    async def _create(
        self,
        *,
        messages: List[Message],
        system: Optional[str],
        max_tokens: int,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        response_format: Optional[Dict[str, Any]] = None,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Any:
        payload: List[Dict[str, str]] = []
        if system is not None:
            payload.append({"role": "system", "content": system})
        payload.extend({"role": m.role, "content": m.content} for m in messages)

        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": payload,
            "max_completion_tokens": max_tokens,
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        if top_p is not None:
            kwargs["top_p"] = top_p
        if response_format is not None:
            kwargs["response_format"] = response_format
        # Langfuse-аннотации: drop-in `langfuse.openai` понимает `name` как
        # top-level kwarg + `metadata` dict (где session/user идут как
        # langfuse_session_id / langfuse_user_id). См.
        # https://langfuse.com/docs/integrations/openai/python/get-started
        #
        # Если явные name/metadata/session_id/user_id не переданы — берём
        # значения из contextvar (langfuse_trace, ставится на границе API
        # эндпоинта).
        trace_ctx = get_trace_ctx()
        if name is not None:
            kwargs["name"] = name
        merged_metadata = dict(metadata) if metadata else {}
        # Из contextvar добавляем поля, которых ещё нет в metadata
        for ctx_key in ("draft_id", "inn"):
            ctx_val = trace_ctx.get(ctx_key)
            if ctx_val is not None and ctx_key not in merged_metadata:
                merged_metadata[ctx_key] = ctx_val
        # session/user: явный аргумент > metadata > contextvar
        effective_session_id = session_id or trace_ctx.get("session_id")
        if effective_session_id and "langfuse_session_id" not in merged_metadata:
            merged_metadata["langfuse_session_id"] = effective_session_id
        effective_user_id = user_id or trace_ctx.get("user_id")
        if effective_user_id and "langfuse_user_id" not in merged_metadata:
            merged_metadata["langfuse_user_id"] = effective_user_id
        # prompt_version — авто-подмешиваем из реестра PROMPT_VERSIONS.
        # При правке промпта обязательно бампать ключ в registry.
        pv = get_prompt_version(name)
        if pv and "prompt_version" not in merged_metadata:
            merged_metadata["prompt_version"] = pv
        if merged_metadata:
            kwargs["metadata"] = merged_metadata

        try:
            response = await self._client.chat.completions.create(**kwargs)
        except openai.AuthenticationError as e:
            raise LLMAuthError(str(e), provider=self.provider, status_code=401, cause=e)
        except openai.BadRequestError as e:
            raise LLMBadRequestError(
                str(e), provider=self.provider, status_code=400, cause=e
            )
        except openai.RateLimitError as e:
            retry_after_raw = (
                e.response.headers.get("retry-after") if getattr(e, "response", None) else None
            )
            try:
                retry_after = float(retry_after_raw) if retry_after_raw else None
            except (TypeError, ValueError):
                retry_after = None
            # Особый кейс: insufficient_quota — это не временный rate limit,
            # а исчерпание баланса/квоты OpenAI. Шлём алерт админам.
            if "insufficient_quota" in str(e).lower():
                _notify_quota_exhausted_safe(str(e))
            raise LLMRateLimitError(
                str(e),
                provider=self.provider,
                status_code=429,
                retry_after=retry_after,
                cause=e,
            )
        except openai.APIStatusError as e:
            status = getattr(e, "status_code", None)
            if status and status >= 500:
                raise LLMServerError(
                    str(e), provider=self.provider, status_code=status, cause=e
                )
            raise LLMError(str(e), provider=self.provider, status_code=status, cause=e)
        except openai.APITimeoutError as e:
            raise LLMTimeoutError(str(e), provider=self.provider, cause=e)
        except openai.APIConnectionError as e:
            raise LLMTimeoutError(str(e), provider=self.provider, cause=e)

        # Учёт расхода токенов: импорт лениво, чтобы providers/llm не зависел
        # от слоя app/web (используется и из workers, где трекинг не нужен).
        try:
            from src.app.web.services.llm_usage_tracker import record_openai_response
            record_openai_response(self.model, response)
        except Exception:
            pass

        return response
