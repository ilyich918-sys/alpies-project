"""Рендерящий фетчер на Playwright — для JS-сайтов (тяжёлая опция).

Держит один браузер открытым и переиспользует его между вызовами (быстрее при
обходе многих страниц). Не забывай `await fetcher.aclose()` на завершении.

Установка: pip install playwright && playwright install chromium
"""
from __future__ import annotations

import asyncio

from ._fetch import USER_AGENT


class PlaywrightFetcher:
    """Async-фетчер: рендерит страницу headless-Chromium и отдаёт готовый HTML."""

    def __init__(
        self,
        *,
        headless: bool = True,
        timeout_ms: int = 30000,
        wait_until: str = "networkidle",
        insecure_ssl: bool = False,
        user_agent: str = USER_AGENT,
        grow_min_chars: int = 20000,
    ):
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.wait_until = wait_until
        self.insecure_ssl = insecure_ssl
        self.user_agent = user_agent
        self.grow_min_chars = grow_min_chars
        self._pw = None
        self._browser = None
        self._ctx = None
        self._lock = asyncio.Lock()  # чтобы параллельные вызовы не создавали браузер дважды

    async def _ensure(self) -> None:
        if self._browser is not None:
            return
        async with self._lock:
            if self._browser is None:
                from playwright.async_api import async_playwright

                self._pw = await async_playwright().start()
                self._browser = await self._pw.chromium.launch(headless=self.headless)
                self._ctx = await self._browser.new_context(
                    ignore_https_errors=self.insecure_ssl,
                    user_agent=self.user_agent,
                )

    async def __call__(self, url: str) -> str:
        await self._ensure()
        page = await self._ctx.new_page()
        try:
            await page.goto(url, wait_until=self.wait_until, timeout=self.timeout_ms)
            html = await page.content()
            if len(html) < self.grow_min_chars:  # медленный SPA — дожать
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
        if self._ctx is not None:
            await self._ctx.close()
        if self._browser is not None:
            await self._browser.close()
        if self._pw is not None:
            await self._pw.stop()
        self._pw = self._browser = self._ctx = None
