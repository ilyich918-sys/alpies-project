"""Клиент Anthropic Claude API.

Модель переключается константой `MODEL` в начале модуля. Для списка
актуальных ID см. https://docs.claude.com/en/about-claude/models.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import anthropic

# Langfuse: у Anthropic нет drop-in (как `langfuse.openai`), поэтому каждый
# вызов оборачиваем ВРУЧНУЮ в generation-span через `start_as_current_observation`.
# Это даёт паритет с OpenAIClient: трейс + PII-маска (через глобальный mask,
# поднятый в init_langfuse) + usage + версия промпта + trace-контекст.
#
# **Graceful degradation**: если пакет `langfuse` не установлен — спан не
# создаётся, вызов идёт напрямую. Observability отключается, pipeline жив.
import importlib.util

_LANGFUSE = importlib.util.find_spec("langfuse") is not None

from src.shared.log_config import get_logger

from .base import Message
from .langfuse_setup import get_prompt_version, get_trace_ctx, init_langfuse
from .errors import (LLMAuthError, LLMBadRequestError, LLMError,
                     LLMRateLimitError, LLMServerError, LLMTimeoutError)

logger = get_logger(__name__)

# ==== Настройки модели — правь здесь ====
MODEL: str = "claude-opus-4-7"
# ========================================


class AnthropicClient:
    """Async-клиент Claude API поверх `anthropic.AsyncAnthropic`."""

    provider = "anthropic"

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        model: str = MODEL,
        timeout: float = 60.0,
    ) -> None:
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMAuthError(
                "ANTHROPIC_API_KEY is not set",
                provider=self.provider,
            )
        self._client = anthropic.AsyncAnthropic(api_key=key, timeout=timeout)
        self.model = model
        # Паритет с OpenAIClient: лениво поднимаем глобальный Langfuse с PII-маской.
        # Если env не выставлены — no-op, спан в _create не создаётся.
        init_langfuse()

    async def chat(
        self,
        messages: List[Message],
        *,
        system: Optional[str] = None,
        max_tokens: int = 16000,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> str:
        response = await self._create(
            messages=messages, system=system, max_tokens=max_tokens,
            name=name, metadata=metadata, session_id=session_id, user_id=user_id,
        )
        for block in response.content:
            if block.type == "text":
                return block.text
        return ""

    async def chat_json(
        self,
        messages: List[Message],
        *,
        schema: Dict[str, Any],
        system: Optional[str] = None,
        max_tokens: int = 16000,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        response = await self._create(
            messages=messages,
            system=system,
            max_tokens=max_tokens,
            name=name,
            metadata=metadata,
            session_id=session_id,
            user_id=user_id,
            output_config={
                "format": {
                    "type": "json_schema",
                    "schema": schema,
                }
            },
        )
        for block in response.content:
            if block.type == "text":
                return json.loads(block.text)
        raise LLMError(
            "Claude returned no text block for structured output",
            provider=self.provider,
        )

    def _build_trace_metadata(
        self,
        *,
        name: Optional[str],
        metadata: Optional[Dict[str, Any]],
        session_id: Optional[str],
        user_id: Optional[str],
    ) -> Dict[str, Any]:
        """Собирает metadata для generation-спана: явные аргументы > contextvar.

        Зеркалит логику OpenAIClient._create (draft_id/inn/session/user/
        prompt_version), чтобы трейсы Anthropic фильтровались так же.
        """
        trace_ctx = get_trace_ctx()
        merged: Dict[str, Any] = dict(metadata) if metadata else {}
        for ctx_key in ("draft_id", "inn"):
            ctx_val = trace_ctx.get(ctx_key)
            if ctx_val is not None and ctx_key not in merged:
                merged[ctx_key] = ctx_val
        effective_session_id = session_id or trace_ctx.get("session_id")
        if effective_session_id:
            merged.setdefault("session_id", effective_session_id)
        effective_user_id = user_id or trace_ctx.get("user_id")
        if effective_user_id:
            merged.setdefault("user_id", effective_user_id)
        pv = get_prompt_version(name)
        if pv:
            merged.setdefault("prompt_version", pv)
        return merged

    async def _create(
        self,
        *,
        messages: List[Message],
        system: Optional[str],
        max_tokens: int,
        output_config: Optional[Dict[str, Any]] = None,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Any:
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        if system is not None:
            kwargs["system"] = system
        if output_config is not None:
            kwargs["output_config"] = output_config

        # Без Langfuse (пакет не стоит / env не выставлены) — прямой вызов.
        if not (_LANGFUSE and init_langfuse()):
            return await self._invoke(kwargs)

        merged_metadata = self._build_trace_metadata(
            name=name, metadata=metadata, session_id=session_id, user_id=user_id,
        )
        # input для трейса: system + messages (PII маскируется глобальным mask).
        trace_input: Dict[str, Any] = {"messages": kwargs["messages"]}
        if system is not None:
            trace_input["system"] = system

        from langfuse import get_client  # локально: имя связано только при наличии пакета

        client = get_client()
        with client.start_as_current_observation(
            name=name or "anthropic.messages.create",
            as_type="generation",
            model=self.model,
            input=trace_input,
            metadata=merged_metadata or None,
            model_parameters={"max_tokens": max_tokens},
        ) as gen:
            response = await self._invoke(kwargs)
            output_text = ""
            for block in response.content:
                if getattr(block, "type", None) == "text":
                    output_text = block.text
                    break
            usage = getattr(response, "usage", None)
            usage_details = None
            if usage is not None:
                usage_details = {
                    "input": getattr(usage, "input_tokens", 0) or 0,
                    "output": getattr(usage, "output_tokens", 0) or 0,
                }
            gen.update(output=output_text, usage_details=usage_details)
        return response

    async def _invoke(self, kwargs: Dict[str, Any]) -> Any:
        """Сырой вызов SDK с типизацией ошибок. Вызывается внутри generation-спана."""
        try:
            return await self._client.messages.create(**kwargs)
        except anthropic.AuthenticationError as e:
            raise LLMAuthError(str(e), provider=self.provider, status_code=401, cause=e)
        except anthropic.BadRequestError as e:
            raise LLMBadRequestError(
                str(e), provider=self.provider, status_code=400, cause=e
            )
        except anthropic.RateLimitError as e:
            retry_after_raw = e.response.headers.get("retry-after") if e.response else None
            retry_after: Optional[float]
            try:
                retry_after = float(retry_after_raw) if retry_after_raw else None
            except (TypeError, ValueError):
                retry_after = None
            raise LLMRateLimitError(
                str(e),
                provider=self.provider,
                status_code=429,
                retry_after=retry_after,
                cause=e,
            )
        except anthropic.APIStatusError as e:
            status = getattr(e, "status_code", None)
            if status and status >= 500:
                raise LLMServerError(
                    str(e), provider=self.provider, status_code=status, cause=e
                )
            raise LLMError(str(e), provider=self.provider, status_code=status, cause=e)
        except anthropic.APIConnectionError as e:
            raise LLMTimeoutError(str(e), provider=self.provider, cause=e)
