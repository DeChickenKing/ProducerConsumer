from pathlib import Path
from typer.testing import CliRunner

from link_extractor import main as cli
from link_extractor.producer import FetchResult

runner = CliRunner()


class DummyCtx:
    def __init__(self, result: FetchResult):
        self.result = result

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def fetch(self, url: str) -> FetchResult:
        return self.result


def test_cli_captcha_manual_headed_ok(tmp_path, monkeypatch):
    urlfile = tmp_path / "u.txt"
    urlfile.write_text("https://ok.test\n", encoding="utf-8")
    res = FetchResult(
        url="https://ok.test",
        ok=True,
        html="<a href='/x'>x</a>",
        status=200,
        error=None,
        fetched_at=0.0,
    )
    monkeypatch.setattr(cli, "PlaywrightFetcher", lambda *a, **k: DummyCtx(res))

    result = runner.invoke(
        cli.app,
        [
            "run",
            str(urlfile),
            "--consumers",
            "1",
            "--captcha-mode",
            "manual",
            "--headed",
        ],
    )
    assert result.exit_code == 0
    out = result.stdout.strip()
    assert "https://ok.test" in out and "https://ok.test/x" in out