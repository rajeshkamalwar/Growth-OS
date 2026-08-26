from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from growth_os.db.base import Base
from growth_os.db.models import (
    ActionProposal,
    ApprovalDecision,
    ApprovalDecisionValue,
    AutonomyLevel,
    Connector,
    ConnectorStatus,
    CustomerReport,
    ExecutionJob,
    GeoAnalysis,
    GeoAnalysisStatus,
    GeoOpportunity,
    GeoOpportunityPriority,
    GrowthRecommendation,
    GrowthRecommendationStatus,
    MonitoringCycle,
    MonitoringCycleStatus,
    ProposalStatus,
    RiskLevel,
    SeoFinding,
    SeoFindingSeverity,
    Site,
    SocialContentDraft,
    SocialDraftStatus,
    SocialStrategy,
    WebsiteAnalysis,
    WebsiteAnalysisStatus,
)
from growth_os.execution import ExecutionStatus
from growth_os.main import create_app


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


async def workspace(client: AsyncClient, name: str = "Acme") -> tuple[str, str, dict[str, str]]:
    tenant_id = (await client.post("/api/v1/tenants", json={"name": name})).json()["id"]
    headers = {"X-Tenant-ID": tenant_id}
    workspace_id = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Main"}
        )
    ).json()["id"]
    return tenant_id, workspace_id, headers


@pytest.mark.anyio
async def test_empty_new_customer_dashboard_marks_unknowns(
    client_db: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = client_db
    tenant_id, workspace_id, headers = await workspace(client)
    res = await client.get(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/dashboard", headers=headers
    )
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["overall_state"] == "unavailable"
    assert body["metrics"][0]["state"] == "unavailable"
    assert body["evidence_quality"]["unknowns"]


@pytest.mark.anyio
async def test_partial_dashboard_reports_inferred_onboarding_without_fabricating_metrics(
    client_db: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = client_db
    tenant_id, workspace_id, headers = await workspace(client)
    await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/business-profile",
        headers=headers,
        json={"company_name": "Acme", "business_description": "B2B"},
    )
    await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/primary-growth-goal",
        headers=headers,
        json={"objective": "Increase qualified demos"},
    )
    res = await client.get(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/dashboard", headers=headers
    )
    body = res.json()
    assert body["business_memory"]["company"]["state"] == "observed"
    assert body["business_memory"]["onboarding_status"]["state"] == "inferred"
    assert body["metrics"][0]["value"] is None


