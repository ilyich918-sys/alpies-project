"""LLM-клиенты: единый интерфейс поверх Anthropic Claude и OpenAI.

Использование:
    from src.providers.llm import AnthropicClient, OpenAIClient, Message

    client = AnthropicClient()
    text = await client.chat([Message(role="user", content="Привет")])

Модели переключаются константами в начале соответствующего модуля
(`anthropic_client.py` / `openai_client.py`).
"""
from __future__ import annotations

from .base import LLMClient, Message
from .errors import (LLMAuthError, LLMBadRequestError, LLMError,
                     LLMRateLimitError, LLMServerError, LLMTimeoutError)
from .prompts import load_prompt, load_yaml

# Клиенты импортируются мягко: нужен только тот SDK, что реально установлен
# (anthropic / openai). Отсутствующий пакет не ломает импорт остального.
try:
    from .anthropic_client import AnthropicClient
except ImportError:  # pragma: no cover
    AnthropicClient = None  # type: ignore[assignment,misc]

try:
    from .openai_client import OpenAIClient
except ImportError:  # pragma: no cover
    OpenAIClient = None  # type: ignore[assignment,misc]

__all__ = [
    "AnthropicClient",
    "OpenAIClient",
    "LLMClient",
    "Message",
    "LLMError",
    "LLMAuthError",
    "LLMBadRequestError",
    "LLMRateLimitError",
    "LLMServerError",
    "LLMTimeoutError",
    "load_prompt",
    "load_yaml",
]
