"""Anti-detect фетчер на camoufox (кастомный Firefox с антифингерпринтом) — тир-2.

Бьёт Cloudflare/Akamai/DataDome фингерпринт-спуфингом (проверено: Investing, IMF,
CME, Reuters — с датацентр-IP, без прокси). Тяжелее и медленнее Playwright —
поэтому используется как ЭСКАЛАЦИЯ для трудных доменов, не по умолчанию.

Установка: pip install camoufox && python -m camoufox fetch
"""
from __future__ import annotations

import asyncio


class CamoufoxFetcher:
    """Async-фетчер поверх camoufox. Держит браузер открытым между вызовами."""

    def __init__(
        self,
        *,
        headless: bool = True,
        timeout_ms: int = 30000,
        wait_until: str = "domcontentloaded",
        settle_ms: int = 2500,   # пауза после загрузки — дать challenge отработать
        humanize: bool = False,
        grow_min_chars: int = 20000,  # если html меньше — дожать networkidle (медленный SPA)
        insecure_ssl: bool = False,   # игнор TLS-ошибок (только dev с MITM-прокси)
    ):
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.wait_until = wait_until
        self.settle_ms = settle_ms
        self.humanize = humanize
        self.grow_min_chars = grow_min_chars
        self.insecure_ssl = insecure_ssl
        self._cm = None
        self._browser = None
        self._context = None
        self._lock = asyncio.Lock()  # чтобы параллельные вызовы не создавали браузер дважды

    async def _ensure(self) -> None:
        if self._browser is not None:
            return
        async with self._lock:
            if self._browser is None:
                from camoufox.async_api import AsyncCamoufox

                self._cm = AsyncCamoufox(headless=self.headless, humanize=self.humanize)
                self._browser = await self._cm.__aenter__()
                if self.insecure_ssl:
                    self._context = await self._browser.new_context(ignore_https_errors=True)

    async def __call__(self, url: str) -> str:
        await self._ensure()
        pager = self._context or self._browser
        page = await pager.new_page()
        try:
            await page.goto(url, wait_until=self.wait_until, timeout=self.timeout_ms)
            if self.settle_ms:
                await page.wait_for_timeout(self.settle_ms)
            html = await page.content()
            # медленный SPA отдал мало → дожать networkidle + пауза и перечитать
            if len(html) < self.grow_min_chars:
                try:
                    await page.wait_for_load_state("networkidle", timeout=self.timeout_ms)
                except Exception:  # noqa: BLE001
                    pass
                await page.wait_for_timeout(3000)
                html = await page.content()
            return html
        finally:
            await page.close()

    async def aclose(self) -> None:
        if self._context is not None:
            await self._context.close()
        if self._cm is not None:
            await self._cm.__aexit__(None, None, None)
        self._cm = None
        self._browser = None
        self._context = None
