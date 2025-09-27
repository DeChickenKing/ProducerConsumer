import asyncio
from pathlib import Path
from typer.testing import CliRunner

from link_extractor import main as cli
from link_extractor.fetchers import DummyFetcher, DummyPlan

runner = CliRunner()


class DummyCtx:
    def __init__(self, resmap):
        self.fetcher = DummyFetcher(resmap)

    async def __aenter__(self):
        return self.fetcher

    async def __aexit__(self, exc_type, exc, tb):
        return False


def test_cli_smoke_monkeypatched(tmp_path, monkeypatch):
    urlfile = tmp_path / "u.txt"
    urlfile.write_text("https://a.test\nhttps://b.test\n", encoding="utf-8")

    resmap = {
        "https://a.test": DummyPlan(url="https://a.test", html="<a href='/x'>x</a>"),
        "https://b.test": DummyPlan(url="https://b.test", html="<a href='/y'>y</a>"),
    }
    monkeypatch.setattr(cli, "PlaywrightFetcher", lambda *a, **k: DummyCtx(resmap))

    result = runner.invoke(cli.app, ["run", str(urlfile), "--consumers", "2"])
    assert result.exit_code == 0
    out = result.stdout.strip().splitlines()
    assert any("https://a.test" in line for line in out)
    assert any("https://b.test" in line for line in out)