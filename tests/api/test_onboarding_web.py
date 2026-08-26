from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from growth_os.db.base import Base
from growth_os.main import create_app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    app = create_app(
        readiness_probe=_ready,
        session_factory=async_sessionmaker(engine, expire_on_commit=False),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as api:
        yield api
    await engine.dispose()


async def _ready() -> None:
    return None


async def test_onboarding_shell_is_semantic_and_hardened(client: AsyncClient) -> None:
    response = await client.get("/onboarding")
    assert response.status_code == 200
    assert response.headers["content-security-policy"].startswith("default-src 'self'")
    assert response.headers["x-frame-options"] == "DENY"
    assert '<link rel="icon" href="data:,">' in response.text
    assert '<main id="main">' in response.text
    assert response.text.count('<section class="step"') == 5
    assert 'id="step-panel" class="panel" aria-labelledby="step-title-0"' in response.text
    assert response.text.count('id="step-title-') == 5
    assert "Analyze my business" in response.text
    assert "I don't have a website" in response.text
    assert "Here’s what Growth OS learned" in response.text
    assert 'type="text" inputmode="url"' in response.text
    assert "Observed" in response.text
    assert "Inferred" in response.text
    assert "Value proposition or positioning" in response.text
    assert "Target audience" in response.text
    assert "Locations or markets" in response.text
    assert "Contact, social, and important pages" in response.text
    assert "Add a link" in response.text
    assert 'id="goal-search" type="search"' in response.text
    assert '<select id="objective" required>' in response.text
    assert '<option value="LEAD_GENERATION">Lead generation</option>' in response.text
    assert '<option value="GEO_AI_VISIBILITY">GEO / AI visibility</option>' in response.text
    assert '<option value="AUTHORITY_BACKLINKS">Authority and backlinks</option>' in response.text
    assert '<option value="OTHER">Other</option>' in response.text
    assert 'textarea id="objective"' not in response.text
    assert "Growth OS is paused" in response.text
    assert "does not grant permission" in response.text
    assert "X-Tenant-ID" not in response.text
    assert "UUID" not in response.text


async def test_root_entry_uses_saved_workspace_to_choose_customer_destination(
    client: AsyncClient,
) -> None:
    page = await client.get("/")
    javascript = await client.get("/entry.js")

    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    assert "Opening your workspace" in page.text
    assert javascript.status_code == 200
    assert "growth-os-onboarding-context" in javascript.text
    assert "onboarding-status" in javascript.text
    assert "is_foundation_complete" in javascript.text
    assert 'window.location.replace("/dashboard")' in javascript.text
    assert 'window.location.replace("/onboarding")' in javascript.text


async def test_workspace_shell_does_not_fetch_tenant_wide_approvals_or_activity(
    client: AsyncClient,
) -> None:
    javascript = await client.get("/app.js")

    assert javascript.status_code == 200
    assert "/action-proposals?" not in javascript.text
    assert "/audit-events?" not in javascript.text
    assert "AUTH REQUIRED" in javascript.text
    assert (
        "Approval actions will be enabled after secure user authentication is configured."
        in javascript.text
    )
    assert "Tenant-wide proposals are deliberately not fetched" in javascript.text
    assert "Tenant-wide audit events are deliberately not fetched" in javascript.text


async def test_shared_saas_pages_use_only_truthful_workspace_requests(
    client: AsyncClient,
) -> None:
    javascript = (await client.get("/app.js")).text

    for route in (
        "/dashboard",
        "/opportunities",
        "/activity",
        "/approvals",
        "/reports",
        "/integrations",
        "/settings",
    ):
        response = await client.get(route)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]

    assert 'page==="opportunities"){body=await api(endpoint("/monitoring-cycles"))' in javascript
    assert 'page==="orchestrator"){body=await api(endpoint("/monitoring-cycles"))' in javascript
    assert 'api(endpoint("/monitoring-cycles"),{method:"POST"})' in javascript
    assert "Run monitoring cycle" in javascript
    assert 'api(endpoint("/dashboard"))' in javascript
    assert 'api(endpoint("/reports"))' in javascript
    assert 'api(endpoint("/reports"),{method:"POST"})' in javascript
    assert "Generate current report" in javascript
    assert "Evidence details" in javascript
    assert "LOCAL ONLY" in javascript
    assert "NOT CONNECTED" in javascript
    assert "SETUP REQUIRED" in javascript
    assert "attempts to connect an external account" in javascript
    assert 'LEAD_GENERATION:"Lead generation"' in javascript
    assert 'approval_required:"Ask before every action"' in javascript
    assert 'a.href="/onboarding"' in javascript


async def test_onboarding_assets_are_local_and_available(client: AsyncClient) -> None:
    css = await client.get("/onboarding.css")
    javascript = await client.get("/onboarding.js")
    assert css.status_code == 200
    assert javascript.status_code == 200
    assert 'customGoal.required = code === "OTHER"' in javascript.text
    assert "prefers-reduced-motion" in css.text
    assert "@media(max-width:767px)" in css.text
    assert ".actions{position:static" in css.text
    assert "textContent" in javascript.text
    assert "innerHTML" not in javascript.text
    assert "Competitors cannot be removed" not in javascript.text
    assert "/api/v1/onboarding/discover" in javascript.text
    assert "Website suggestions are ready. Nothing has been saved yet." in javascript.text
    assert "autonomySummary" in javascript.text
    assert " — ${detail}" in javascript.text
    assert 'setAttribute("aria-labelledby", `step-title-${step}`)' in javascript.text
    assert "business_context_candidates" in javascript.text
    assert "evidence_type" in javascript.text
    assert "confidence" in javascript.text
    assert "provenance" in javascript.text
    assert 'target_audience:nullable("target-audience")' in javascript.text
    assert 'locations_markets:nullable("locations-markets")' in javascript.text
    assert "positioning:positioningValue()" in javascript.text
    assert "showError(failure.message, analyze)" in javascript.text
    assert "if (action) await action()" in javascript.text


async def test_website_intelligence_page_is_customer_facing_and_safe(client: AsyncClient) -> None:
    page = await client.get("/website-intelligence")
    css = await client.get("/website-intelligence.css")
    javascript = await client.get("/website-intelligence.js")

    assert page.status_code == 200
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert page.headers["referrer-policy"] == "no-referrer"
    assert page.headers["x-content-type-options"] == "nosniff"
    assert page.headers["x-frame-options"] == "DENY"
    assert css.status_code == 200
    assert javascript.status_code == 200
    assert "See what needs attention" in page.text
    assert "No network crawl runs and no website changes are made." in page.text
    assert "Search Console, GA4, and SERP data remain marked unavailable" in page.text
    assert 'role="alert"' in page.text
    assert 'aria-live="polite"' in page.text
    assert "textContent" in javascript.text
    assert "innerHTML" not in javascript.text
    assert "website-analyses" in javascript.text
    assert "No website changes were made" in javascript.text


async def test_all_customer_pages_share_security_headers_and_accessible_controls(
    client: AsyncClient,
) -> None:
    for route in (
        "/geo-intelligence",
        "/social-strategy",
        "/authority-opportunities",
        "/growth-orchestrator",
    ):
        response = await client.get(route)
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"

    orchestrator = await client.get("/growth-orchestrator")
    assert "Tenant ID" not in orchestrator.text
    assert "Workspace ID" not in orchestrator.text
    assert "Growth OS requires JavaScript" in orchestrator.text

    dashboard_css = await client.get("/dashboard.css")
    assert "grid-template-columns:repeat(12,minmax(0,1fr))" in dashboard_css.text
    assert ".metric>*{min-width:0}" in dashboard_css.text
