# Simple Producer/Consumer Web Link Extractor (Playwright)

## Quick start:

```powershell
# Windows PowerShell
python -m venv venv
.\venv\Scripts\Activate.ps1   # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
pip install -r requirements.txt
playwright install

$env:PYTHONPATH="src"
"https://example.com"    | Set-Content urls.txt
"https://www.python.org" | Add-Content  urls.txt
python -m link_extractor.main urls.txt --consumers 3
```

## What it does
- Producer fetches HTML concurrently via Playwright (with polite per-host limits).
- Consumer parses `<a href>` links via BeautifulSoup / lxml.
- Outputs links grouped by source URL to stdout.

## Config & CLI overrides
Available flags (override defaults):
--global-max-inflight (total concurrent fetches)  
--per-host-max-concurrency (parallel fetches per host)  
--per-host-min-gap-ms (min spacing between request waves to same host)  
--queue-maxsize (bounded result queue)  
--queue-when-full (block | drop_oldest)  
--consumers (number of consumer workers)

## Error isolation
One bad URL doesn’t stop others; failures emit:
```
ERROR: <reason>
```
for that specific URL.

## Tests

```powershell
pytest -q                     # fast unit tests (no browser)
$env:RUN_PLAYWRIGHT_TESTS="1" # optional
pytest -q tests/test_playwright_fetcher.py
```

## Notes
- Respect site ToS; rate limits help avoid bans.
- For JS-heavy pages, Playwright handles rendering.
- This project is intentionally minimal and modular for interview review.
- CAPTCHAs / bot challenges: this tool does **not** bypass CAPTCHAs (yet). It detects and either:
  - `--captcha-mode skip` (default): mark the URL as error and continue.
  - `--captcha-mode manual --headed`: pause long enough for a human to complete the challenge, then continue.


## License
MIT