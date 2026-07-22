"""content_extractor — переиспользуемый экстрактор контента со страниц сайтов.

Гибрид «LLM учит один раз → дальше дёшево»:
- discovery ссылок на статьи с listing-страницы: первый заход по домену LLM
  выводит URL-паттерн (рецепт), он кэшируется и дальше применяется детерминированно;
- extraction тела статьи: универсально через trafilatura, с LLM-fallback, если
  trafilatura вернула огрызок.

Пакет НЕ зависит от конкретного LLM — коллбэки (`llm_link_recipe`, `llm_article`)
инжектируются. Зависимости: trafilatura (+ certifi опционально). Портируется в
любой Python-проект целиком.
"""
from __future__ import annotations

from .core import ContentExtractor
from .models import ExtractedArticle, SiteRecipe
from .store import RecipeStore, SeenStore

# Фетчеры-тиры импортируются мягко (тяжёлые опциональные зависимости).
try:
    from .playwright_fetch import PlaywrightFetcher
except ImportError:  # pragma: no cover
    PlaywrightFetcher = None  # type: ignore[assignment,misc]

try:
    from .camoufox_fetch import CamoufoxFetcher
except ImportError:  # pragma: no cover
    CamoufoxFetcher = None  # type: ignore[assignment,misc]

__all__ = [
    "ContentExtractor", "ExtractedArticle", "SiteRecipe", "RecipeStore", "SeenStore",
    "PlaywrightFetcher", "CamoufoxFetcher",
]
