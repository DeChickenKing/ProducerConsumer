import asyncio
import pytest
from link_extractor.producer import PerHostLimiter

@pytest.mark.asyncio
async def test_min_gap_ms_spacing():
    limiter = PerHostLimiter(max_concurrency_per_host=1, min_gap_ms=120)
    times = []
    async def hit():
        async with limiter.acquire("https://same.host/path"):
            times.append(asyncio.get_running_loop().time())
    # Run three serial "hits" that must be spaced ~>= 120ms
    await hit(); await hit(); await hit()
    assert len(times) == 3
    gap1 = (times[1] - times[0]) * 1000
    gap2 = (times[2] - times[1]) * 1000
    assert gap1 >= 100 and gap2 >= 100