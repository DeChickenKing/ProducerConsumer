"""Fetchers: abstractions and test doubles for retrieving page HTML.

Separate the fetching concern so I can unit-test the producer/queue
without spinning a real browser. Playwright integration later; for just define an abstract interface and a
DummyFetcher used by tests.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol, Optional
import asyncio
import time

from .producer import FetchResult

class AbstractFetcher(Protocol):
    """Minimal interface the producer needs.
    
    Contract: never raise on network errors. Always return a FetchResult
    with ok=False and error populated if the fetch fails.
    """
    async def fetch(self, url: str) -> FetchResult: ...

@dataclass
class DummyPlan:
    """Tiny plan that drives DummyFetcher behavior in tests.
    
    If html is provided, a successful FetchResult is returned.
    If error is provided, a failed FetchResult is returned.
    Optionally wait_ms simulates latency.
    """
    url: str
    html: Optional[str] = None
    error: Optional[str] = None
    status: Optional[int] = None
    wait_ms: int = 0

class DummyFetcher:
    """A deterministic test double for AbstractFetcher.
    
    I initialize it with a mapping of url -> DummyPlan. If a URL is not
    present, I return a failed FetchResult indicating 'not planned'.
    """
    def __init__(self, plans: dict[str, DummyPlan] | None = None):
        self._plans = plans or {}

    def set_plan(self, plan: DummyPlan) -> None:
        self._plans[plan.url] = plan

    async def fetch(self, url: str) -> FetchResult:
        plan = self._plans.get(url)
        if plan is None:
            # Unplanned URL = controlled failure (useful in tests).
            return FetchResult(
                url=url, ok=False, html=None, status=None,
                error="no dummy plan", fetched_at=time.monotonic()
            )
        if plan.wait_ms > 0:
            await asyncio.sleep(plan.wait_ms / 1000.0)
        if plan.error:
            return FetchResult(
                url=url, ok=False, html=None, status=plan.status,
                error=plan.error, fetched_at=time.monotonic()
            )
        return FetchResult(
            url=url, ok=True, html=plan.html or "", status=plan.status or 200,
            error=None, fetched_at=time.monotonic()
        )

__all__ = ["AbstractFetcher", "DummyFetcher", "DummyPlan"]