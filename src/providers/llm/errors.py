"""Нормализованные ошибки LLM-клиентов.

Позволяют бизнес-логике ловить `LLMError` и её подклассы независимо
от провайдера (Anthropic / OpenAI).
"""
from __future__ import annotations

from typing import Optional


class LLMError(Exception):
    """Базовая ошибка LLM-клиента."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        status_code: Optional[int] = None,
        cause: Optional[BaseException] = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.cause = cause


class LLMAuthError(LLMError):
    """401 / неверный API-ключ."""


class LLMBadRequestError(LLMError):
    """400 / невалидный запрос (схема, параметры, контекст)."""


class LLMRateLimitError(LLMError):
    """429 / исчерпан лимит запросов."""

    def __init__(self, *args, retry_after: Optional[float] = None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.retry_after = retry_after


class LLMServerError(LLMError):
    """5xx / временные проблемы на стороне провайдера."""


class LLMTimeoutError(LLMError):
    """Сетевой тайм-аут или обрыв соединения."""
