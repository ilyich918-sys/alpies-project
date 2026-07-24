"""ContentExtractor — эскалация тиров фетча + извлечение (trafilatura + LLM).

Тиры фетча (индекс = тир):
  0 = static (stdlib)   1 = Playwright   2 = camoufox (anti-detect)   3 = unblocker
Эскалация: начинаем с min_tier домена; если результат «пустой/заблокирован» —
поднимаемся на тир выше. Нашли рабочий → запоминаем min_tier (дальше сразу на нём).

Всё инжектируется: render-тиры (Playwright/camoufox/unblocker), LLM-коллбэки, стор.
Без них — чистый static + trafilatura.
"""
from __future__ import annotations

import asyncio
import inspect
import json
import re
from typing import Awaitable, Callable, Optional, Union
from urllib.parse import urljoin, urlparse

import trafilatura

from ._fetch import USER_AGENT, fetch_bytes, fetch_html
from .models import ExtractedArticle, SiteRecipe
from .pdf import extract_pdf_text, find_pdf_link, is_pdf_url, pdf_title
from .store import RecipeStore, SeenStore

# LLM ВЫБИРАЕТ ссылки-статьи из списка (возвращает подмножество hrefs).
# regex выводим сами — это надёжнее, чем просить у LLM готовый regex.
LinkSelectFn = Callable[[str, list[str]], Awaitable[list]]
ArticleFn = Callable[[str, str], Awaitable[dict]]
FetchFn = Callable[[str], Union[str, Awaitable[str]]]

_HREF_RE = re.compile(r'href=["\']([^"\']+)["\']')
_CHALLENGE = ["just a moment", "checking your browser", "challenge-platform",
              "attention required", "access denied", "are you a robot",
              "captcha-delivery", "datadome", "px-captcha", "enable javascript and cookies"]
# Ключевые слова в пути ссылки, указывающие на страницу-ленту новостей.
_LISTING_KW = ("news", "press", "media", "novosti", "новости", "press-center",
               "press_center", "pressroom", "newsroom", "press-release",
               "pressreleases", "press-releases", "lenta", "smi")


def _domain(url: str) -> str:
    return urlparse(url).netloc.lower()


def looks_blocked(html: str) -> bool:
    """Похоже ли на антибот-заглушку (challenge/крошечная страница)."""
    if not html or len(html) < 5000:
        return True
    low = html.lower()
    return any(c in low for c in _CHALLENGE) and len(html) < 80000


