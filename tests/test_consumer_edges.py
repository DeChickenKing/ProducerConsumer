from link_extractor.consumer import extract_links

def test_extract_links_respects_base_tag():
    html = "<head><base href='https://docs.example.com/guide/'></head><a href='../api'>API</a>"
    out = extract_links(html, "https://fallback.example.com/")
    assert out == ["https://docs.example.com/api"]

def test_extract_links_ignores_fragments_only():
    html = "<a href='#section1'>frag</a><a href='?q=1#z'>ok</a>"
    out = extract_links(html, "https://ex.com/x")
    assert out == ["https://ex.com/x?q=1#z"]

def test_extract_links_handles_malformed_and_empty():
    html = "<a href=''>e</a><a>nohref</a><a href='   '>spaces</a><a href='http://good'>g</a>"
    out = extract_links(html, "https://ex.com")
    assert out == ["http://good"]

def test_extract_links_unicode_and_percent_encoding():
    html = "<a href='/café'>c1</a><a href='/caf%C3%A9'>c2</a>"
    out = extract_links(html, "https://ex.com")
    # Both normalize to absolute; we don't force percent-decoding, so both appear
    assert out == ["https://ex.com/café", "https://ex.com/caf%C3%A9"]

def test_extract_links_no_links_returns_empty():
    out = extract_links("<html><body>hi</body></html>", "https://ex.com")
    assert out == []