from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from growth_os.authority import AuthorityContext, BacklinkEvidence, generate_authority_opportunities
from growth_os.db.base import Base
from growth_os.db.models import (
    AuditEvent,
    AuthorityOpportunityAnalysis,
    BacklinkEvidenceObservation,
)
from growth_os.main import create_app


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


async def setup_customer(client: AsyncClient, name: str) -> tuple[str, str, dict[str, str]]:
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
                "business_description": "Planning software",
                "products_services": "Planning workspace",
                "target_audience": "operators",
                "locations_markets": "US",
                "positioning": "Simple planning",
                "brand_voice": "helpful",
            },
        )
    ).status_code in {200, 201}
    assert (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/primary-growth-goal",
            headers=headers,
            json={
                "objective": "Increase qualified demos",
                "success_definition": "More demo requests",
            },
        )
    ).status_code in {200, 201}
    assert (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/sites",
            headers=headers,
            json={"workspace_id": workspace_id, "name": "Site", "url": "https://example.com"},
        )
    ).status_code == 201
    return tenant_id, workspace_id, headers


def test_authority_generator_prioritizes_and_never_sends() -> None:
    result = generate_authority_opportunities(
        context=AuthorityContext(
            company_name="Acme",
            website_url="https://example.com",
            objective="Increase demos",
            competitors=("Rival",),
        ),
        evidence=(
            BacklinkEvidence(
                source_type="fixture",
                source_id="1",
                observed_on=date(2026, 8, 20),
                observed=True,
                payload={
                    "referring_domain": "directory.test",
                    "opportunity_type": "directory",
                    "movement": "gained",
                    "authority_score": 70,
                    "relevance_score": 80,
                },
            ),
            BacklinkEvidence(
                source_type="fixture",
                source_id="2",
                observed_on=date(2026, 8, 21),
                observed=True,
                payload={
                    "referring_domain": "resource.test",
                    "opportunity_type": "backlink_gap",
                    "competitor": "Rival",
                    "movement": "lost",
                    "authority_score": 80,
                    "relevance_score": 90,
                },
            ),
        ),
    )
    assert result.summary["gained_links"] == 1
    assert result.summary["lost_links"] == 1
    assert result.opportunities[0]["type"] == "backlink_gap"
    assert result.opportunities[0]["observed"] is True
    assert result.outreach_drafts[0]["send_status"] == "never_sent_review_only"


async def test_authority_flow_is_durable_deduplicated_audited_openapi_and_tenant_safe(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, factory = database
    tenant_id, workspace_id, headers = await setup_customer(client, "One")
    other_tenant, _, _ = await setup_customer(client, "Two")
    base = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}"
    evidence_payload = {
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
    created = await client.post(f"{base}/backlink-evidence", headers=headers, json=evidence_payload)
    assert created.status_code == 201
    repeated = await client.post(
        f"{base}/backlink-evidence", headers=headers, json=evidence_payload
    )
    assert repeated.status_code == 201
    assert repeated.json()["id"] == created.json()["id"]
    assert repeated.json()["deduplicated"] is True
    inferred = await client.post(
        f"{base}/backlink-evidence",
        headers=headers,
        json={
            "provider": "fixture-semrush",
            "external_key": "row-2",
            "observed_on": "2026-08-23",
            "observed": False,
            "source_kind": "supplied_evidence",
            "payload": {
                "referring_domain": "gap.example",
                "opportunity_type": "backlink_gap",
                "competitor": "Rival",
                "authority_score": 60,
            },
        },
    )
    assert inferred.status_code == 201
    bad = await client.post(
        f"{base}/backlink-evidence",
        headers=headers,
        json={
            "provider": "x",
            "external_key": "bad",
            "observed_on": "2026-08-23",
            "payload": {"authority_score": 1},
        },
    )
    assert bad.status_code == 422
    analysis = await client.post(f"{base}/authority-opportunities", headers=headers)
    assert analysis.status_code == 201
    body = analysis.json()
    assert body["summary"]["observed_vs_inferred"] == {"observed": 1, "inferred": 1}
    assert body["opportunities"][0]["provenance"]["source_type"] == "backlink_evidence"
    assert all(d["send_status"] == "never_sent_review_only" for d in body["outreach_drafts"])
    assert all(
        d["risk_label"] == "approval_required_external_outreach" for d in body["outreach_drafts"]
    )
    repeated_analysis = await client.post(f"{base}/authority-opportunities", headers=headers)
    assert repeated_analysis.json()["id"] == body["id"]
    assert repeated_analysis.json()["deduplicated"] is True
    listed = await client.get(f"{base}/authority-opportunities", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert (
        await client.get(f"{base}/authority-opportunities", headers={"X-Tenant-ID": other_tenant})
    ).status_code == 404
    openapi = (await client.get("/openapi.json")).json()
    assert (
        "/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/authority-opportunities"
        in openapi["paths"]
    )
    assert (await client.get("/authority-opportunities")).status_code == 200
    async with factory() as session:
        assert len(list((await session.scalars(select(BacklinkEvidenceObservation))).all())) == 2
        assert len(list((await session.scalars(select(AuthorityOpportunityAnalysis))).all())) == 1
        events = [
            event.event_type
            for event in (
                await session.scalars(
                    select(AuditEvent).where(AuditEvent.tenant_id == UUID(tenant_id))
                )
            ).all()
        ]
        assert events.count("backlink_evidence.ingested") == 2
        assert events.count("authority_opportunities.created") == 1


def test_authority_movement_deduplicates_provider_rows_and_ui_escapes_evidence() -> None:
    context = AuthorityContext(
        company_name="Acme",
        website_url="https://acme.example",
        objective="Increase qualified demand",
        competitors=("Rival",),
    )
    evidence = tuple(
        BacklinkEvidence(
            source_type=provider,
            source_id=provider,
            observed_on=date(2026, 8, 23),
            observed=True,
            payload={
                "referring_domain": "links.example",
                "movement": "gained",
                "opportunity_type": "mention",
            },
        )
        for provider in ("provider-a", "provider-b")
    )

    result = generate_authority_opportunities(context=context, evidence=evidence)

    assert result.summary["gained_links"] == 1
    script = Path("src/growth_os/web_assets/authority_opportunities.js").read_text()
    page = Path("src/growth_os/web_assets/authority_opportunities.html").read_text()
    assert "innerHTML" not in script
    assert "textContent" in script
    assert 'id="evidence-form"' in page
    assert "never creates backlinks or sends outreach" in page
    assert "/backlink-evidence" in script
    assert 'method:"POST"' in script
    assert "No backlink was created and no outreach was sent" in script
