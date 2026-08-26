from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from growth_os.acquisition import (
    FetchedHtml,
    FetchedRobots,
    HtmlFetchError,
    HtmlFetchErrorCode,
    RobotsFetchError,
    RobotsFetchErrorCode,
)
from growth_os.api.errors import install_error_handlers
from growth_os.api.onboarding_discovery import create_onboarding_discovery_router
from growth_os.robots.gate import evaluate_robots_gate


def robots_for(
    site_url: str = "https://example.com/", *, body: bytes = b"User-agent: *\nAllow: /\n"
) -> FetchedRobots:
    origin = site_url.rstrip("/")
    return FetchedRobots(
        requested_site_url=f"{origin}/",
        robots_url=f"{origin}/robots.txt",
        final_url=f"{origin}/robots.txt",
        status_code=200,
        content_type="text/plain",
        body=body,
        redirect_chain=(f"{origin}/robots.txt",),
    )


def robots(*, body: bytes = b"User-agent: *\nAllow: /\n") -> FetchedRobots:
    return robots_for(body=body)


def html_for(*, requested_url: str, final_url: str, body: str) -> FetchedHtml:
    return FetchedHtml(
        requested_url=requested_url,
        final_url=final_url,
        status_code=200,
        content_type="text/html",
        body=body,
        redirect_chain=(requested_url, final_url) if requested_url != final_url else (final_url,),
    )


def html(body: str) -> FetchedHtml:
    return html_for(
        requested_url="https://example.com/",
        final_url="https://www.example.com/home",
        body=body,
    )


async def client_for(*, robots_fetcher, html_fetcher) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(
        create_onboarding_discovery_router(
            robots_fetcher=robots_fetcher,
            robots_evaluator=evaluate_robots_gate,
            html_fetcher=html_fetcher,
        )
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def test_discovery_returns_only_bounded_defensible_fields_with_provenance() -> None:
    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        assert site_url in {"https://example.com/", "https://www.example.com/"}
        return robots_for(site_url)

    async def fetch_html(*, url: str) -> FetchedHtml:
        if url == "https://www.example.com/about":
            return html_for(requested_url=url, final_url=url, body="<h1>About Example</h1>")
        assert url == "https://example.com/"
        return html(
            """
            <html><head><title> Example &amp; Co | Trusted Widgets </title>
            <meta name="description" content="  Public widgets for careful teams.  ">
            <script>secretCustomerContent()</script></head><body>
            <h1>Example &amp; Co</h1><h1>Widgets that work</h1>
            <a href="https://linkedin.com/company/example">LinkedIn</a>
            <a href="/about#team">About us</a>
            <a href="https://evil.example/about">Not same origin</a>
            <a href="javascript:alert(1)">Unsafe</a>
            </body></html>
            """
        )

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "https://example.com"}
        )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "final_url",
        "title",
        "business_name_candidate",
        "meta_description",
        "h1s",
        "public_social_links",
        "important_same_origin_links",
        "business_context_candidates",
        "inspected_pages",
    }
    assert body["final_url"] == {
        "value": "https://www.example.com/home",
        "provenance": "acquisition final URL",
        "confidence": "high",
    }
    assert body["business_name_candidate"]["value"] == "Example & Co"
    assert body["business_name_candidate"]["confidence"] == "medium"
    assert [item["value"] for item in body["h1s"]] == ["Example & Co", "Widgets that work"]
    assert body["public_social_links"][0]["url"] == "https://linkedin.com/company/example"
    assert body["important_same_origin_links"][0]["url"] == "https://www.example.com/about"
    assert body["business_context_candidates"][0] == {
        "kind": "business_name",
        "value": "Example & Co",
        "source_url": "https://www.example.com/home",
        "provenance": "homepage h1[0]",
        "confidence": "medium",
        "evidence_type": "INFERRED",
    }
    assert body["inspected_pages"] == [
        "https://www.example.com/home",
        "https://www.example.com/about",
    ]
    serialized = response.text
    assert "secretCustomerContent" not in serialized
    assert "evil.example" not in serialized
    assert "javascript:" not in serialized


@pytest.mark.parametrize(
    ("error_code", "expected_code"),
    [
        (RobotsFetchErrorCode.INVALID_URL, "website_url_not_public"),
        (RobotsFetchErrorCode.DISALLOWED_ADDRESS, "website_url_not_public"),
        (RobotsFetchErrorCode.DNS_FAILURE, "website_discovery_denied"),
        (RobotsFetchErrorCode.TIMEOUT, "website_discovery_denied"),
    ],
)
async def test_robots_failures_are_customer_safe_and_fail_closed(
    error_code: RobotsFetchErrorCode, expected_code: str
) -> None:
    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        raise RobotsFetchError(error_code)

    async def unexpected_html(*, url: str) -> FetchedHtml:
        raise AssertionError("HTML acquisition must not run after robots denial")

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=unexpected_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "http://127.0.0.1/admin"}
        )

    assert response.status_code in {403, 422}
    assert response.json()["error"]["code"] == expected_code
    assert "127.0.0.1" not in response.text
    assert error_code.value not in response.text


