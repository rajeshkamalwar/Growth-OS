from growth_os.db.models import SeoFindingSeverity
from growth_os.seo import PageInput, analyze_pages


def test_analysis_is_deterministic_prioritized_and_truthful_about_unknown_sources() -> None:
    pages = (
        PageInput(
            url="https://example.com/",
            html="""<html><head><title>Short</title></head><body>
            <h1>Home</h1><a href='/missing'>Missing</a><a href='/about'>About</a>
            </body></html>""",
        ),
        PageInput(
            url="https://example.com/about",
            html="""<html lang='en'><head>
            <title>About Example Company and Its Useful Services</title>
            <meta name='description' content='A clear description.'>
            <link rel='canonical' href='https://example.com/about'></head>
            <body><h1>About</h1></body></html>""",
        ),
        PageInput(url="https://example.com/gone", html="", status_code=404),
    )

    first = analyze_pages(site_url="https://example.com", pages=pages)
    second = analyze_pages(site_url="https://example.com", pages=pages)

    assert first == second
    assert first.health_score < 100
    assert first.summary["pages_observed"] == 3
    assert first.summary["source_status"] == {
        "website_html": "available",
        "search_console": "unavailable",
        "ga4": "unavailable",
        "serp": "unavailable",
    }
    assert first.findings[0].severity is SeoFindingSeverity.HIGH
    assert any(item.title == "Page returns HTTP 404" for item in first.findings)
    unknown = next(item for item in first.findings if item.category == "internal_links")
    assert unknown.evidence["availability"] == "unknown"
    assert "not broken" in unknown.explanation


def test_analysis_rejects_cross_origin_unbounded_and_invalid_inputs() -> None:
    valid = PageInput(url="https://example.com/", html="<html></html>")
    try:
        analyze_pages(
            site_url="https://example.com", pages=(PageInput("https://other.example/", ""),)
        )
    except ValueError as error:
        assert str(error) == "every page must use the connected site's origin"
    else:
        raise AssertionError("cross-origin page was accepted")

    for pages in ((), tuple(valid for _ in range(26))):
        try:
            analyze_pages(site_url="https://example.com", pages=pages)
        except ValueError as error:
            assert "between 1 and 25" in str(error)
        else:
            raise AssertionError("invalid page count was accepted")