class ContentExtractor:
    def __init__(
        self,
        *,
        store: Optional[RecipeStore] = None,
        seen_store: Optional[SeenStore] = None,
        render_tiers: Optional[list[FetchFn]] = None,  # тир 1..N (0 = static built-in)
        llm_link_select: Optional[LinkSelectFn] = None,
        llm_article: Optional[ArticleFn] = None,
        insecure_ssl: bool = False,
        min_chars: int = 200,
        llm_html_limit: int = 12000,
        stale_min_hrefs: int = 15,   # рецепт «сломан», если поймал 0 при ≥ этого числа ссылок
        pdf_enabled: bool = True,        # дочитывать тело из PDF (Минэк/IMF/LBMA)
        pdf_max_bytes: int = 25_000_000,
    ):
        self.store = store
        self.seen_store = seen_store
        self.render_tiers = render_tiers or []
        self.llm_link_select = llm_link_select
        self.llm_article = llm_article
        self.stale_min_hrefs = stale_min_hrefs
        self.insecure_ssl = insecure_ssl
        self.min_chars = min_chars
        self.llm_html_limit = llm_html_limit
        self.pdf_enabled = pdf_enabled
        self.pdf_max_bytes = pdf_max_bytes

    @property
    def max_tier(self) -> int:
        return len(self.render_tiers)

    # --- Фетч по тирам + память min_tier ----------------------------------

    def _recipe(self, domain: str) -> Optional[SiteRecipe]:
        return self.store.get(domain) if self.store else None

    def _min_tier(self, domain: str) -> int:
        r = self._recipe(domain)
        return max(0, min(r.min_tier, self.max_tier)) if r else 0

    def _remember_tier(self, domain: str, tier: int) -> None:
        if not self.store:
            return
        r = self.store.get(domain) or SiteRecipe(domain=domain)
        if tier > r.min_tier:
            r.min_tier = tier
            self.store.put(r)

    def _static(self, url: str) -> str:
        ua = USER_AGENT
        r = self._recipe(_domain(url))
        if r and r.user_agent:
            ua = r.user_agent
        return fetch_html(url, insecure_ssl=self.insecure_ssl, user_agent=ua)

    async def _fetch_tier(self, tier: int, url: str) -> str:
        if tier <= 0:
            # Статический fetch — синхронный (urllib), выносим в поток, чтобы не блокировать loop.
            return await asyncio.to_thread(self._static, url)
        res = self.render_tiers[tier - 1](url)
        return await res if inspect.isawaitable(res) else res

    # --- Извлечение тела статьи -------------------------------------------

    def extract_from_html(self, url: str, html: str) -> ExtractedArticle:
        """Чистая функция: HTML → статья (trafilatura, без сети и LLM)."""
        raw = trafilatura.extract(html, output_format="json", with_metadata=True)
        data = json.loads(raw) if raw else {}
        text = data.get("text") or ""
        return ExtractedArticle(
            url=url, title=data.get("title") or "", text=text, date=data.get("date") or "",
            method="trafilatura", chars=len(text), ok=len(text) >= self.min_chars,
        )

    async def _llm_fallback(self, url: str, html: str, art: ExtractedArticle) -> ExtractedArticle:
        if art.ok or not self.llm_article or not html:
            return art
        try:
            res = await self.llm_article(url, html[: self.llm_html_limit])
            text = (res.get("text") or "").strip()
            if len(text) > len(art.text):
                return ExtractedArticle(
                    url=url, title=res.get("title") or art.title, text=text,
                    date=res.get("date") or art.date, method="llm",
                    chars=len(text), ok=len(text) >= self.min_chars,
                )
        except Exception as exc:  # noqa: BLE001
            art.error = f"llm: {exc}"
        return art

    async def _extract_pdf(self, pdf_url: str, *, source_url: Optional[str] = None) -> ExtractedArticle:
        """Скачать PDF и извлечь текст → тело статьи (source_url — исходная HTML-страница)."""
        out_url = source_url or pdf_url
        ua = USER_AGENT
        r = self._recipe(_domain(pdf_url))
        if r and r.user_agent:
            ua = r.user_agent
        try:
            data = await asyncio.to_thread(
                fetch_bytes, pdf_url,
                insecure_ssl=self.insecure_ssl, user_agent=ua, max_bytes=self.pdf_max_bytes,
            )
            text = await asyncio.to_thread(extract_pdf_text, data)
            title = await asyncio.to_thread(pdf_title, data)
        except Exception as exc:  # noqa: BLE001
            return ExtractedArticle(url=out_url, method="pdf-error", error=f"pdf: {exc}")
        return ExtractedArticle(
            url=out_url, title=title, text=text, method="pdf",
            chars=len(text), ok=len(text) >= self.min_chars,
        )

    async def extract_article(
        self, url: str, *, html: Optional[str] = None,
        use_llm_fallback: bool = True, min_tier: Optional[int] = None,
    ) -> ExtractedArticle:
        """Эскалация: static → render → anti-detect → PDF-дочитка → LLM-fallback.

        min_tier — с какого тира начинать (напр. 1, чтобы сразу браузер, минуя статику).
        """
        domain = _domain(url)
        recipe = self._recipe(domain)
        prefer_pdf = bool(self.pdf_enabled and recipe and recipe.prefer_pdf)

        if html is not None:
            art = await asyncio.to_thread(self.extract_from_html, url, html)
            if self.pdf_enabled and (prefer_pdf or not art.ok):  # тело в PDF или HTML тонкий
                pdf_url = find_pdf_link(url, html)
                if pdf_url:
                    pdf_art = await self._extract_pdf(pdf_url, source_url=url)
                    if pdf_art.ok:
                        if not pdf_art.title and art.title:  # заголовок из HTML, если в PDF нет
                            pdf_art.title = art.title
                        return pdf_art
            return await self._llm_fallback(url, html, art) if use_llm_fallback else art

        # URL ведёт прямо на PDF (IMF/LBMA-отчёты) → сразу PDF-путь, минуя тиры/trafilatura.
        if self.pdf_enabled and is_pdf_url(url):
            return await self._extract_pdf(url)

        start = self._min_tier(domain) if min_tier is None else max(min_tier, self._min_tier(domain))
        best = ExtractedArticle(url=url, method="blocked")
        best_html = ""
        for tier in range(start, self.max_tier + 1):
            try:
                h = await self._fetch_tier(tier, url)
            except Exception as exc:  # noqa: BLE001
                best.error = f"tier{tier}: {exc}"
                continue
            art = await asyncio.to_thread(self.extract_from_html, url, h)  # trafilatura CPU → поток
            if tier > 0:
                art.method = f"trafilatura@tier{tier}"
            if art.ok:
                self._remember_tier(domain, tier)
                if not prefer_pdf:
                    return art
                best, best_html = art, h  # тело возьмём из PDF, HTML — запасной вариант
                break
            if not looks_blocked(h):     # достучались, но текста мало — кандидат на PDF/LLM
                best, best_html = art, h
            # иначе заблокировано → поднимаемся тиром выше

        # HTML-каркас (Минэк-подобные) или тонкое тело → ищем PDF-ссылку на странице.
        if self.pdf_enabled and best_html and (prefer_pdf or not best.ok):
            pdf_url = find_pdf_link(url, best_html)
            if pdf_url:
                pdf_art = await self._extract_pdf(pdf_url, source_url=url)
                if pdf_art.ok:
                    if not pdf_art.title and best.title:  # заголовок из HTML, если в PDF нет
                        pdf_art.title = best.title
                    return pdf_art

        if use_llm_fallback:
            return await self._llm_fallback(url, best_html, best)
        return best

    def extract_static(self, url: str) -> ExtractedArticle:
        """Синхронная дочитка ТОЛЬКО статическим тиром (быстро, без браузера/LLM).

        Для массовой дочитки RSS-потока: домены, которым нужен браузер (min_tier>0),
        пропускаются (method="blocked") — их добьёт полный extract_article при брифах.
        """
        domain = _domain(url)
        if self._min_tier(domain) > 0:
            return ExtractedArticle(url=url, method="blocked")
        try:
            html = self._static(url)
        except Exception as exc:  # noqa: BLE001
            return ExtractedArticle(url=url, method="error", error=str(exc))
        return self.extract_from_html(url, html)

    # --- Discovery ссылок на статьи ---------------------------------------

    @staticmethod
    def _hrefs(site_url: str, html: str) -> list[str]:
        out = []
        for raw in _HREF_RE.findall(html):
            absu = urljoin(site_url, raw)
            if absu.startswith("http"):
                out.append(absu)
        return out

    @staticmethod
    def _apply(recipe: Optional[SiteRecipe], hrefs: list[str], *, limit: int) -> list[str]:
        if not recipe or not recipe.url_pattern:
            return []
        try:
            rx = re.compile(recipe.url_pattern)
        except re.error:
            return []
        out: list[str] = []
        for h in hrefs:
            if rx.search(h) and h not in out:
                out.append(h)
                if len(out) >= limit:
                    break
        return out

    @staticmethod
    def _derive_pattern(urls: list[str]) -> str:
        """Вывести regex из выбранных LLM ссылок по общей структуре путей.

        Сегменты пути выравниваются по позиции: постоянные → литерал, цифровые →
        \\d+, переменные (слаги) → [^/]+. Надёжнее, чем regex «на глаз» от LLM.
        """
        paths = [urlparse(u).path.rstrip("/") for u in urls if u]
        groups: dict[int, list[list[str]]] = {}
        for p in paths:
            segs = p.split("/")
            groups.setdefault(len(segs), []).append(segs)
        if not groups:
            return ""
        segs_list = max(groups.values(), key=len)  # самая частая длина пути
        n = len(segs_list[0])
        tmpl: list[str] = []
        for i in range(n):
            col = [s[i] for s in segs_list]
            if len(set(col)) == 1:
                tmpl.append(re.escape(col[0]))
            elif all(x.isdigit() for x in col):
                tmpl.append(r"\d+")
            else:
                # заменяем цифровые прогоны внутри сегмента, иначе — любой сегмент
                if all(re.search(r"\d", x) for x in col):
                    tmpl.append(r"[^/]*\d[^/]*")
                else:
                    tmpl.append(r"[^/]+")
        return "/".join(tmpl) + r"/?(?:[?#]|$)"

    @staticmethod
    def _listing_candidates(base_url: str, html: str) -> list[str]:
        """Ссылки-кандидаты на страницу-ленту новостей (по ключевым словам в пути)."""
        base_dom = _domain(base_url)
        scored: list[tuple[int, int, str]] = []
        for h in ContentExtractor._hrefs(base_url, html):
            if _domain(h) != base_dom:
                continue
            path = urlparse(h).path.lower()
            if path.rstrip("/") and any(k in path for k in _LISTING_KW):
                scored.append((path.count("/"), len(path), h))  # короче путь = ближе к корню раздела
        scored.sort()
        out: list[str] = []
        for _, __, h in scored:
            if h not in out:
                out.append(h)
        return out

    async def discover(self, site_url: str, *, limit: int = 30, _allow_find: bool = True) -> list[str]:
        """Найти ссылки на статьи: эскалация тиров + кэш-рецепт / LLM + авто-поиск ленты."""
        domain = _domain(site_url)
        recipe = self._recipe(domain)
        # если по домену уже найдена настоящая лента — идём сразу на неё
        target = recipe.listing_url if (recipe and recipe.listing_url) else site_url
        best_hrefs: list[str] = []
        best_tier = self._min_tier(domain)
        best_html = ""

        for tier in range(self._min_tier(domain), self.max_tier + 1):
            try:
                html = await self._fetch_tier(tier, target)
            except Exception:  # noqa: BLE001
                continue
            hrefs = self._hrefs(target, html)
            links = self._apply(recipe, hrefs, limit=limit)
            if links:
                self._remember_tier(domain, tier)
                return links
            if not looks_blocked(html) and len(hrefs) > len(best_hrefs):
                best_hrefs, best_tier, best_html = hrefs, tier, html
        site_url = target  # дальнейшее обучение — на реально использованной странице

        # обучение/self-heal: LLM выбирает статьи, паттерн выводим сами
        stale = bool(recipe and recipe.url_pattern and len(best_hrefs) >= self.stale_min_hrefs)
        need_learn = recipe is None or not recipe.url_pattern or stale
        links: list[str] = []

        if need_learn and self.llm_link_select and best_hrefs:
            selected = await self.llm_link_select(site_url, best_hrefs[:120])
            selected = [u for u in selected if u in best_hrefs]  # против галлюцинаций
            if len(selected) >= 2:
                recipe = recipe or SiteRecipe(domain=domain, listing_url=site_url, source="llm")
                recipe.url_pattern = self._derive_pattern(selected)
                links = self._apply(recipe, best_hrefs, limit=limit)
                if len(links) < max(2, len(selected) // 2):  # паттерн не сложился
                    recipe.url_pattern, links = "", selected[:limit]
                else:
                    recipe.listing_url = site_url
                    recipe.samples = links[:5]
                    recipe.min_tier = max(recipe.min_tier, best_tier)
                    recipe.verified = True
                    if self.store:
                        self.store.put(recipe)
        if links:
            return links

        # авто-поиск ленты: статьи здесь не нашлись → ищем ссылку «Новости/Press» и пробуем там
        if _allow_find and best_html:
            for cu in self._listing_candidates(site_url, best_html)[:5]:
                if cu.rstrip("/") == site_url.rstrip("/"):
                    continue
                sub = await self.discover(cu, limit=limit, _allow_find=False)
                if sub:
                    r = self.store.get(domain) if self.store else None
                    if r and self.store:  # запомнить найденную ленту для домена
                        r.listing_url = cu
                        self.store.put(r)
                    return sub
        return []

    async def discover_new(self, site_url: str, *, limit: int = 30) -> list[str]:
        """discover, но вернуть только НОВЫЕ ссылки (не виденные в прошлых прогонах)."""
        links = await self.discover(site_url, limit=limit)
        if not self.seen_store:
            return links
        new = [u for u in links if self.seen_store.is_new(u)]
        self.seen_store.add_many(new)
        return new

    async def discover_hub(
        self, hub_url: str, *, section_pattern: str, article_pattern: str,
        limit: int = 30, section_limit: int = 12,
    ) -> list[str]:
        """Двухуровневый обход: хаб → разделы (section_pattern) → статьи (article_pattern).

        Для сайтов-каталогов (напр. `blogs.worldbank.org/en/blogs`), где на хабе нет
        прямых ссылок на статьи — только на разделы, а статьи уже внутри разделов.
        Разделы читаются на их min_tier (без пер-раздельной эскалации — иначе долго);
        раздел, где статик ничего не дал, просто пропускается.
        """
        sec_rx = re.compile(section_pattern)
        art_rx = re.compile(article_pattern)

        # 1) хаб → разделы (с небольшой эскалацией — хаб критичен)
        hub_html = ""
        for tier in range(self._min_tier(_domain(hub_url)), self.max_tier + 1):
            try:
                hub_html = await self._fetch_tier(tier, hub_url)
            except Exception:  # noqa: BLE001
                continue
            if hub_html and not looks_blocked(hub_html):
                break
        hub_norm = hub_url.rstrip("/")
        sections = [h for h in self._hrefs(hub_url, hub_html)
                    if sec_rx.search(h) and h.rstrip("/") != hub_norm]
        sections = list(dict.fromkeys(sections))[:section_limit]

        # 2) разделы → статьи (один фетч на раздел, на его min_tier)
        articles: list[str] = []
        seen: set[str] = set()
        for sec in sections:
            if len(articles) >= limit:
                break
            try:
                sec_html = await self._fetch_tier(self._min_tier(_domain(sec)), sec)
            except Exception:  # noqa: BLE001
                continue
            for a in self._hrefs(sec, sec_html):
                if art_rx.search(a) and a not in seen:
                    seen.add(a)
                    articles.append(a)
                    if len(articles) >= limit:
                        break
        return articles

    async def crawl(self, site_url: str, *, links_limit: int = 10) -> list[ExtractedArticle]:
        urls = await self.discover(site_url, limit=links_limit)
        return [await self.extract_article(u) for u in urls]
