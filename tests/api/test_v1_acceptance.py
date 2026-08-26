from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from growth_os.acquisition import FetchedRobots, RobotsFetchErrorCode
from growth_os.db.base import Base
from growth_os.main import create_app
from growth_os.robots import (
    CachedRobotsOutcome,
    RobotsCacheSelectionReason,
    RobotsGateReason,
    evaluate_robots_gate,
    select_cached_robots,
)


@pytest.fixture
async def client_db() -> AsyncIterator[tuple[AsyncClient, async_sessionmaker]]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    app = create_app(readiness_probe=_ready, session_factory=factory)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, factory
    await engine.dispose()


async def _ready() -> None:
    return None


async def _customer(client: AsyncClient, name: str) -> tuple[str, str, str, dict[str, str]]:
    tenant = (await client.post("/api/v1/tenants", json={"name": name})).json()
    tenant_id = tenant["id"]
    headers = {"X-Tenant-ID": tenant_id}
    workspace = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Main"}
        )
    ).json()
    workspace_id = workspace["id"]
    assert (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/business-profile",
            headers=headers,
            json={
                "company_name": "Acme",
                "business_description": "Planning software for small teams",
                "products_services": "A collaborative planning workspace",
                "target_audience": "operations leaders at small teams",
                "locations_markets": "United States",
                "positioning": "Practical planning without enterprise complexity",
                "brand_voice": "clear and helpful",
            },
        )
    ).status_code in {200, 201}
    assert (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/primary-growth-goal",
            headers=headers,
            json={
                "objective": "Increase qualified product demos",
                "success_definition": "More relevant demo requests",
            },
        )
    ).status_code in {200, 201}
    assert (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/autonomy-policy",
            headers=headers,
            json={"level": "low_risk_auto", "is_paused": False},
        )
    ).status_code in {200, 201}
    site = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/sites",
            headers=headers,
            json={"workspace_id": workspace_id, "name": "Website", "url": "https://example.com"},
        )
    ).json()
    connector = await client.post(
        f"/api/v1/tenants/{tenant_id}/connector-statuses",
        headers=headers,
        json={"workspace_id": workspace_id, "site_id": site["id"], "kind": "gsc"},
    )
    assert connector.status_code == 201
    assert connector.json()["workspace_id"] == workspace_id
    assert connector.json()["site_id"] == site["id"]
    assert connector.json()["kind"] == "gsc"
    assert connector.json()["status"] == "not_configured"
    return tenant_id, workspace_id, site["id"], headers


