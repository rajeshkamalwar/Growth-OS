from collections.abc import AsyncIterator
from datetime import date
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from growth_os.db.base import Base
from growth_os.db.models import (
    AuditEvent,
    SocialContentDraft,
    SocialDraftStatus,
    SocialPerformanceObservation,
    SocialStrategy,
)
from growth_os.main import create_app
from growth_os.social import SocialContext, SocialEvidence, generate_social_strategy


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


async def setup_customer(client: AsyncClient, name: str) -> tuple[str, str]:
    tenant = (await client.post("/api/v1/tenants", json={"name": name})).json()
    tenant_id = tenant["id"]
    headers = {"X-Tenant-ID": tenant_id}
    workspace = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Main"}
        )
    ).json()
    workspace_id = workspace["id"]
    profile = await client.post(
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
    assert profile.status_code in {200, 201}
    goal = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/primary-growth-goal",
        headers=headers,
        json={
            "objective": "Increase qualified product demos",
            "success_definition": "More relevant demo requests",
        },
    )
    assert goal.status_code in {200, 201}
    return tenant_id, workspace_id


def test_generator_is_deterministic_traceable_and_contains_no_metric_claims() -> None:
    context = SocialContext(
        company_name=" Acme ",
        business_description="Planning software",
        products_services="A planning workspace",
        target_audience="operations teams",
        positioning="Simple planning",
        brand_voice="Clear and useful",
        objective="Increase qualified demos",
        success_definition="More relevant demo requests",
    )
    evidence = (
        SocialEvidence(
            source_type="social_performance",
            source_id="post-1",
            summary={"impressions": 120, "clicks": 4},
            observed=True,
        ),
    )

    result = generate_social_strategy(
        context=context,
        channels=("linkedin", "x"),
        start_date=date(2026, 8, 24),
        evidence=evidence,
    )
    repeated = generate_social_strategy(
        context=context,
        channels=("linkedin", "x"),
        start_date=date(2026, 8, 24),
        evidence=evidence,
    )

    assert result.input_hash == repeated.input_hash
    assert result.strategy["evidence"][0]["observed"] is True
    assert result.strategy["publishing_status"] == "not_connected_or_authorized"
    assert [draft.scheduled_for.isoformat() for draft in result.drafts] == [
        "2026-08-24",
        "2026-08-26",
    ]
    assert all(draft.evidence["metric_claims"] == "none" for draft in result.drafts)
    assert all("120" not in draft.body and "4" not in draft.body for draft in result.drafts)


