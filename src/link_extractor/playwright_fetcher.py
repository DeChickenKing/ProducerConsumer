"""Playwright-backed fetcher for real HTML pages.

This plugs into the AbstractFetcher interface so the producer can use it.
- Uses chromium by default.
- Respects timeout, retries, and backoff with jitter.
- Always returns a FetchResult (never raises).
"""
from __future__ import annotations
import asyncio, random, time
from typing import Optional
from playwright.async_api import async_playwright, Page, TimeoutError as PWTimeout

from .producer import FetchResult
from .fetchers import AbstractFetcher
from .config import Settings, load_settings  # changed from '..config' to '.config'

CAPTCHA_HINT_SELECTORS = [
    "iframe[title*='captcha' i]",
    "div[id*='captcha' i]",
    "div[class*='captcha' i]",
    "iframe[src*='recaptcha' i]",
    "iframe[src*='hcaptcha' i]",
    "div[id*='challenge' i]",
    "div[class*='challenge' i]",
]

async def captcha_detected(page) -> bool:
    """Heuristic: if any typical CAPTCHA/challenge elements exist."""
    try:
        for sel in CAPTCHA_HINT_SELECTORS:
            el = await page.query_selector(sel)
            if el:
                return True
    except Exception:
        pass
    return False

class PlaywrightFetcher(AbstractFetcher):
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()
        self._pw = None
        self._browser = None
        self._context = None

    async def __aenter__(self):
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=self.settings.headless)
        ua = random.choice(self.settings.user_agents)
        self._context = await self._browser.new_context(user_agent=ua)
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()

    async def fetch(self, url: str) -> FetchResult:
        """Fetch one URL and return HTML or error wrapped in FetchResult.
        
        Implementation notes:
        - page.goto(...) returns a Response; that's where I get the status code.
        - I never raise; failures come back as ok=False with error populated.
        - I close the page in a finally block.
        """
        last_err = None
        for attempt in range(self.settings.retries + 1):
            page = None
            try:
                page = await self._context.new_page()
                resp = await page.goto(url, wait_until="load", timeout=self.settings.page_timeout_ms)
                # Detect bot challenge / captcha and handle according to mode
                if await captcha_detected(page):
                    if self.settings.captcha_mode == "manual":
                        if self.settings.headless:
                            return FetchResult(
                                url=url, ok=False, html=None,
                                status=resp.status if resp else None,
                                error="captcha detected (headless). Re-run with --headed and --captcha-mode manual.",
                                fetched_at=time.monotonic(),
                            )
                        try:
                            await page.wait_for_load_state("load", timeout=self.settings.manual_captcha_timeout_ms)
                        except Exception:
                            return FetchResult(
                                url=url, ok=False, html=None,
                                status=resp.status if resp else None,
                                error="captcha not cleared within manual timeout",
                                fetched_at=time.monotonic(),
                            )
                    else:
                        return FetchResult(
                            url=url, ok=False, html=None,
                            status=resp.status if resp else None,
                            error="captcha detected (skipped)",
                            fetched_at=time.monotonic(),
                        )
                html = await page.content()
                status = resp.status if resp else 200
                return FetchResult(
                    url=url,
                    ok=True,
                    html=html,
                    status=status,
                    error=None,
                    fetched_at=time.monotonic(),
                )
            except (PWTimeout, Exception) as e:
                last_err = str(e)
                # capped exponential backoff with jitter
                await asyncio.sleep(
                    self.settings.backoff_base * (2 ** attempt) + random.random() * 0.2
                )
            finally:
                if page is not None:
                    try:
                        await page.close()
                    except Exception:
                        pass
        return FetchResult(
            url=url,
            ok=False,
            html=None,
            status=None,
            error=last_err or "unknown error",
            fetched_at=time.monotonic(),
        )

__all__ = ["PlaywrightFetcher"]