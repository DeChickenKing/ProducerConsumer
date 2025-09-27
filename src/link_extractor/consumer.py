"""Consumer: pulls FetchResult items from a queue, parses HTML, and prints links.

Design goals:
- Each helper is tiny and unit-testable (pure functions).
- The consumer coroutine runs until it receives a sentinel.
- Output goes to a provided `printer` callable so tests can capture it (stdout in main).
"""
from __future__ import annotations
from typing import Iterable, Callable, List, Set
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import asyncio

from .producer import FetchResult, canonicalize_url

# Sentinel used to tell consumers to stop. The orchestrator will enqueue one per consumer.
STOP = object()

ALLOWED_SCHEMES = ("http://", "https://")
DISALLOWED_PREFIXES = ("javascript:", "mailto:", "tel:", "data:")

def is_allowed_href(href: str) -> bool:
    """Return True if the href is a normal web link, False for fragment/mailto/javascript/tel/data/empty."""
    if not href:
        return False
    s = href.strip()
    if not s or s.startswith("#"):
        return False
    if s.startswith(DISALLOWED_PREFIXES):
        return False
    if s.startswith(ALLOWED_SCHEMES):
        return True
    # Relative or root-relative paths are ok; reject other schemes like ftp: by heuristic.
    return not (":" in s.split("/", 1)[0])

def resolve_absolute(base_url: str, href: str) -> str:
    """Resolve a potentially relative href against base_url into an absolute URL."""
    return urljoin(base_url, href.strip())

def extract_links(html: str, base_url: str) -> List[str]:
    """Parse HTML and return a de-duplicated list of absolute URLs for <a href=...>.
    
    - Filters out javascript:, mailto:, tel:, data:, fragments-only, empty.
    - Uses urljoin to resolve relatives.
    - Preserves first-seen order while de-duplicating.
    - Respects a document <base href="..."> if present.
    """
    links: List[str] = []
    seen: Set[str] = set()
    soup = BeautifulSoup(html or "", "lxml")
    # If the document declares a <base href="...">, it overrides the provided base_url.
    base_tag = soup.find("base", href=True)
    effective_base = canonicalize_url(base_tag["href"]) if base_tag else canonicalize_url(base_url)
    for a in soup.find_all("a"):
        href = a.get("href")
        if not href or not is_allowed_href(href):
            continue
        absu = resolve_absolute(effective_base, href)
        if absu not in seen:
            seen.add(absu)
            links.append(absu)
    return links

def format_output(source_url: str, links: Iterable[str], error: str | None = None) -> str:
    """Return a human-friendly block to print for one source URL."""
    if error:
        return f"{source_url}\nERROR: {error}\n"
    items = "\n".join(links) if links else "(no links)"
    return f"{source_url}\n{items}\n"

async def consume(queue: "asyncio.Queue", printer: Callable[[str], None]) -> None:
    """Continuously pull items from the queue and print extracted links.
    
    The loop stops when it receives the STOP sentinel. For each FetchResult:
    - If ok and html exists: extract links and print them grouped under the source URL.
    - If not ok: print the error for that URL.
    I call queue.task_done() for every dequeued item (including STOP).
    """
    while True:
        item = await queue.get()
        try:
            if item is STOP:
                return
            assert isinstance(item, FetchResult), "queue item must be FetchResult or STOP"
            if item.ok and item.html:
                links = extract_links(item.html, item.url)
                printer(format_output(item.url, links))
            else:
                printer(format_output(item.url, [], error=item.error or "unknown error"))
        finally:
            queue.task_done()

__all__ = [
    "STOP",
    "is_allowed_href",
    "resolve_absolute",
    "extract_links",
    "format_output",
    "consume",
]