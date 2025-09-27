import pytest

from link_extractor.playwright_fetcher import captcha_detected


class DummyPage:
    def __init__(self, html: str):
        self.html = html

    async def query_selector(self, sel: str):
        token = None
        sl = sel.lower()
        if "captcha" in sl:
            token = "captcha"
        elif "challenge" in sl:
            token = "challenge"
        if token and token in self.html.lower():
            return object()
        return None


@pytest.mark.asyncio
async def test_captcha_detected_true():
    page = DummyPage("<div id='captcha-box'></div>")
    assert await captcha_detected(page) is True


@pytest.mark.asyncio
async def test_captcha_detected_false():
    page = DummyPage("<div>normal content</div>")
    assert await captcha_detected(page) is False