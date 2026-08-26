import pytest

from growth_os.api.onboarding_discovery import (
    _normalize_website_url,
    _page_role,
    _safe_public_link,
)


@pytest.mark.parametrize(
    ("raw_url", "expected"),
    [
        ("example.com", "https://example.com/"),
        ("www.example.com/path#team", "https://www.example.com/path"),
        ("HTTP://EXAMPLE.COM", "http://example.com/"),
        ("https://example.com:443/pricing?plan=pro", "https://example.com/pricing?plan=pro"),
    ],
)
def test_normalize_website_url_accepts_only_canonical_http_shapes(
    raw_url: str, expected: str
) -> None:
    assert _normalize_website_url(raw_url) == expected


@pytest.mark.parametrize(
    "raw_url",
    ["", "//example.com", "ftp://example.com", "https://user@example.com", "example com"],
)
def test_normalize_website_url_rejects_ambiguous_or_credentialed_shapes(raw_url: str) -> None:
    with pytest.raises(ValueError, match="invalid website URL"):
        _normalize_website_url(raw_url)


def test_relevant_page_classification_is_explicit_and_links_drop_fragments() -> None:
    assert _page_role("https://example.com/company", "About us") == "about"
    assert _page_role("https://example.com/blog/services-update", "News") is None
    assert (
        _safe_public_link("/solutions#enterprise", "https://example.com/")
        == "https://example.com/solutions"
    )
    assert _safe_public_link("javascript:alert(1)", "https://example.com/") is None
