from collections.abc import AsyncIterator
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from growth_os.db.base import Base
from growth_os.db.models import (
    AuditEvent,
    AutonomyLevel,
    GeoAnalysis,
    GeoAnalysisStatus,
    GeoOpportunity,
    GeoOpportunityPriority,
    GrowthRecommendation,
    MonitoringCycle,
    SeoFinding,
    SeoFindingSeverity,
    Site,
    WebsiteAnalysis,
    WebsiteAnalysisStatus,
)
from growth_os.main import create_app
from growth_os.orchestrator import build_growth_queue


@pytest.fixture
async def database() -> AsyncIterator[tuple[AsyncClient, async_sessionmaker]]:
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


async def setup_workspace(
    client: AsyncClient, name: str, *, paused: bool = False
) -> tuple[str, str, dict[str, str]]:
    tenant = (await client.post("/api/v1/tenants", json={"name": name})).json()
    tenant_id = tenant["id"]
    headers = {"X-Tenant-ID": tenant_id}
    workspace = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Main"}
        )
    ).json()
    workspace_id = workspace["id"]
    await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/primary-growth-goal",
        headers=headers,
        json={"objective": "Increase qualified demos"},
    )
    await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/autonomy-policy",
        headers=headers,
        json={"level": "low_risk_auto", "is_paused": paused},
    )
    return tenant_id, workspace_id, headers


def test_growth_queue_is_deterministic_policy_aware_and_no_action() -> None:
    first = build_growth_queue(
        goal="Demos",
        autonomy_level=AutonomyLevel.LOW_RISK_AUTO,
        policy_paused=False,
        killed=False,
        seo_findings=[],
        geo_opportunities=[],
        social_items=[],
        authority_items=[],
    )
    second = build_growth_queue(
        goal="Demos",
        autonomy_level=AutonomyLevel.LOW_RISK_AUTO,
        policy_paused=False,
        killed=False,
        seo_findings=[],
        geo_opportunities=[],
        social_items=[],
        authority_items=[],
    )
    assert first[0] == second[0]
    assert first[2][0].status == "no_action"
    paused = build_growth_queue(
        goal="Demos",
        autonomy_level=AutonomyLevel.LOW_RISK_AUTO,
        policy_paused=True,
        killed=False,
        seo_findings=[{"title": "Fix", "recommendation": "Fix", "severity": "high"}],
        geo_opportunities=[],
        social_items=[],
        authority_items=[],
    )
    assert paused[1]["decision"] == "paused_or_killed"
    assert paused[2][0].evidence["provenance"] == "autonomy_policy"
    seo_a = {"id": "a", "fingerprint": "a", "title": "A", "recommendation": "A"}
    seo_b = {"id": "b", "fingerprint": "b", "title": "B", "recommendation": "B"}
    ordered = build_growth_queue(
        goal="Demos",
        autonomy_level=AutonomyLevel.LOW_RISK_AUTO,
        policy_paused=False,
        killed=False,
        seo_findings=[seo_a, seo_b],
        geo_opportunities=[],
        social_items=[],
        authority_items=[],
    )
    reversed_order = build_growth_queue(
        goal="Demos",
        autonomy_level=AutonomyLevel.LOW_RISK_AUTO,
        policy_paused=False,
        killed=False,
        seo_findings=[seo_b, seo_a],
        geo_opportunities=[],
        social_items=[],
        authority_items=[],
    )
    assert ordered[0] == reversed_order[0]
    approval_bound = build_growth_queue(
        goal="Demos",
        autonomy_level=AutonomyLevel.RECOMMEND_ONLY,
        policy_paused=False,
        killed=False,
        seo_findings=[seo_a],
        geo_opportunities=[{"id": "g", "fingerprint": "g", "title": "G", "recommendation": "G"}],
        social_items=[],
        authority_items=[],
    )
    assert all(draft.requires_approval for draft in approval_bound[2])
    assert all(draft.status == "awaiting_approval" for draft in approval_bound[2])