async def test_explicit_robots_denial_prevents_html_fetch() -> None:
    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        return robots(body=b"User-agent: *\nDisallow: /\n")

    async def unexpected_html(*, url: str) -> FetchedHtml:
        raise AssertionError("HTML acquisition must not run")

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=unexpected_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "https://example.com"}
        )

    assert response.status_code == 403
    assert response.json() == {
        "error": {
            "code": "website_discovery_denied",
            "message": "This website does not allow automated homepage discovery.",
        }
    }


async def test_html_acquisition_failure_has_bounded_message() -> None:
    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        return robots()

    async def fetch_html(*, url: str) -> FetchedHtml:
        raise HtmlFetchError(HtmlFetchErrorCode.BODY_TOO_LARGE)

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "https://example.com"}
        )

    assert response.status_code == 422
    assert response.json()["error"] == {
        "code": "website_content_unsupported",
        "message": "We could not safely read this homepage.",
    }


async def test_request_schema_rejects_extra_or_oversized_customer_input() -> None:
    async def unexpected_robots(*, site_url: str) -> FetchedRobots:
        raise AssertionError("validation should run before acquisition")

    async def unexpected_html(*, url: str) -> FetchedHtml:
        raise AssertionError("validation should run before acquisition")

    async for client in client_for(robots_fetcher=unexpected_robots, html_fetcher=unexpected_html):
        extra = await client.post(
            "/api/v1/onboarding/discover",
            json={"website_url": "https://example.com", "persist": True},
        )
        oversized = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "x" * 2049}
        )

    assert extra.status_code == 422
    assert oversized.status_code == 422
    assert extra.json()["error"]["code"] == "validation_error"


@pytest.mark.parametrize(
    ("customer_input", "normalized"),
    [
        ("example.com", "https://example.com/"),
        ("www.example.com", "https://www.example.com/"),
        ("http://example.com", "http://example.com/"),
        ("https://example.com/about", "https://example.com/about"),
    ],
)
async def test_discovery_normalizes_bare_and_explicit_public_urls(
    customer_input: str, normalized: str
) -> None:
    calls: list[tuple[str, str]] = []

    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        calls.append(("robots", site_url))
        return robots_for(site_url)

    async def fetch_html(*, url: str) -> FetchedHtml:
        calls.append(("html", url))
        return html_for(requested_url=url, final_url=url, body="<title>Example Co</title>")

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": customer_input}
        )

    assert response.status_code == 200
    assert calls == [("robots", normalized), ("html", normalized)]


@pytest.mark.parametrize(
    "customer_input",
    [
        "https://",
        "ftp://example.com",
        "https://user:secret@example.com",
        "example com",
        "//example.com",
        "http://example.com:8080",
    ],
)
async def test_discovery_rejects_malformed_or_unsafe_url_shapes(customer_input: str) -> None:
    async def unexpected_robots(*, site_url: str) -> FetchedRobots:
        raise AssertionError("invalid input must not reach acquisition")

    async def unexpected_html(*, url: str) -> FetchedHtml:
        raise AssertionError("invalid input must not reach acquisition")

    async for client in client_for(
        robots_fetcher=unexpected_robots, html_fetcher=unexpected_html
    ):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": customer_input}
        )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "website_url_not_public"
    assert customer_input not in response.text


async def test_discovery_crawls_only_bounded_relevant_same_origin_homepage_links() -> None:
    html_calls: list[str] = []

    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        assert site_url == "https://example.com/"
        return robots_for(site_url)

    async def fetch_html(*, url: str) -> FetchedHtml:
        html_calls.append(url)
        if url == "https://example.com/":
            return html_for(
                requested_url=url,
                final_url=url,
                body="""
                <title>Example Co</title><meta name="description" content="Reliable widgets.">
                <a href="/about">About</a><a href="/services">Services</a>
                <a href="/products">Products</a><a href="/solutions">Solutions</a>
                <a href="/pricing">Pricing</a><a href="/contact">Contact</a>
                <a href="/blog">Blog</a><a href="https://other.example/about">Other</a>
                """,
            )
        slug = url.rsplit("/", 1)[-1]
        return html_for(
            requested_url=url,
            final_url=url,
            body=(
                f'<title>{slug.title()} | Example Co</title>'
                f'<meta name="description" content="Observed {slug} information.">'
                f'<h1>{slug.title()}</h1><a href="/{slug}/deeper">Do not crawl</a>'
            ),
        )

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "example.com"}
        )

    assert response.status_code == 200
    assert html_calls == [
        "https://example.com/",
        "https://example.com/about",
        "https://example.com/services",
        "https://example.com/products",
        "https://example.com/solutions",
    ]
    assert response.json()["inspected_pages"] == html_calls
    assert all("deeper" not in url for url in html_calls)
    candidates = response.json()["business_context_candidates"]
    assert any(
        item["kind"] == "offering"
        and item["value"] == "Services"
        and item["source_url"] == "https://example.com/services"
        and item["evidence_type"] == "INFERRED"
        for item in candidates
    )


