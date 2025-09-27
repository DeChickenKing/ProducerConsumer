import asyncio
import pytest
from link_extractor.producer import produce, PerHostLimiter, FetchResult
from link_extractor.fetchers import DummyFetcher, DummyPlan

@pytest.mark.asyncio
async def test_producer_many_urls_all_enqueued():
    # 100 URLs across two hosts, each with 10ms delay to simulate load
    N = 100
    urls = [f"https://a.test/{i}" if i % 2 == 0 else f"https://b.test/{i}" for i in range(N)]
    plans = {u: DummyPlan(url=u, html="<html/>", wait_ms=10) for u in urls}
    fetcher = DummyFetcher(plans)
    q: asyncio.Queue = asyncio.Queue(maxsize=1000)
    limiter = PerHostLimiter(max_concurrency_per_host=3, min_gap_ms=0)
    gsem = asyncio.Semaphore(10)  # global inflight cap

    await produce(urls, q, fetcher, limiter, gsem)

    # Drain queue; we expect exactly N results, all ok
    results = [q.get_nowait() for _ in range(N)]
    assert len(results) == N
    assert all(isinstance(r, FetchResult) for r in results)
    assert sum(r.ok for r in results) == N

@pytest.mark.asyncio
async def test_producer_concurrency_caps_timing():
    # 12 URLs to the same host; each "fetch" takes ~100ms
    urls = [f"https://same.host/{i}" for i in range(12)]
    plans = {u: DummyPlan(url=u, html="<html/>", wait_ms=100) for u in urls}
    fetcher = DummyFetcher(plans)
    q: asyncio.Queue = asyncio.Queue(maxsize=1000)
    # Cap: global=3, per-host=2 → the gate is per-host=2
    limiter = PerHostLimiter(max_concurrency_per_host=2, min_gap_ms=0)
    gsem = asyncio.Semaphore(3)

    loop = asyncio.get_running_loop()
    start = loop.time()
    await produce(urls, q, fetcher, limiter, gsem)
    elapsed = loop.time() - start

    # With per-host=2 and 12 items @ ~100ms, ~6 waves → ~0.6s minimum.
    # Allow generous tolerance on CI/Windows timers.
    assert elapsed >= 0.50
    assert elapsed < 3.0