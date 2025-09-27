import asyncio
import time
import pytest

from link_extractor.producer import PerHostLimiter

# Tolerance in seconds for timing assertions
TOLERANCE = 0.040  # 40ms
GAP_MS = 150
GAP_SEC = GAP_MS / 1000.0


@pytest.mark.asyncio
async def test_per_host_limiter_concurrency_and_spacing():
    limiter = PerHostLimiter(max_concurrency_per_host=2, min_gap_ms=GAP_MS)

    active = 0
    max_active_observed = 0
    completions: list[float] = []

    lock = asyncio.Lock()

    async def worker(i: int):
        nonlocal active, max_active_observed
        async with limiter.acquire("https://example.com/path"):
            async with lock:
                active += 1
                if active > max_active_observed:
                    max_active_observed = active
            # Simulate variable small work to stagger completion within a wave.
            await asyncio.sleep(0.02 + (i % 2) * 0.01)
            async with lock:
                active -= 1
                completions.append(time.monotonic())

    start = time.monotonic()
    # Four tasks targeting same host; with max concurrency=2 they should execute in two waves.
    tasks = [asyncio.create_task(worker(i)) for i in range(4)]
    await asyncio.gather(*tasks)
    total_elapsed = time.monotonic() - start

    # Ensure concurrency limit respected.
    assert max_active_observed <= 2

    # Expect two "waves": first two completions close together, then after a gap, next two.
    assert len(completions) == 4
    completions_sorted = sorted(completions)

    # Identify the gap between wave 1 and wave 2: difference between 3rd earliest and 2nd earliest.
    wave_gap = completions_sorted[2] - completions_sorted[1]
    assert wave_gap + TOLERANCE >= GAP_SEC  # allow slight scheduling variance

    # Sanity: total elapsed should be at least one gap but not explode.
    assert total_elapsed >= GAP_SEC
    assert total_elapsed < GAP_SEC * 4  # generous upper bound