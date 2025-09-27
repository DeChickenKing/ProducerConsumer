"""
Central configuration objects for the producer/consumer pipeline.
"""
from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel


def default_user_agents() -> List[str]:
    """
    Curated list of common User-Agent strings.
    Why rotate?
      - Some sites return different HTML for different browsers/devices.
      - Rotation makes scraping less brittle and helps spot edge cases.
      - This is *not* a CAPTCHA bypass, just standard good practice.
    """
    return [
        # --- Desktop ---
        # Chrome Win
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        # Chrome Mac
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        # Firefox Win
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
        # Firefox Linux
        "Mozilla/5.0 (X11; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0",
        # Safari Mac
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5_2) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
        # Edge Win
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",

        # --- Mobile ---
        # iPhone Safari
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
        # Android Chrome
        "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36",
        # Android Samsung Browser
        "Mozilla/5.0 (Linux; Android 13; SAMSUNG SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/23.0 Chrome/123.0.0.0 Mobile Safari/537.36",
    ]


class Settings(BaseModel):
    # Browser / fetch
    headless: bool = True
    timeout_ms: int = 15_000
    page_timeout_ms: int = 15_000  # compat alias used by PlaywrightFetcher
    wait_until: str = "networkidle"   # "load" | "domcontentloaded" | "networkidle"
    retries: int = 2
    backoff_base: float = 0.5         # seconds (base) for exponential backoff

    # Concurrency & politeness
    global_max_inflight: int = 10
    per_host_max_concurrency: int = 2
    per_host_min_gap_ms: int = 150

    # Queue policy
    queue_maxsize: int = 200
    queue_when_full: str = "block"    # "block" | "drop_oldest"

    # UA rotation
    user_agents: Optional[List[str]] = None

    # Bot challenge handling
    captcha_mode: str = "skip"                 # "skip" | "manual"
    manual_captcha_timeout_ms: int = 120_000   # 2 minutes


def _normalize_timeouts(s: Settings) -> None:
    # keep both names consistent; prefer explicit page_timeout_ms if set differently
    if s.page_timeout_ms and s.page_timeout_ms != s.timeout_ms:
        s.timeout_ms = s.page_timeout_ms
    else:
        s.page_timeout_ms = s.timeout_ms


def load_settings() -> Settings:
    """
    Return a Settings instance populated with defaults.
    If user_agents is None, fill it using default_user_agents().
    """
    s = Settings()
    if not s.user_agents:
        s.user_agents = default_user_agents()
    _normalize_timeouts(s)
    return s