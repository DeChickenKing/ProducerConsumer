import asyncio
import pytest
from link_extractor.main import _enqueue_with_policy

@pytest.mark.asyncio
async def test_drop_oldest_evicts_first_item():
    q = asyncio.Queue(maxsize=1)
    await q.put("old")
    await _enqueue_with_policy(q, "new", "drop_oldest")
    assert q.qsize() == 1
    assert q.get_nowait() == "new"

@pytest.mark.asyncio
async def test_block_waits_until_space():
    q = asyncio.Queue(maxsize=1)
    await q.put("only")
    done = asyncio.Event()
    async def producer():
        await _enqueue_with_policy(q, "second", "block")
        done.set()
    task = asyncio.create_task(producer())
    await asyncio.sleep(0.05)
    assert not done.is_set()
    _ = q.get_nowait(); q.task_done()
    await asyncio.wait_for(done.wait(), timeout=1.0)
    assert q.get_nowait() == "second"