import re
from link_extractor.config import default_user_agents

def test_user_agents_nonempty_and_varied():
    uas = default_user_agents()
    assert len(uas) >= 5
    assert all(isinstance(ua, str) and ua.strip() for ua in uas)
    assert any("Chrome" in ua for ua in uas)
    assert any("Firefox" in ua for ua in uas)
    assert any("Safari" in ua for ua in uas)

def test_user_agents_no_duplicates():
    uas = default_user_agents()
    assert len(uas) == len(set(uas))

def test_user_agents_have_browser_tokens():
    uas = default_user_agents()
    token_re = re.compile(r"(Mozilla|AppleWebKit|Chrome|Safari|Firefox|Edg)")
    for ua in uas:
        assert token_re.search(ua), f"UA string looks invalid: {ua}"