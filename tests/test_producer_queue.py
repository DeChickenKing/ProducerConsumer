import asyncio
import pytest

from link_extractor.producer import FetchResult, PerHostLimiter, produce
from link_extractor.fetchers import DummyFetcher, DummyPlan

@pytest.mark.asyncio
async def test_produce_happy_path_and_invalid_url():
    # Arrange
    q: asyncio.Queue = asyncio.Queue(maxsize=10)
    limiter = PerHostLimiter(max_concurrency_per_host=2, min_gap_ms=0)
    global_sem = asyncio.Semaphore(10)
    fetcher = DummyFetcher({
        "https://a.test/page": DummyPlan(url="https://a.test/page", html="<a href='/x'>x</a>", status=200),
    })
    urls = ["https://a.test/page", "mailto:bad"]

    # Act
    await produce(urls, q, fetcher, limiter, global_sem)

    # Assert
    res1: FetchResult = await q.get()
    res2: FetchResult = await q.get()
    got = {res1.url: res1, res2.url: res2}

    ok = got["https://a.test/page"]
    assert ok.ok is True and ok.html and ok.status == 200 and ok.error is None

    bad = got["mailto:bad"]
    assert bad.ok is False and bad.error == "invalid url scheme"

@pytest.mark.asyncio
async def test_produce_respects_global_sem_and_per_host_limit():
    # I simulate 4 URLs to the same host with wait so I can observe concurrency.
    q: asyncio.Queue = asyncio.Queue(maxsize=10)
    limiter = PerHostLimiter(max_concurrency_per_host=2, min_gap_ms=0)
    global_sem = asyncio.Semaphore(2)  # cap total in-flight, too
    fetcher = DummyFetcher({
        f"https://h.test/{i}": DummyPlan(url=f"https://h.test/{i}", html="<html/>", wait_ms=200)
        for i in range(4)
    })
    urls = [f"https://h.test/{i}" for i in range(4)]

    start = asyncio.get_running_loop().time()
    # Run produce concurrently so we can measure elapsed; with global_sem=2 and per-host=2,
    # the 4 requests should complete in roughly two waves (~400ms total), give or take.
    await produce(urls, q, fetcher, limiter, global_sem)
    elapsed = asyncio.get_running_loop().time() - start

    # Drain queue and assert counts
    results = [q.get_nowait() for _ in range(4)]
    assert sum(r.ok for r in results) == 4
    # Expected elapsed >= ~0.35s on most machines; I give generous lower/upper bounds to avoid flakiness.
    assert elapsed >= 0.30 and elapsed < 1.50