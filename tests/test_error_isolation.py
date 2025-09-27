import asyncio
import pytest

from link_extractor.producer import produce, PerHostLimiter
from link_extractor.fetchers import DummyFetcher, DummyPlan

@pytest.mark.asyncio
async def test_producer_error_isolation():
    urls = ["https://ok.test/1", "https://bad.test/2", "https://ok.test/3"]
    fetcher = DummyFetcher({
        "https://ok.test/1": DummyPlan(url="https://ok.test/1", html="<ok/>"),
        "https://bad.test/2": DummyPlan(url="https://bad.test/2", error="boom", status=500),
        "https://ok.test/3": DummyPlan(url="https://ok.test/3", html="<ok/>"),
    })
    q: asyncio.Queue = asyncio.Queue()
    limiter = PerHostLimiter(max_concurrency_per_host=10, min_gap_ms=0)
    gsem = asyncio.Semaphore(10)

    await produce(urls, q, fetcher, limiter, gsem)

    results = [q.get_nowait() for _ in range(3)]
    by_url = {r.url: r for r in results}
    assert by_url["https://ok.test/1"].ok is True
    assert by_url["https://bad.test/2"].ok is False and by_url["https://bad.test/2"].error
    assert by_url["https://ok.test/3"].ok is True
