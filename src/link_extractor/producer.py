"""
Producer side of the pipeline. Converts URLs → fetched HTML (or an error) and pushes
results to an asyncio.Queue. Playwright integration is NOT implemented in this file yet.

This module intentionally focuses only on URL utilities, result data representation,
and per-host rate/concurrency limiting primitives. Actual network fetching will be
added later via an AbstractFetcher implementation.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import AsyncContextManager, Iterable
import asyncio
from urllib.parse import urlsplit, urlunsplit


@dataclass(slots=True)
class FetchResult:
    """
    Result container for a single fetch attempt.

    Contract:
      - No exceptions bubble to callers; failures are represented as ok=False
        with `error` populated (human-readable summary) and `status` possibly None.
      - `fetched_at` is time.monotonic() at completion for monotonic ordering
        and timeout computations (never use wall clock for this).
    """
    url: str
    ok: bool
    html: str | None
    status: int | None
    error: str | None
    fetched_at: float  # time.monotonic() at completion


def is_http_url(url: str) -> bool:
    """
    Return True if the string is an HTTP or HTTPS URL, False otherwise.

    Steps:
      1. Strip surrounding whitespace.
      2. Case-insensitive check for a scheme of 'http://' or 'https://'.
    Non-http(s) schemes (mailto:, javascript:, ftp:, empty, malformed) return False.
    """
    if not url:
        return False
    u = url.strip()
    return u.lower().startswith("http://") or u.lower().startswith("https://")


def canonicalize_url(url: str) -> str:
    """Return a cleaned, normalized URL string suitable for scheme checks.
    
    - Strips surrounding whitespace.
    - Removes common invisible/control chars (BOM \ufeff, zero-width \u200b, CR/LF, tabs).
    - Then strips surrounding quotes (after invisibles are gone).
    - Lowercases scheme and host, preserves path/query as-is.
    - On parse failure, returns the cleaned string so callers can still see what was provided.
    """
    from urllib.parse import urlsplit, urlunsplit
    if url is None:
        return ""
    # 1) trim whitespace first
    s = str(url).strip()
    # 2) remove BOM/zero-width and control whitespace
    bad = dict.fromkeys(map(ord, "\ufeff\u200b\r\n\t"), None)
    s = s.translate(bad)
    # 3) now that BOM is gone, strip quotes at the ends
    s = s.strip("'\"")
    try:
        parts = urlsplit(s)
        if not parts.scheme or not parts.netloc:
            return s
        scheme = parts.scheme.lower()
        netloc = parts.netloc.lower()
        return urlunsplit((scheme, netloc, parts.path, parts.query, parts.fragment))
    except Exception:
        return s


def get_host(url: str) -> str:
    """
    Extract and return the lowercased hostname portion of an HTTP(S) URL.

    Behavior:
      * Leading/trailing whitespace is ignored.
      * If url is not parseable or missing a network location, returns "".
      * The result excludes port numbers (urllib splits them off already in .hostname).
    """
    if not url:
        return ""
    try:
        parts = urlsplit(url.strip())
    except Exception:
        return ""
    host = parts.hostname or ""
    return host.lower()


class PerHostLimiter:
    """
    Guards per-host concurrency and enforces a minimum inter-request gap to the same host
    to avoid burstiness/bans.

    I want the producer to behave politely toward slower or rate-limited servers. Without
    spacing, a modest concurrency value can still create micro-bursts (e.g., 5 requests
    completing instantly then 5 more). This limiter ensures:
      * At most `max_concurrency_per_host` in-flight tasks per host.
      * A minimum gap (`min_gap_ms`) between *waves* of requests: after tasks finish,
        new tasks will wait long enough so that the time since the last completion
        for that host is at least the configured gap. This keeps low-resource machines
        and fragile sites safe from spikes without globally slowing everything else.
    """

    def __init__(self, max_concurrency_per_host: int, min_gap_ms: int) -> None:
        self._max = max_concurrency_per_host
        self._gap = float(min_gap_ms) / 1000.0
        # host -> semaphore controlling parallelism
        self._semaphores: dict[str, asyncio.Semaphore] = {}
        # host -> last completion monotonic timestamp
        self._last_ts: dict[str, float] = {}

    def _host_key(self, url_or_host: str) -> str:
        """
        Normalize an input (URL or bare host) into the internal host bucket key.

        Empty / unparsable inputs map to a shared '<unknown>' bucket so they still
        participate in polite rate limiting instead of bypassing controls.
        """
        h = get_host(url_or_host)
        return h or "<unknown>"

    def acquire(self, url_or_host: str) -> AsyncContextManager[None]:
        """
        Return an async context manager that acquires concurrency for the host
        and enforces inter-request gap.

        Usage:
            async with limiter.acquire(url):
                ... perform network fetch ...

        Semantics:
          * Waits for semaphore slot (respecting max concurrency).
          * Then, if a previous completion timestamp exists and the elapsed time
            since that completion is < min_gap, sleep the remainder.
          * On exit: record a fresh completion timestamp (before releasing) so
            subsequent tasks consider the end of the most recent request wave.
        """
        host_key = self._host_key(url_or_host)
        if host_key not in self._semaphores:
            self._semaphores[host_key] = asyncio.Semaphore(self._max)

        sem = self._semaphores[host_key]

        async def _cm():
            await sem.acquire()
            # Throttle if previous completion too recent.
            last = self._last_ts.get(host_key)
            if last is not None:
                elapsed = time.monotonic() - last
                remaining = self._gap - elapsed
                if remaining > 0:
                    await asyncio.sleep(remaining)
            try:
                yield
            finally:
                # Record completion timestamp first; treat this point as "request wave done".
                self._last_ts[host_key] = time.monotonic()
                sem.release()

        # Build the async context manager manually (avoid extra deps).
        from contextlib import asynccontextmanager
        return asynccontextmanager(_cm)()


async def produce(
    urls: Iterable[str],
    queue: asyncio.Queue,
    fetcher,
    limiter: "PerHostLimiter",
    global_sem: "asyncio.Semaphore",
    enqueue=None,
) -> None:
    """Producer: takes URLs, fetches HTML with the given fetcher, and pushes FetchResult objects into the queue.
    
    - Concurrency control is externalized: I rely on a global semaphore to cap
      total in-flight work and a per-host limiter to avoid hammering the same site.
    - Error isolation: the fetcher returns a FetchResult with ok=False instead
      of raising; I always push a result so consumers can record/report failures.
    - Backpressure: queue.put() will await naturally if the queue is full.
    """
    if enqueue is None:
        async def enqueue(item):
            await queue.put(item)

    for raw in urls:
        url = canonicalize_url(raw)
        if not is_http_url(url):
            # Push a failure result so downstream can surface invalid URLs.
            await enqueue(FetchResult(
                url=url, ok=False, html=None, status=None,
                error="invalid url scheme", fetched_at=time.monotonic()
            ))
            continue
        async with global_sem:
            async with limiter.acquire(url):
                result = await fetcher.fetch(url)
                await enqueue(result)

__all__ = [
    "FetchResult",
    "is_http_url",
    "canonicalize_url",
    "get_host",
    "PerHostLimiter",
    "produce",
]