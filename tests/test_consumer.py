import asyncio
import pytest

from link_extractor.consumer import (
    is_allowed_href, resolve_absolute, extract_links, format_output, consume, STOP
)
from link_extractor.producer import FetchResult

def test_is_allowed_href_and_resolve_absolute():
    assert is_allowed_href("/path")
    assert is_allowed_href("https://a.test/x")
    assert not is_allowed_href("mailto:me@a.test")
    assert not is_allowed_href("javascript:alert(1)")
    assert resolve_absolute("https://a.test/base/", "/x") == "https://a.test/x"

def test_extract_links_dedupe_and_filtering():
    html = '''
      <a href="/x">x</a>
      <a href="/x">dup</a>
      <a href="mailto:me@a.test">m</a>
      <a href="https://a.test/y">y</a>
      <a href="javascript:alert(1)">z</a>
    '''
    out = extract_links(html, "https://a.test/base/")
    assert out == ["https://a.test/x", "https://a.test/y"]

def test_format_output_ok_and_error():
    ok = format_output("https://a.test", ["https://a.test/x", "https://a.test/y"])
    assert ok.startswith("https://a.test")
    assert "https://a.test/x" in ok and "https://a.test/y" in ok
    err = format_output("https://a.test", [], error="boom")
    assert "ERROR: boom" in err

@pytest.mark.asyncio
async def test_consume_reads_queue_and_prints(monkeypatch):
    q: asyncio.Queue = asyncio.Queue()
    outputs = []
    def capture(s: str) -> None:
        outputs.append(s)

    # Enqueue two results and a STOP
    q.put_nowait(FetchResult(url="https://a.test", ok=True, html="<a href='/x'>x</a>", status=200, error=None, fetched_at=0.0))
    q.put_nowait(FetchResult(url="https://b.test", ok=False, html=None, status=None, error="timeout", fetched_at=0.0))
    q.put_nowait(STOP)

    await consume(q, capture)
    # We expect two printed blocks
    assert len(outputs) == 2
    assert outputs[0].startswith("https://a.test")
    assert "https://a.test/x" in outputs[0]
    assert "ERROR: timeout" in outputs[1]