import asyncio
import pytest
from link_extractor.consumer import consume, STOP
from link_extractor.producer import FetchResult

@pytest.mark.asyncio
async def test_multiple_consumers_stop_handshake():
    q: asyncio.Queue = asyncio.Queue()
    outputs = []
    def printer(s: str) -> None:
        outputs.append(s)

    # Enqueue 3 items, then two STOP sentinels (for two consumers).
    for i in range(3):
        q.put_nowait(FetchResult(url=f"https://h{i}.test", ok=True, html="<a href='/x'>x</a>", status=200, error=None, fetched_at=0.0))
    q.put_nowait(STOP)
    q.put_nowait(STOP)

    # Run two consumers concurrently
    c1 = asyncio.create_task(consume(q, printer))
    c2 = asyncio.create_task(consume(q, printer))
    await asyncio.gather(c1, c2)

    # Expect exactly 3 printed blocks (no hangs, no extra)
    assert len(outputs) == 3