async def seed_seo_geo(factory: async_sessionmaker, tenant_id: str, workspace_id: str) -> None:
    async with factory() as session:
        site = Site(
            tenant_id=UUID(tenant_id),
            workspace_id=UUID(workspace_id),
            name="Site",
            url="https://example.com",
        )
        session.add(site)
        analysis = WebsiteAnalysis(
            tenant_id=UUID(tenant_id),
            workspace_id=UUID(workspace_id),
            site_id=site.id,
            source_kind="supplied_html",
            input_hash="h1",
            status=WebsiteAnalysisStatus.COMPLETED,
            page_count=1,
            health_score=70,
            summary={},
        )
        session.add(analysis)
        session.add(
            SeoFinding(
                tenant_id=UUID(tenant_id),
                workspace_id=UUID(workspace_id),
                site_id=site.id,
                analysis_id=analysis.id,
                fingerprint="seo-1",
                category="metadata",
                severity=SeoFindingSeverity.HIGH,
                title="Missing title",
                explanation="Title is missing",
                recommendation="Add an evidence-backed title",
                source_url="https://example.com",
                evidence={"source": "fixture"},
                confidence="high",
            )
        )
        geo_analysis = GeoAnalysis(
            tenant_id=UUID(tenant_id),
            workspace_id=UUID(workspace_id),
            source_kind="supplied_evidence",
            input_hash="g1",
            status=GeoAnalysisStatus.COMPLETED,
            prompt_count=1,
            visibility_score=50,
            summary={},
        )
        session.add(geo_analysis)
        session.add(
            GeoOpportunity(
                tenant_id=UUID(tenant_id),
                workspace_id=UUID(workspace_id),
                analysis_id=geo_analysis.id,
                fingerprint="geo-1",
                opportunity_type="citation_gap",
                priority=GeoOpportunityPriority.MEDIUM,
                title="Improve citations",
                explanation="Need citations",
                recommendation="Add sourced FAQ content",
                evidence={"source": "fixture"},
                confidence="medium",
            )
        )
        await session.commit()


async def test_monitoring_cycle_dedupes_audits_openapi_pause_kill_and_tenant_safety(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, factory = database
    tenant_id, workspace_id, headers = await setup_workspace(client, "One")
    other_tenant, _, _ = await setup_workspace(client, "Two")
    await seed_seo_geo(factory, tenant_id, workspace_id)
    base = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/monitoring-cycles"
    created = await client.post(base, headers=headers)
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "completed"
    assert body["summary"]["external_writes"] == "disabled"
    assert body["change_set"]["input_hash_changed"] is True
    assert {r["domain"] for r in body["recommendations"]} == {"seo", "geo"}
    assert (
        body["recommendations"][0]["priority_score"] >= body["recommendations"][1]["priority_score"]
    )
    seo_rec = next(r for r in body["recommendations"] if r["domain"] == "seo")
    assert seo_rec["evidence"]["provenance"] == "seo_findings"
    repeated = await client.post(base, headers=headers)
    assert repeated.json()["id"] == body["id"]
    assert repeated.json()["deduplicated"] is True
    listed = await client.get(base, headers=headers)
    assert listed.json()["total"] == 1
    other_workspace_id = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Other"}
        )
    ).json()["id"]
    other_workspace_cycles = await client.get(
        f"/api/v1/tenants/{tenant_id}/workspaces/{other_workspace_id}/monitoring-cycles",
        headers=headers,
    )
    assert other_workspace_cycles.json() == {"items": [], "total": 0}
    assert (await client.get(base, headers={"X-Tenant-ID": other_tenant})).status_code == 404
    paused = await client.post(
        f"{base}/{body['id']}/pause", headers=headers, json={"expected_status": "completed"}
    )
    assert paused.json()["status"] == "paused"
    killed = await client.post(f"{base}/{body['id']}/kill", headers=headers)
    assert killed.json()["status"] == "killed"
    blocked = await client.post(base, headers=headers)
    assert blocked.json()["id"] == body["id"]
    assert blocked.json()["deduplicated"] is True
    resumed = await client.post(f"{base}/{body['id']}/resume", headers=headers)
    assert resumed.json()["status"] == "completed"
    assert (await client.get("/growth-orchestrator")).status_code == 200
    openapi = (await client.get("/openapi.json")).json()
    assert (
        "/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/monitoring-cycles"
        in openapi["paths"]
    )
    async with factory() as session:
        assert len(list((await session.scalars(select(MonitoringCycle))).all())) == 1
        assert len(list((await session.scalars(select(GrowthRecommendation))).all())) == 2
        audit_events = [
            e
            for e in (
                await session.scalars(
                    select(AuditEvent).where(AuditEvent.tenant_id == UUID(tenant_id))
                )
            ).all()
        ]
        events = {event.event_type for event in audit_events}
        assert "monitoring_cycle.completed" in events
        assert "monitoring_cycle.paused" in events
        assert "monitoring_cycle.killed" in events
        assert "monitoring_cycle.resumed" in events
        monitoring_events = [
            event for event in audit_events if event.event_type.startswith("monitoring_cycle.")
        ]
        assert monitoring_events
        assert all(event.details["workspace_id"] == workspace_id for event in monitoring_events)
