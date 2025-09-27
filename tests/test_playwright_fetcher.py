import os
import pytest

from link_extractor.playwright_fetcher import PlaywrightFetcher

RUN_PW = os.getenv("RUN_PLAYWRIGHT_TESTS") == "1"

pytestmark = pytest.mark.skipif(
    not RUN_PW, reason="Set RUN_PLAYWRIGHT_TESTS=1 to run Playwright integration tests"
)

@pytest.mark.asyncio
async def test_playwright_fetcher_example_dot_com():
    async with PlaywrightFetcher() as fetcher:
        res = await fetcher.fetch("https://example.com")
        assert res.ok, res.error
        assert res.status == 200
        assert "<html" in (res.html or "").lower()

@pytest.mark.asyncio
async def test_playwright_fetcher_python_org():
    async with PlaywrightFetcher() as fetcher:
        res = await fetcher.fetch("https://www.python.org/")
        assert res.ok, res.error
        assert 200 <= (res.status or 0) < 400
        assert "python" in (res.html or "").lower()