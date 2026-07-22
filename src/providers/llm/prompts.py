"""Загрузчики ресурсов из `prompts/` — system-промпты (.md) и таксономии (.yaml).

Все файлы читаются один раз при импорте потребителя (через модульный const),
новый контент подхватывается при рестарте воркера.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml

_PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_prompt(name: str) -> str:
    """Возвращает содержимое файла `prompts/<name>` (UTF-8), без trailing \\n.

    Пример:
        SYSTEM_PROMPT = load_prompt("counterparty_analyze_system.md")
    """
    path = _PROMPTS_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return path.read_text(encoding="utf-8").rstrip("\n")


def load_yaml(name: str) -> Dict[str, Any]:
    """Возвращает разобранный YAML из `prompts/<name>`.

    Пример:
        CATEGORIES = load_yaml("counterparty_categories.yaml")
    """
    path = _PROMPTS_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"YAML file not found: {path}")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
