"""Общий интерфейс LLM-клиентов.

`LLMClient` — Protocol с двумя методами:
- `chat(messages, *, system=None) -> str` — обычный текстовый ответ.
- `chat_json(messages, *, schema, system=None) -> dict` — ответ по JSON-Schema.

Провайдер-специфические реализации (`AnthropicClient`, `OpenAIClient`)
сводят детали к этому интерфейсу, чтобы бизнес-логику подбора контрагентов
можно было писать в нейтральном виде.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Literal, Protocol, runtime_checkable


Role = Literal["user", "assistant"]


@dataclass(frozen=True)
class Message:
    """Один ход диалога. Роль системной инструкции передаётся отдельно — через `system`."""
    role: Role
    content: str


@runtime_checkable
class LLMClient(Protocol):
    """Единый интерфейс для Claude/OpenAI/чего угодно ещё.

    Реализации гарантируют:
    - async-методы (не блокируют event loop)
    - нормализованные ошибки из `src.providers.llm.errors` (подклассы `LLMError`)
    - отсутствие состояния между вызовами (каждый запрос независим)
    """

    provider: str
    model: str

    async def chat(
        self,
        messages: List[Message],
        *,
        system: str | None = None,
        max_tokens: int = 16000,
    ) -> str:
        """Вернуть текстовый ответ модели."""
        ...

    async def chat_json(
        self,
        messages: List[Message],
        *,
        schema: Dict[str, Any],
        system: str | None = None,
        max_tokens: int = 16000,
    ) -> Dict[str, Any]:
        """Вернуть JSON-объект, валидный относительно переданной JSON-Schema."""
        ...
