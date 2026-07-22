"""Офлайн-тесты пакета content_extractor (без сети/браузера/LLM)."""
from __future__ import annotations

import asyncio
import tempfile

from src.shared.content_extractor import ContentExtractor, RecipeStore, SeenStore, SiteRecipe

ARTICLE_HTML = """
<html><head><title>Заголовок теста</title></head><body>
<nav><a href="/menu">меню</a></nav>
<article>
<h1>Ставка повышена до 18%</h1>
<p>Банк России сегодня принял решение повысить ключевую ставку до восемнадцати
процентов годовых. Это первое повышение за последние несколько месяцев и оно
отражает ускорение инфляционных процессов в экономике страны.</p>
<p>Регулятор отметил, что дальнейшие решения будут зависеть от динамики цен и
инфляционных ожиданий населения и бизнеса в предстоящие месяцы.</p>
</article></body></html>
"""


def test_extract_from_html():
    ext = ContentExtractor(min_chars=100)
    art = ext.extract_from_html("https://x/1", ARTICLE_HTML)
    assert art.ok is True
    assert "ставку" in art.text.lower()
    assert art.method == "trafilatura"
    assert art.chars > 100


def test_apply_recipe_filters_article_links():
    recipe = SiteRecipe(domain="x.ru", url_pattern=r"/n\d+")
    hrefs = ["https://x.ru/menu", "https://x.ru/n102", "https://x.ru/about", "https://x.ru/n999"]
    got = ContentExtractor._apply(recipe, hrefs, limit=10)
    assert got == ["https://x.ru/n102", "https://x.ru/n999"]


def test_apply_bad_regex_safe():
    recipe = SiteRecipe(domain="x.ru", url_pattern=r"[unclosed")
    assert ContentExtractor._apply(recipe, ["https://x.ru/n1"], limit=5) == []


def test_recipe_store_roundtrip():
    path = tempfile.mktemp(suffix=".json")
    store = RecipeStore(path)
    store.put(SiteRecipe(domain="moex.com", url_pattern=r"/n\d+", min_tier=2, user_agent="UA/1.0", source="llm"))
    reloaded = RecipeStore(path)  # читаем с диска заново
    rec = reloaded.get("moex.com")
    assert rec is not None
    assert rec.url_pattern == r"/n\d+"
    assert rec.min_tier == 2
    assert rec.user_agent == "UA/1.0"


def test_derive_pattern_from_selected_urls():
    # IMF-подобные ссылки: постоянный префикс + дата + слаг
    urls = [
        "https://www.imf.org/en/News/Articles/2026/01/15/pr-alpha",
        "https://www.imf.org/en/News/Articles/2026/02/03/pr-beta-gamma",
        "https://www.imf.org/en/News/Articles/2025/12/20/statement-x",
    ]
    pat = ContentExtractor._derive_pattern(urls)
    import re
    rx = re.compile(pat)
    assert all(rx.search(u) for u in urls)               # ловит выбранные
    assert not rx.search("https://www.imf.org/en/about")  # не ловит разделы


def test_derive_pattern_moex_style():
    urls = ["https://www.moex.com/n102335", "https://www.moex.com/n102300"]
    import re
    rx = re.compile(ContentExtractor._derive_pattern(urls))
    assert rx.search("https://www.moex.com/n102999")
    assert not rx.search("https://www.moex.com/ipo")


def test_discover_empty_without_recipe_or_llm():
    # без рецепта и без LLM discover не выдумывает ссылки
    async def run():
        ext = ContentExtractor()
        ext._static = lambda u: ARTICLE_HTML  # type: ignore[assignment]
        return await ext.discover("https://x/news")
    assert asyncio.run(run()) == []


def test_seen_store_returns_only_new():
    path = tempfile.mktemp(suffix=".json")
    seen = SeenStore(path)
    assert seen.is_new("https://x/a") is True
    seen.add_many(["https://x/a", "https://x/b"])
    assert seen.is_new("https://x/a") is False
    assert seen.is_new("https://x/c") is True
    # переживает перезагрузку с диска
    assert SeenStore(path).is_new("https://x/b") is False


def test_self_heal_relearns_stale_recipe():
    # кэширован СЛОМАННЫЙ рецепт (ловит 0); на богатой странице должен переучиться
    filler = "<p>" + ("наполнение " * 800) + "</p>"  # реалистичный размер (>5КБ)
    LISTING = "<html><body>" + filler + "".join(
        f'<a href="https://s.ru/news/{i}">n{i}</a>' for i in range(20)
    ) + '<a href="https://s.ru/about">about</a></body></html>'

    async def run():
        store = RecipeStore(tempfile.mktemp(suffix=".json"))
        store.put(SiteRecipe(domain="s.ru", url_pattern=r"/OBSOLETE\d+"))  # сломанный

        async def select(site, hrefs):
            return [h for h in hrefs if "/news/" in h]  # «LLM» выбирает статьи

        ext = ContentExtractor(store=store, llm_link_select=select)
        ext._static = lambda u: LISTING  # type: ignore[assignment]
        links = await ext.discover("https://s.ru/news")
        return links, store.get("s.ru")

    links, rec = asyncio.run(run())
    assert len(links) >= 10                       # переучился и нашёл статьи
    assert "OBSOLETE" not in rec.url_pattern      # старый паттерн заменён
    assert all("/news/" in u for u in links)
