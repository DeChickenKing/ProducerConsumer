import asyncio
import pytest

from link_extractor.main import _enqueue_with_policy

@pytest.mark.asyncio
async def test_drop_oldest_policy():
    q: asyncio.Queue = asyncio.Queue(maxsize=1)
    await _enqueue_with_policy(q, "first", "drop_oldest")
    await _enqueue_with_policy(q, "second", "drop_oldest")
    assert q.qsize() == 1
    remaining = q.get_nowait()
    assert remaining == "second"

@pytest.mark.asyncio
async def test_block_policy_blocks_until_space():
    q: asyncio.Queue = asyncio.Queue(maxsize=1)
    await _enqueue_with_policy(q, "initial", "block")

    async def put_blocking():
        await _enqueue_with_policy(q, "later", "block")
        return "done"

    t = asyncio.create_task(put_blocking())

    # Give the task a moment; it should be blocked.
    await asyncio.sleep(0.05)
    assert not t.done()

    # Make space
    _ = q.get_nowait()
    q.task_done()

    # Now it should complete shortly.
    done_val = await asyncio.wait_for(t, timeout=1.0)
    assert done_val == "done"
    assert q.qsize() == 1
    assert q.get_nowait() == "later"