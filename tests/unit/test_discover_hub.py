"""Юнит-тест двухуровневого обхода: хаб → разделы → статьи (без сети).

Статик-фетч подменяется картой url→HTML (стиль DI пакета content_extractor).
"""
from __future__ import annotations

from src.shared.content_extractor import ContentExtractor

HUB = "https://blogs.example.org/en/blogs"
SECTION_PAT = r"blogs\.example\.org/en/(?!blogs|home|search)[^/#?]+/?$"
ARTICLE_PAT = r"blogs\.example\.org/en/[^/#?]+/[^/#?]+/?$"

PAGES = {
    HUB: """
        <a href="/en/blogs">Blogs</a>          <!-- сам хаб — не раздел -->
        <a href="/en/home">Home</a>            <!-- служебное — отфильтровать -->
        <a href="/en/search">Search</a>        <!-- служебное — отфильтровать -->
        <a href="/en/finance">Finance</a>      <!-- раздел -->
        <a href="/en/trade">Trade</a>          <!-- раздел -->
    """,
    "https://blogs.example.org/en/finance": """
        <a href="/en/finance/why-loans-matter">A</a>
        <a href="/en/finance/ai-in-banking">B</a>
        <a href="/en/finance">back to section</a>   <!-- не статья (один сегмент) -->
    """,
    "https://blogs.example.org/en/trade": """
        <a href="/en/trade/supply-chains">C</a>
        <a href="/en/finance/why-loans-matter">A dup</a>  <!-- дубль из другого раздела -->
    """,
}


def _extractor_with_pages() -> ContentExtractor:
    ext = ContentExtractor()
    ext._static = lambda url: PAGES.get(url.rstrip("/"), PAGES.get(url, ""))  # type: ignore[method-assign]
    return ext


async def test_discover_hub_collects_articles_across_sections():
    ext = _extractor_with_pages()
    urls = await ext.discover_hub(HUB, section_pattern=SECTION_PAT, article_pattern=ARTICLE_PAT)
    # обошёл оба раздела, собрал статьи, дубль схлопнут, служебные разделы не в счёт
    assert set(urls) == {
        "https://blogs.example.org/en/finance/why-loans-matter",
        "https://blogs.example.org/en/finance/ai-in-banking",
        "https://blogs.example.org/en/trade/supply-chains",
    }
    assert len(urls) == len(set(urls))  # без дублей


async def test_discover_hub_respects_limit():
    ext = _extractor_with_pages()
    urls = await ext.discover_hub(HUB, section_pattern=SECTION_PAT, article_pattern=ARTICLE_PAT, limit=2)
    assert len(urls) == 2
