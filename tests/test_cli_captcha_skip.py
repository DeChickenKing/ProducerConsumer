from pathlib import Path
from typer.testing import CliRunner

from link_extractor import main as cli
from link_extractor.producer import FetchResult

runner = CliRunner()


class DummyCtx:
    """Async context that mimics PlaywrightFetcher for skip mode."""

    def __init__(self, result: FetchResult):
        self.result = result

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def fetch(self, url: str) -> FetchResult:
        return self.result


def test_cli_captcha_skip_printer(tmp_path, monkeypatch):
    urlfile = tmp_path / "u.txt"
    urlfile.write_text("https://a.test\n", encoding="utf-8")
    res = FetchResult(
        url="https://a.test",
        ok=False,
        html=None,
        status=403,
        error="captcha detected (skipped)",
        fetched_at=0.0,
    )
    monkeypatch.setattr(cli, "PlaywrightFetcher", lambda *a, **k: DummyCtx(res))

    result = runner.invoke(cli.app, ["run", str(urlfile), "--consumers", "1"])
    assert result.exit_code == 0
    out = result.stdout.strip().splitlines()
    assert any("https://a.test" in line for line in out)
    assert any("ERROR: captcha detected (skipped)" in line for line in out)