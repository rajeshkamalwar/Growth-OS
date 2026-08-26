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


def robots(*, body: bytes = b"User-agent: *\nAllow: /\n") -> FetchedRobots:
    return FetchedRobots(
        requested_site_url="https://example.com/",
        robots_url="https://example.com/robots.txt",
        final_url="https://example.com/robots.txt",
        status_code=200,
        content_type="text/plain",
        body=body,
        redirect_chain=("https://example.com/robots.txt",),
    )


def html(body: str) -> FetchedHtml:
    return FetchedHtml(
        requested_url="https://example.com/",
        final_url="https://www.example.com/home",
        status_code=200,
        content_type="text/html",
        body=body,
        redirect_chain=("https://example.com/", "https://www.example.com/home"),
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
        assert site_url == "https://example.com"
        return robots()

    async def fetch_html(*, url: str) -> FetchedHtml:
        assert url == "https://example.com"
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
