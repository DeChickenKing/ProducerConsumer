"""CLI entrypoint.

Usage:
  $env:PYTHONPATH="src"; python -m link_extractor.main urls.txt --consumers 3
"""
from __future__ import annotations
import asyncio
from pathlib import Path
import typer
from .playwright_fetcher import PlaywrightFetcher  # added import

cli_app = typer.Typer(add_completion=False, no_args_is_help=True)
__all__ = ["app", "run", "_enqueue_with_policy", "PlaywrightFetcher"]

@cli_app.callback()
def _root():
    """Link extractor CLI."""
    pass

def _read_urls(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]

def _clean_path(s: str) -> str:
    """Normalize a filesystem path coming from the CLI:
    - strip whitespace
    - remove BOM and zero-width chars
    - remove surrounding single/double quotes if present
    """
    if s is None:
        return ""
    s = str(s).strip()
    bad = dict.fromkeys(map(ord, "\ufeff\u200b\r\n\t"), None)  # BOM/ZWS/CR/LF/TAB
    s = s.translate(bad)
    if (s.startswith("'") and s.endswith("'")) or (s.startswith('"') and s.endswith('"')):
        s = s[1:-1]
    return s

async def _enqueue_with_policy(q: asyncio.Queue, item, policy: str):
    """Put item respecting policy: 'block' waits; 'drop_oldest' evicts one then tries put_nowait()."""
    if policy == "block":
        await q.put(item)
        return
    if policy == "drop_oldest":
        try:
            q.put_nowait(item)
            return
        except asyncio.QueueFull:
            try:
                _ = q.get_nowait()  # drop oldest
                q.task_done()
            except asyncio.QueueEmpty:
                pass
            q.put_nowait(item)
            return
    await q.put(item)

@cli_app.command(name="run")
def run(
    url_file: str = typer.Argument(..., help="Text file with one URL per line"),
    consumers: int = typer.Option(3, "--consumers", "-c", min=1, help="Number of consumer workers"),
    global_max_inflight: int = typer.Option(10, "--global-max-inflight", min=1, help="Max total concurrent fetches"),
    per_host_max_concurrency: int = typer.Option(2, "--per-host-max-concurrency", min=1, help="Max concurrent fetches to the same host"),
    per_host_min_gap_ms: int = typer.Option(150, "--per-host-min-gap-ms", min=0, help="Min gap in ms between requests to same host"),
    queue_when_full: str = typer.Option("block", "--queue-when-full", help='Queue policy when full: "block" or "drop_oldest"'),
    queue_maxsize: int = typer.Option(200, "--queue-maxsize", min=1, help="Queue max size"),
    captcha_mode: str = typer.Option("skip", "--captcha-mode", help='How to handle CAPTCHAs: "skip" or "manual"'),
    headless: bool = typer.Option(True, "--headless/--headed", help="Run browser headless or headed (headed required for manual)"),
    manual_captcha_timeout_ms: int = typer.Option(120000, "--manual-captcha-timeout-ms", help="Wait time for manual solve in ms"),
):
    """
    Fetch each URL concurrently with Playwright, extract links, and print to stdout.
    """
    from pathlib import Path
    import asyncio
    from .config import load_settings
    from .producer import PerHostLimiter, produce
    from .consumer import consume, STOP

    settings = load_settings()

    cleaned = _clean_path(url_file)
    p = Path(cleaned)
    if not p.exists() or not p.is_file():
        typer.echo(f"File not found: {cleaned}", err=True)
        raise typer.Exit(code=2)

    urls = _read_urls(p)
    if not urls:
        typer.echo("No URLs found.", err=True)
        raise typer.Exit(code=1)

    settings.global_max_inflight = global_max_inflight
    settings.per_host_max_concurrency = per_host_max_concurrency
    settings.per_host_min_gap_ms = per_host_min_gap_ms
    settings.queue_maxsize = queue_maxsize
    settings.queue_when_full = queue_when_full
    settings.captcha_mode = captcha_mode
    settings.headless = headless
    settings.manual_captcha_timeout_ms = manual_captcha_timeout_ms

    async def main_async():
        q: asyncio.Queue = asyncio.Queue(maxsize=settings.queue_maxsize)
        limiter = PerHostLimiter(settings.per_host_max_concurrency, settings.per_host_min_gap_ms)
        global_sem = asyncio.Semaphore(settings.global_max_inflight)

        async with PlaywrightFetcher(settings) as fetcher:
            tasks = [asyncio.create_task(consume(q, printer=print)) for _ in range(consumers)]
            await produce(
                urls, q, fetcher, limiter, global_sem,
                enqueue=lambda item: _enqueue_with_policy(q, item, settings.queue_when_full)
            )
            for _ in range(consumers):
                await q.put(STOP)
            await q.join()
            for t in tasks:
                await t

    import asyncio as _asyncio
    _asyncio.run(main_async())

app = cli_app

if __name__ == "__main__":
    app()