async def test_redirected_homepage_uses_final_origin_robots_and_rejects_other_origins() -> None:
    robots_calls: list[str] = []
    html_calls: list[str] = []

    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        robots_calls.append(site_url)
        return robots_for(site_url)

    async def fetch_html(*, url: str) -> FetchedHtml:
        html_calls.append(url)
        if url == "https://example.com/":
            return html_for(
                requested_url=url,
                final_url="https://www.example.com/",
                body=(
                    '<title>Example Co</title><a href="/about">About</a>'
                    '<a href="https://example.com/services">Old origin</a>'
                ),
            )
        return html_for(requested_url=url, final_url=url, body="<h1>About Example Co</h1>")

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "example.com"}
        )

    assert response.status_code == 200
    assert robots_calls == ["https://example.com/", "https://www.example.com/"]
    assert html_calls == ["https://example.com/", "https://www.example.com/about"]


async def test_redirected_homepage_is_rejected_when_final_origin_robots_denies_target() -> None:
    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        if site_url == "https://www.example.com/":
            return robots_for(site_url, body=b"User-agent: *\nDisallow: /private\n")
        return robots_for(site_url)

    async def fetch_html(*, url: str) -> FetchedHtml:
        return html_for(
            requested_url=url,
            final_url="https://www.example.com/private",
            body='<meta name="description" content="Must not be returned.">',
        )

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "example.com"}
        )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "website_discovery_denied"
    assert "Must not be returned" not in response.text


async def test_each_target_path_requires_robots_authorization_and_denials_are_skipped() -> None:
    html_calls: list[str] = []

    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        return robots_for(
            site_url, body=b"User-agent: *\nAllow: /\nDisallow: /pricing\n"
        )

    async def fetch_html(*, url: str) -> FetchedHtml:
        html_calls.append(url)
        if url.endswith("/"):
            return html_for(
                requested_url=url,
                final_url=url,
                body='<a href="/pricing">Pricing</a><a href="/contact">Contact</a>',
            )
        return html_for(requested_url=url, final_url=url, body="<h1>Contact</h1>")

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "example.com"}
        )

    assert response.status_code == 200
    assert html_calls == ["https://example.com/", "https://example.com/contact"]
    assert "https://example.com/pricing" not in response.json()["inspected_pages"]


async def test_unavailable_secondary_page_is_skipped_without_losing_homepage_context() -> None:
    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        return robots_for(site_url)

    async def fetch_html(*, url: str) -> FetchedHtml:
        if url.endswith("/about"):
            raise HtmlFetchError(HtmlFetchErrorCode.TIMEOUT)
        if url.endswith("/"):
            return html_for(
                requested_url=url,
                final_url=url,
                body=(
                    '<meta name="description" content="Reliable widgets.">'
                    '<a href="/about">About</a><a href="/services">Services</a>'
                ),
            )
        return html_for(requested_url=url, final_url=url, body="<h1>Widget Consulting</h1>")

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "example.com"}
        )

    assert response.status_code == 200
    assert response.json()["inspected_pages"] == [
        "https://example.com/",
        "https://example.com/services",
    ]
    assert any(
        item["value"] == "Reliable widgets."
        for item in response.json()["business_context_candidates"]
    )


async def test_weak_generic_metadata_is_observed_but_not_promoted_to_a_business_name() -> None:
    async def fetch_robots(*, site_url: str) -> FetchedRobots:
        return robots_for(site_url)

    async def fetch_html(*, url: str) -> FetchedHtml:
        return html_for(
            requested_url=url,
            final_url=url,
            body=(
                "<title>Home</title><h1>Welcome</h1>"
                '<meta name="description" content="Welcome to our website.">'
            ),
        )

    async for client in client_for(robots_fetcher=fetch_robots, html_fetcher=fetch_html):
        response = await client.post(
            "/api/v1/onboarding/discover", json={"website_url": "example.com"}
        )

    assert response.status_code == 200
    body = response.json()
    assert body["business_name_candidate"] is None
    assert not any(item["kind"] == "business_name" for item in body["business_context_candidates"])
    assert {
        "kind": "business_description",
        "value": "Welcome to our website.",
        "source_url": "https://example.com/",
        "provenance": "homepage meta description",
        "confidence": "low",
        "evidence_type": "OBSERVED",
    } in body["business_context_candidates"]