@pytest.mark.anyio
async def test_full_local_dashboard_history_dedupe_provenance_approvals_and_assets(
    client_db: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, factory = client_db
    tenant_id, workspace_id, headers = await workspace(client)
    tenant_uuid = UUID(tenant_id)
    workspace_uuid = UUID(workspace_id)
    await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/business-profile",
        headers=headers,
        json={"company_name": "Acme", "business_description": "B2B"},
    )
    await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/primary-growth-goal",
        headers=headers,
        json={"objective": "Increase qualified demos"},
    )
    await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/autonomy-policy",
        headers=headers,
        json={"level": AutonomyLevel.LOW_RISK_AUTO.value, "is_paused": False},
    )
    async with factory() as session:
        site = Site(
            tenant_id=tenant_uuid,
            workspace_id=workspace_uuid,
            name="Acme",
            url="https://example.com",
        )
        session.add(site)
        await session.flush()
        session.add(
            Connector(
                tenant_id=tenant_uuid,
                workspace_id=workspace_uuid,
                site_id=site.id,
                kind="gsc",
                status=ConnectorStatus.CONNECTED,
            )
        )
        wa = WebsiteAnalysis(
            tenant_id=tenant_uuid,
            workspace_id=workspace_uuid,
            site_id=site.id,
            source_kind="supplied_fixture",
            input_hash="w",
            status=WebsiteAnalysisStatus.COMPLETED,
            page_count=3,
            health_score=82,
            summary={"ok": True},
            created_at=datetime.now(UTC) - timedelta(days=30),
        )
        ga = GeoAnalysis(
            tenant_id=tenant_uuid,
            workspace_id=workspace_uuid,
            source_kind="supplied_fixture",
            input_hash="g",
            status=GeoAnalysisStatus.COMPLETED,
            prompt_count=2,
            visibility_score=41,
            summary={},
        )
        ss = SocialStrategy(
            tenant_id=tenant_uuid,
            workspace_id=workspace_uuid,
            input_hash="s",
            channels=["linkedin"],
            calendar_start=date.today(),
            strategy={},
        )
        cyc = MonitoringCycle(
            tenant_id=tenant_uuid,
            workspace_id=workspace_uuid,
            input_hash="m",
            status=MonitoringCycleStatus.COMPLETED,
            summary={"done": ["checked"]},
            change_set={"changes": ["one"]},
            failures=[],
        )
        job = ExecutionJob(
            tenant_id=tenant_uuid,
            workspace_id=workspace_uuid,
            kind="seo",
            idempotency_key="k",
            status=ExecutionStatus.QUEUED,
        )
        session.add_all([wa, ga, ss, cyc, job])
        await session.flush()
        proposal = ActionProposal(
            tenant_id=tenant_uuid,
            job_id=job.id,
            action_type="metadata_update",
            description="Update title",
            risk_level=RiskLevel.LOW,
            requires_approval=True,
            status=ProposalStatus.APPROVED,
        )
        session.add_all(
            [
                SeoFinding(
                    tenant_id=tenant_uuid,
                    workspace_id=workspace_uuid,
                    site_id=site.id,
                    analysis_id=wa.id,
                    fingerprint="sf",
                    category="meta",
                    severity=SeoFindingSeverity.HIGH,
                    title="Fix title",
                    explanation="Missing",
                    recommendation="Add title",
                    source_url="https://example.com",
                    evidence={"source": "crawl"},
                    confidence="high",
                ),
                GeoOpportunity(
                    tenant_id=tenant_uuid,
                    workspace_id=workspace_uuid,
                    analysis_id=ga.id,
                    fingerprint="go",
                    opportunity_type="citation",
                    priority=GeoOpportunityPriority.HIGH,
                    title="Add citations",
                    explanation="Need proof",
                    recommendation="Publish FAQ",
                    evidence={"prompt": "x"},
                    confidence="medium",
                ),
                SocialContentDraft(
                    tenant_id=tenant_uuid,
                    workspace_id=workspace_uuid,
                    strategy_id=ss.id,
                    channel="linkedin",
                    scheduled_for=date.today(),
                    content_pillar="proof",
                    brief="Share proof",
                    body="Customer-safe update",
                    call_to_action="Book",
                    evidence={"goal": "demos"},
                    status=SocialDraftStatus.DRAFT,
                ),
                GrowthRecommendation(
                    tenant_id=tenant_uuid,
                    workspace_id=workspace_uuid,
                    cycle_id=cyc.id,
                    domain="seo",
                    fingerprint="r",
                    title="Priority",
                    recommendation="Fix title",
                    status=GrowthRecommendationStatus.AWAITING_APPROVAL,
                    priority_score=90,
                    confidence="high",
                    risk_level=RiskLevel.LOW,
                    requires_approval=True,
                    impact=5,
                    freshness=5,
                    cost=1,
                    policy_factor=1,
                    evidence={"source": "sf"},
                ),
                proposal,
            ]
        )
        await session.flush()
        approver_id = uuid4()
        session.add(
            ApprovalDecision(
                id=uuid4(),
                tenant_id=tenant_uuid,
                proposal_id=proposal.id,
                decision=ApprovalDecisionValue.APPROVED,
                decided_by=approver_id,
                reason="Evidence verified",
            )
        )
        await session.commit()
    first = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/reports", headers=headers
    )
    second = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/reports", headers=headers
    )
    assert first.status_code == 201
    assert second.json()["deduplicated"] is True
    body = first.json()["report"]
    assert body["metrics"][0]["value"] == 82
    assert body["priorities"][0]["requires_approval"] is True
    assert body["customer_assets"]["connectors"][0]["body"] == "connected"
    assert body["provenance"]["evidence_count"] > len(body["metrics"])
    assert "metrics" in body["evidence_quality"]["stale_sections"]
    decision = body["approvals"][0]["decision"]
    assert decision["value"] == "approved"
    assert decision["decided_by"] == str(approver_id)
    assert decision["reason"] == "Evidence verified"
    assert decision["evidence"][0]["source_type"] == "approval_decision"
    history = (
        await client.get(
            f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/reports", headers=headers
        )
    ).json()
    assert history["total"] == 1
    other_workspace_id = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Other"}
        )
    ).json()["id"]
    other_history = await client.get(
        f"/api/v1/tenants/{tenant_id}/workspaces/{other_workspace_id}/reports", headers=headers
    )
    assert other_history.json() == {"items": [], "total": 0}
    other_report = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{other_workspace_id}/reports", headers=headers
    )
    assert other_report.status_code == 201
    assert other_report.json()["report"]["workspace_id"] == other_workspace_id
    async with factory() as session:
        assert len((await session.scalars(select(CustomerReport))).all()) == 2


@pytest.mark.anyio
async def test_dashboard_is_tenant_and_workspace_safe_and_assets_load(
    client_db: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = client_db
    tenant_id, workspace_id, headers = await workspace(client, "A")
    other_tenant, other_workspace, other_headers = await workspace(client, "B")
    assert (
        await client.get(
            f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/dashboard",
            headers=other_headers,
        )
    ).status_code == 404
    assert (
        await client.get(
            f"/api/v1/tenants/{tenant_id}/workspaces/{other_workspace}/dashboard", headers=headers
        )
    ).status_code == 404
    dashboard = await client.get("/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.headers["cache-control"] == "no-store"
    assert dashboard.headers["x-frame-options"] == "DENY"
    assert dashboard.headers["x-content-type-options"] == "nosniff"
    assert dashboard.headers["referrer-policy"] == "no-referrer"
    assert "default-src 'self'" in dashboard.headers["content-security-policy"]
    js = await client.get("/dashboard.js")
    assert js.status_code == 200
    assert "innerHTML" not in js.text