async def test_social_strategy_flow_is_durable_deduplicated_audited_and_tenant_safe(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, factory = database
    tenant_id, workspace_id = await setup_customer(client, "One")
    other_tenant, _ = await setup_customer(client, "Two")
    headers = {"X-Tenant-ID": tenant_id}
    strategy_url = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/social-strategies"

    performance = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/social-performance",
        headers=headers,
        json={
            "provider": "fixture-linkedin",
            "external_key": "post-123",
            "channel": "linkedin",
            "observed_on": "2026-08-22",
            "metrics": {"impressions": 120, "clicks": 4},
        },
    )
    assert performance.status_code == 201
    assert performance.json()["source_kind"] == "supplied_fixture"
    repeated_performance = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/social-performance",
        headers=headers,
        json={
            "provider": "fixture-linkedin",
            "external_key": "post-123",
            "channel": "linkedin",
            "observed_on": "2026-08-22",
            "metrics": {"impressions": 120, "clicks": 4},
        },
    )
    assert repeated_performance.status_code == 201
    assert repeated_performance.json()["id"] == performance.json()["id"]
    assert repeated_performance.json()["deduplicated"] is True

    later_performance = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/social-performance",
        headers=headers,
        json={
            "provider": "fixture-linkedin",
            "external_key": "post-123",
            "channel": "linkedin",
            "observed_on": "2026-08-23",
            "metrics": {"impressions": 150, "clicks": 5},
        },
    )
    assert later_performance.status_code == 201
    assert later_performance.json()["id"] != performance.json()["id"]

    payload = {"channels": ["LinkedIn", "X"], "calendar_start": "2026-08-24"}
    created = await client.post(strategy_url, headers=headers, json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["deduplicated"] is False
    assert body["strategy"]["goal"] == "Increase qualified product demos"
    assert body["channels"] == ["linkedin", "x"]
    assert body["strategy"]["evidence"][0]["source_type"] == "social_performance"
    assert body["strategy"]["evidence"][0]["observed"] is True
    assert len(body["drafts"]) == 2
    assert all(item["status"] == "draft" for item in body["drafts"])
    assert all(item["evidence"]["metric_claims"] == "none" for item in body["drafts"])

    repeated = await client.post(strategy_url, headers=headers, json=payload)
    assert repeated.status_code == 201
    assert repeated.json()["id"] == body["id"]
    assert repeated.json()["deduplicated"] is True

    listed = await client.get(strategy_url, headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert (
        await client.get(strategy_url, headers={"X-Tenant-ID": other_tenant})
    ).status_code == 404

    draft_id = body["drafts"][0]["id"]
    status_url = (
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/social-drafts/{draft_id}/status"
    )
    invalid = await client.patch(status_url, headers=headers, json={"status": "approved"})
    assert invalid.status_code == 409
    in_review = await client.patch(status_url, headers=headers, json={"status": "in_review"})
    assert in_review.status_code == 200
    assert in_review.json()["status"] == "in_review"
    approved = await client.patch(status_url, headers=headers, json={"status": "approved"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert (
        await client.patch(
            status_url, headers={"X-Tenant-ID": other_tenant}, json={"status": "draft"}
        )
    ).status_code == 404
    assert (
        await client.patch(
            status_url.replace(draft_id, str(uuid4())),
            headers=headers,
            json={"status": "in_review"},
        )
    ).status_code == 404

    async with factory() as session:
        assert len(list((await session.scalars(select(SocialStrategy))).all())) == 1
        assert len(list((await session.scalars(select(SocialContentDraft))).all())) == 2
        assert len(list((await session.scalars(select(SocialPerformanceObservation))).all())) == 2
        stored_draft = await session.get(SocialContentDraft, UUID(draft_id))
        assert stored_draft is not None
        assert stored_draft.status == SocialDraftStatus.APPROVED
        event_types = list(
            (
                await session.scalars(
                    select(AuditEvent.event_type).where(
                        AuditEvent.event_type.in_(
                            {
                                "social_performance.ingested",
                                "social_strategy.created",
                                "social_draft.status_changed",
                            }
                        )
                    )
                )
            ).all()
        )
        assert event_types.count("social_performance.ingested") == 2
        assert event_types.count("social_strategy.created") == 1
        assert event_types.count("social_draft.status_changed") == 2


async def test_social_flow_rejects_missing_memory_bad_channels_and_negative_metrics(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = database
    tenant = (await client.post("/api/v1/tenants", json={"name": "Incomplete"})).json()
    tenant_id = tenant["id"]
    headers = {"X-Tenant-ID": tenant_id}
    workspace = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Main"}
        )
    ).json()
    workspace_id = workspace["id"]
    base = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}"

    missing = await client.post(
        f"{base}/social-strategies",
        headers=headers,
        json={"channels": ["linkedin"], "calendar_start": "2026-08-24"},
    )
    assert missing.status_code == 409
    assert missing.json()["error"]["code"] == "business_memory_incomplete"

    tenant_id, workspace_id = await setup_customer(client, "Complete")
    headers = {"X-Tenant-ID": tenant_id}
    base = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}"
    bad_channel = await client.post(
        f"{base}/social-strategies",
        headers=headers,
        json={"channels": ["tiktok"], "calendar_start": "2026-08-24"},
    )
    assert bad_channel.status_code == 422
    duplicate_channel = await client.post(
        f"{base}/social-strategies",
        headers=headers,
        json={"channels": ["linkedin", "LinkedIn"], "calendar_start": "2026-08-24"},
    )
    assert duplicate_channel.status_code == 422
    negative = await client.post(
        f"{base}/social-performance",
        headers=headers,
        json={
            "provider": "fixture",
            "external_key": "bad",
            "channel": "linkedin",
            "observed_on": "2026-08-22",
            "metrics": {"clicks": -1},
        },
    )
    assert negative.status_code == 422
    unsupported_performance = await client.post(
        f"{base}/social-performance",
        headers=headers,
        json={
            "provider": "fixture",
            "external_key": "unsupported",
            "channel": "tiktok",
            "observed_on": "2026-08-22",
            "metrics": {"clicks": 1},
        },
    )
    assert unsupported_performance.status_code == 422


async def test_social_customer_page_assets_and_openapi_contract(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = database
    page = await client.get("/social-strategy")
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    assert "nothing is published" in page.text
    assert "Observed inputs are marked as observed" in page.text
    assert 'id="strategy-form"' in page.text
    assert "Approved drafts remain unpublished" in page.text
    css = await client.get("/social-strategy.css")
    js = await client.get("/social-strategy.js")
    assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")
    assert js.status_code == 200 and "dataset.ready" in js.text
    assert 'method:"POST"' in js.text
    assert 'method:"PATCH"' in js.text
    assert "Approved does not mean scheduled or published" in js.text
    assert "innerHTML" not in js.text

    schema = (await client.get("/openapi.json")).json()
    paths = schema["paths"]
    assert "/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/social-strategies" in paths
    assert "/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/social-performance" in paths
    assert (
        "/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/social-drafts/{draft_id}/status"
        in paths
    )
