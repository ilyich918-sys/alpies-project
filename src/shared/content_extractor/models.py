"""Модели пакета (dataclasses — без внешних зависимостей, максимальная портируемость)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ExtractedArticle:
    """Результат извлечения тела статьи."""

    url: str
    title: str = ""
    text: str = ""
    date: str = ""
    method: str = ""   # trafilatura | llm | trafilatura+llm
    chars: int = 0
    ok: bool = False
    error: str = ""


@dataclass
class SiteRecipe:
    """Кэшируемый «рецепт» сайта: как находить ссылки на статьи в списке.

    url_pattern — regex, которым фильтруются href'ы listing-страницы. Выводится
    LLM на первом заходе по домену, потом применяется детерминированно.
    """

    domain: str
    url_pattern: str = ""
    listing_url: str = ""
    source: str = ""      # llm | manual
    verified: bool = False
    # Тело статьи лежит в PDF (HTML — пустой каркас): брать PDF-ссылку со страницы,
    # даже если trafilatura вытащила из HTML немного текста (дата/навигация).
    prefer_pdf: bool = False
    # Эскалация: минимальный рабочий тир фетча для домена.
    #   0 = static, 1 = Playwright, 2 = camoufox (anti-detect), 3 = unblocker.
    # Ставится автоматически (нашли самый дешёвый рабочий → дальше сразу на нём).
    min_tier: int = 0
    # Per-domain оверрайд User-Agent (напр. SEC требует declared UA с контактом).
    user_agent: str = ""
    samples: list[str] = field(default_factory=list)  # примеры найденных ссылок