@pytest.mark.anyio
async def test_v1_local_acceptance_flow_dedupe_pause_reporting_and_boundaries(
    client_db: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = client_db
    tenant_id, workspace_id, site_id, headers = await _customer(client, "One")
    other_tenant, _, _, other_headers = await _customer(client, "Two")
    base = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}"

    empty = await client.get(f"{base}/dashboard", headers=headers)
    assert empty.status_code == 200
    assert empty.json()["evidence_quality"]["unknowns"]

    website_payload = {
        "site_id": site_id,
        "pages": [
            {
                "url": "https://example.com/",
                "html": (
                    "<html><head><title>Home</title><meta name='robots' content='noindex'>"
                    "</head><body><h1>Home</h1><a href='/unknown'>More</a></body></html>"
                ),
            },
            {"url": "https://example.com/broken", "html": "", "status_code": 404},
        ],
    }
    website = await client.post(f"{base}/website-analyses", headers=headers, json=website_payload)
    repeated_website = await client.post(
        f"{base}/website-analyses", headers=headers, json=website_payload
    )
    assert website.status_code == 201
    assert website.json()["summary"]["source_status"]["ga4"] == "unavailable"
    assert repeated_website.json()["id"] == website.json()["id"]
    assert repeated_website.json()["deduplicated"] is True

    cross_origin = await client.post(
        f"{base}/website-analyses",
        headers=headers,
        json={"site_id": site_id, "pages": [{"url": "https://evil.example/", "html": ""}]},
    )
    assert cross_origin.status_code == 422
    assert cross_origin.json()["error"]["code"] == "invalid_observation"

    robots = FetchedRobots(
        "https://example.com/",
        "https://example.com/robots.txt",
        "https://example.com/robots.txt",
        200,
        "text/plain",
        b"User-agent: *\nDisallow: /private\n",
        ("https://example.com/robots.txt",),
    )
    robots_block = evaluate_robots_gate(
        fetched_robots=robots, fetch_error_code=None, target_path="/private/page"
    )
    robots_timeout = evaluate_robots_gate(
        fetched_robots=None,
        fetch_error_code=RobotsFetchErrorCode.TIMEOUT,
        target_path="/private/page",
    )
    stale_cache = select_cached_robots(
        cached_outcome=CachedRobotsOutcome(datetime.now(UTC) - timedelta(days=2), robots),
        now=datetime.now(UTC),
    )
    assert robots_block.reason is RobotsGateReason.ACCESS and robots_block.allowed is False
    assert (
        robots_timeout.reason is RobotsGateReason.FETCH_UNREACHABLE
        and robots_timeout.allowed is False
    )
    assert stale_cache.reason is RobotsCacheSelectionReason.REFRESH_REQUIRED

    geo_payload = {
        "brand_name": "Acme",
        "competitors": ["OtherCo"],
        "observations": [
            {
                "prompt": "best tools",
                "response_text": "OtherCo is cited often.",
                "provider": "cached",
                "citations": ["https://example.org/report"],
            },
            {
                "prompt": "acme planning",
                "response_text": "Acme helps teams plan.",
                "provider": "cached",
            },
        ],
    }
    geo = await client.post(f"{base}/geo-analyses", headers=headers, json=geo_payload)
    repeated_geo = await client.post(f"{base}/geo-analyses", headers=headers, json=geo_payload)
    assert geo.status_code == 201
    assert geo.json()["summary"]["source_status"]["live_ai_access"] == "unavailable"
    assert repeated_geo.json()["id"] == geo.json()["id"]
    assert repeated_geo.json()["deduplicated"] is True

    performance_payload = {
        "provider": "fixture-linkedin",
        "external_key": "post-123",
        "channel": "linkedin",
        "observed_on": "2026-08-22",
        "metrics": {"engagement": 8, "clicks": 4},
    }
    performance = await client.post(
        f"{base}/social-performance", headers=headers, json=performance_payload
    )
    repeated_performance = await client.post(
        f"{base}/social-performance", headers=headers, json=performance_payload
    )
    assert performance.status_code == 201
    assert repeated_performance.json()["id"] == performance.json()["id"]
    assert repeated_performance.json()["deduplicated"] is True
    bad_performance = await client.post(
        f"{base}/social-performance",
        headers=headers,
        json={**performance_payload, "external_key": "bad", "metrics": {"engagement": -1}},
    )
    assert bad_performance.status_code == 422

    social = await client.post(
        f"{base}/social-strategies",
        headers=headers,
        json={"channels": ["LinkedIn", "X"], "calendar_start": "2026-08-24"},
    )
    assert social.status_code == 201
    assert social.json()["strategy"]["publishing_status"] == "not_connected_or_authorized"
    draft_id = social.json()["drafts"][0]["id"]
    direct_approval = await client.patch(
        f"{base}/social-drafts/{draft_id}/status", headers=headers, json={"status": "approved"}
    )
    assert direct_approval.status_code == 409
    assert (
        await client.patch(
            f"{base}/social-drafts/{draft_id}/status", headers=headers, json={"status": "in_review"}
        )
    ).status_code == 200
    assert (
        await client.patch(
            f"{base}/social-drafts/{draft_id}/status", headers=headers, json={"status": "approved"}
        )
    ).status_code == 200

    backlink_payload = {
        "provider": "fixture-ahrefs",
        "external_key": "row-1",
        "observed_on": "2026-08-22",
        "observed": True,
        "payload": {
            "referring_domain": "links.example",
            "opportunity_type": "broken_link",
            "movement": "lost",
            "authority_score": 72,
            "relevance_score": 88,
            "target_url": "https://example.com/guide",
        },
    }
    bad_backlink = await client.post(
        f"{base}/backlink-evidence",
        headers=headers,
        json={
            "provider": "fixture",
            "external_key": "bad",
            "observed_on": "2026-08-22",
            "payload": {"authority_score": 1},
        },
    )
    assert bad_backlink.status_code == 422
    backlink = await client.post(
        f"{base}/backlink-evidence", headers=headers, json=backlink_payload
    )
    repeated_backlink = await client.post(
        f"{base}/backlink-evidence", headers=headers, json=backlink_payload
    )
    assert backlink.status_code == 201
    assert repeated_backlink.json()["id"] == backlink.json()["id"]
    assert repeated_backlink.json()["deduplicated"] is True
    authority = await client.post(f"{base}/authority-opportunities", headers=headers)
    repeated_authority = await client.post(f"{base}/authority-opportunities", headers=headers)
    assert authority.status_code == 201
    assert authority.json()["outreach_drafts"][0]["send_status"] == "never_sent_review_only"
    assert repeated_authority.json()["id"] == authority.json()["id"]
    assert repeated_authority.json()["deduplicated"] is True

    cycles = f"{base}/monitoring-cycles"
    first_cycle = await client.post(cycles, headers=headers)
    second_cycle = await client.post(cycles, headers=headers)
    assert first_cycle.status_code == 201
    cycle_body = first_cycle.json()
    assert second_cycle.json()["id"] == cycle_body["id"]
    assert second_cycle.json()["deduplicated"] is True
    assert {r["domain"] for r in cycle_body["recommendations"]} >= {
        "seo",
        "geo",
        "social",
        "authority",
    }
    assert any(r["requires_approval"] for r in cycle_body["recommendations"])

    paused = await client.post(
        f"{cycles}/{cycle_body['id']}/pause", headers=headers, json={"expected_status": "completed"}
    )
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"
    blocked = await client.post(cycles, headers=headers)
    assert blocked.status_code == 201
    assert blocked.json()["id"] == cycle_body["id"]
    assert blocked.json()["deduplicated"] is True
    resumed = await client.post(f"{cycles}/{cycle_body['id']}/resume", headers=headers)
    assert resumed.status_code == 200
    monitoring_dashboard = (await client.get(f"{base}/dashboard", headers=headers)).json()
    assert any(
        item["title"] == "monitoring_cycle.resumed"
        for item in monitoring_dashboard["audit_history"]
    )

    job_payload = {
        "workspace_id": workspace_id,
        "kind": "authority_outreach_review",
        "idempotency_key": "authority-review-row-1",
        "max_attempts": 2,
    }
    job = await client.post(
        f"/api/v1/tenants/{tenant_id}/execution-jobs", headers=headers, json=job_payload
    )
    duplicate_job = await client.post(
        f"/api/v1/tenants/{tenant_id}/execution-jobs", headers=headers, json=job_payload
    )
    assert job.status_code == 201
    assert duplicate_job.status_code == 200
    assert duplicate_job.json()["id"] == job.json()["id"]
    high_risk_without_approval = await client.post(
        f"/api/v1/tenants/{tenant_id}/action-proposals",
        headers=headers,
        json={
            "job_id": job.json()["id"],
            "action_type": "send_outreach",
            "description": "Send outreach",
            "risk_level": "high",
            "requires_approval": False,
        },
    )
    assert high_risk_without_approval.status_code == 422
    proposal = await client.post(
        f"/api/v1/tenants/{tenant_id}/action-proposals",
        headers=headers,
        json={
            "job_id": job.json()["id"],
            "action_type": "send_outreach",
            "description": "Review-only outreach draft. Do not send without approval.",
            "risk_level": "high",
            "requires_approval": True,
        },
    )
    assert proposal.status_code == 201
    decision = await client.post(
        f"/api/v1/tenants/{tenant_id}/action-proposals/{proposal.json()['id']}/decisions",
        headers=headers,
        json={"decision": "approved", "decided_by": str(uuid4())},
    )
    assert decision.status_code == 201

    first_report = await client.post(f"{base}/reports", headers=headers)
    second_report = await client.post(f"{base}/reports", headers=headers)
    assert first_report.status_code == 201
    assert second_report.status_code == 201
    assert second_report.json()["report_id"] == first_report.json()["report_id"]
    assert second_report.json()["deduplicated"] is True
    second_workspace = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces",
            headers=headers,
            json={"name": "Secondary"},
        )
    ).json()
    cross_workspace_report = await client.get(
        f"/api/v1/tenants/{tenant_id}/workspaces/{second_workspace['id']}"
        f"/reports/{first_report.json()['report_id']}",
        headers=headers,
    )
    assert cross_workspace_report.status_code == 404
    report = first_report.json()["report"]
    assert report["provenance"]["evidence_count"] > 0
    assert report["priorities"]
    assert report["approvals"]
    assert report["findings"]["social"]
    assert report["authority_backlinks"]

    dashboard = await client.get(f"{base}/dashboard", headers=headers)
    assert dashboard.status_code == 200
    dashboard_body = dashboard.json()
    assert dashboard_body["provenance"]["evidence_count"] > 0
    assert dashboard_body["approvals"]
    assert dashboard_body["evidence_quality"]["unknowns"] is not None

    assert (await client.get(f"{base}/dashboard", headers=other_headers)).status_code == 404
    assert (await client.get(cycles, headers={"X-Tenant-ID": other_tenant})).status_code == 404
    malformed = await client.post(
        f"{base}/geo-analyses",
        headers=headers,
        json={"brand_name": "Acme", "observations": [{"prompt": " ", "response_text": "x"}]},
    )
    assert malformed.status_code == 422

    openapi = await client.get("/openapi.json")
    assert openapi.status_code == 200
    assert (
        "/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/dashboard" in openapi.json()["paths"]
    )

    for asset in (
        "/dashboard",
        "/dashboard.js",
        "/growth-orchestrator",
        "/social-strategy",
        "/authority-opportunities",
    ):
        asset_response = await client.get(asset)
        assert asset_response.status_code == 200
        if asset == "/dashboard":
            assert asset_response.headers["cache-control"] == "no-store"
            assert asset_response.headers["referrer-policy"] == "no-referrer"
            assert asset_response.headers["x-content-type-options"] == "nosniff"
            assert asset_response.headers["x-frame-options"] == "DENY"
            assert "frame-ancestors 'none'" in asset_response.headers["content-security-policy"]
