import pytest

from link_extractor.producer import is_http_url, canonicalize_url, get_host


@pytest.mark.parametrize(
    "value,expected",
    [
        ("http://example.com", True),
        ("https://example.com", True),
        (" HTTP://EXAMPLE.COM ", True),
        ("ftp://example.com", False),
        ("mailto:user@example.com", False),
        ("javascript:alert(1)", False),
        ("", False),
        ("   ", False),
        (None, False),
    ],
)
def test_is_http_url(value, expected):
    assert is_http_url(value) is expected


@pytest.mark.parametrize(
    "original,expected_host",
    [
        ("http://Example.COM/path", "example.com"),
        ("https://Sub.Domain.EXAMPLE.com", "sub.domain.example.com"),
        ("  https://EXAMPLE.com:8080/x ", "example.com"),
        ("not a url", ""),
        ("mailto:user@example.com", ""),
        ("", ""),
        ("   ", ""),
    ],
)
def test_get_host(original, expected_host):
    assert get_host(original) == expected_host


@pytest.mark.parametrize(
    "original,expected",
    [
        ("http://Example.COM/Path", "http://example.com/Path"),
        ("  https://EXAMPLE.com:443/a?Q=1#Frag ", "https://example.com:443/a?Q=1#Frag"),
        ("ftp://EXAMPLE.com/file", "ftp://example.com/file"),
        ("mailto:user@example.com", "mailto:user@example.com"),
        ("javascript:alert(1)", "javascript:alert(1)"),
        ("not a url", "not a url"),
        ("   simple  ", "simple"),
        ("", ""),
    ],
)
def test_canonicalize_url(original, expected):
    assert canonicalize_url(original) == expected


def test_canonicalize_url_strips_quotes_and_invisibles():
    messy = " \ufeff'https://WWW.PYTHON.ORG'\n"
    out = canonicalize_url(messy)
    assert out == "https://www.python.org"
    assert is_http_url(out) is True


def test_is_http_url_accepts_clean_https():
    assert is_http_url("https://example.com")