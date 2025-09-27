import pytest
from link_extractor.consumer import extract_links

def test_extract_links_large_and_duplicates():
    # Build a large HTML string: 1k links with lots of duplicates and bad schemes
    good = [f"/item/{i}" for i in range(200)]
    # Duplicate each good link 5 times, plus mix in mailto/javascript/data
    chunks = []
    for href in good:
        chunks.append(f"<a href='{href}'>ok</a>")
        chunks.append(f"<a href='{href}'>dup1</a>")
        chunks.append(f"<a href='mailto:a@b'>m</a>")
        chunks.append(f"<a href='javascript:alert(1)'>js</a>")
        chunks.append(f"<a href='data:text/plain,hi'>data</a>")
        chunks.append(f"<a href='{href}'>dup2</a>")
    html = "\n".join(chunks)

    out = extract_links(html, "https://example.com/base/")

    # Should dedupe to exactly the 200 absolute links
    assert len(out) == 200
    assert out[0].startswith("https://example.com/")
    # Order preserved by first-seen rule
    assert out[0] == "https://example.com/item/0"
    assert out[-1] == "https://example.com/item/199"