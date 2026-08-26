from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from growth_os.db.base import Base
from growth_os.db.models import AuditEvent, WebsiteAnalysis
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


async def setup_site(client: AsyncClient, name: str) -> tuple[str, str, str]:
    tenant = (await client.post("/api/v1/tenants", json={"name": name})).json()
    tenant_id = tenant["id"]
    headers = {"X-Tenant-ID": tenant_id}
    workspace = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Main"}
        )
    ).json()
    site = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/sites",
            headers=headers,
            json={
                "workspace_id": workspace["id"],
                "name": "Website",
                "url": "https://example.com",
            },
        )
    ).json()
    return tenant_id, workspace["id"], site["id"]


async def test_customer_analysis_flow_is_durable_deduplicated_audited_and_tenant_safe(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, factory = database
    tenant_id, workspace_id, site_id = await setup_site(client, "One")
    other_tenant, _, _ = await setup_site(client, "Two")
    url = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/website-analyses"
    payload = {
        "site_id": site_id,
        "pages": [
            {
                "url": "https://example.com/",
                "html": (
                    "<html><head><title>Home</title></head><body><h1>Home</h1>"
                    "<a href='/unknown'>More</a></body></html>"
                ),
            },
            {"url": "https://example.com/broken", "html": "", "status_code": 404},
        ],
    }

    created = await client.post(url, headers={"X-Tenant-ID": tenant_id}, json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["deduplicated"] is False
    assert body["page_count"] == 2
    assert body["summary"]["source_status"]["ga4"] == "unavailable"
    assert body["findings"][0]["severity"] == "high"
    assert all("html" not in item["evidence"] for item in body["findings"])

    repeated = await client.post(url, headers={"X-Tenant-ID": tenant_id}, json=payload)
    assert repeated.status_code == 201
    assert repeated.json()["id"] == body["id"]
    assert repeated.json()["deduplicated"] is True

    listed = await client.get(url, headers={"X-Tenant-ID": tenant_id})
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    cross_tenant = await client.get(url, headers={"X-Tenant-ID": other_tenant})
    assert cross_tenant.status_code == 404
    missing = await client.get(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/website-analyses/{uuid4()}",
        headers={"X-Tenant-ID": tenant_id},
    )
    assert missing.status_code == 404

    async with factory() as session:
        assert len(list((await session.scalars(select(WebsiteAnalysis))).all())) == 1
        audits = list(
            (
                await session.scalars(
                    select(AuditEvent).where(AuditEvent.event_type == "website_analysis.completed")
                )
            ).all()
        )
        assert len(audits) == 1
        assert set(audits[0].details) == {
            "workspace_id",
            "site_id",
            "source_kind",
            "page_count",
            "finding_count",
        }


async def test_analysis_rejects_cross_origin_and_wrong_site_ownership(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = database
    tenant_id, workspace_id, site_id = await setup_site(client, "One")
    other_tenant, other_workspace, other_site = await setup_site(client, "Two")
    url = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/website-analyses"
    headers = {"X-Tenant-ID": tenant_id}

    response = await client.post(
        url,
        headers=headers,
        json={"site_id": site_id, "pages": [{"url": "https://evil.example/", "html": ""}]},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_observation"

    wrong_site = await client.post(
        url,
        headers=headers,
        json={"site_id": other_site, "pages": [{"url": "https://example.com/", "html": ""}]},
    )
    assert wrong_site.status_code == 404

    wrong_context = await client.get(
        f"/api/v1/tenants/{other_tenant}/workspaces/{other_workspace}/website-analyses",
        headers=headers,
    )
    assert wrong_context.status_code == 404


async def test_website_page_wires_current_site_manual_analysis_and_safe_evidence(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = database
    page = await client.get("/website-intelligence")
    script = await client.get("/website-intelligence.js")

    assert page.status_code == 200
    assert 'id="current-site-name"' in page.text
    assert 'id="analysis-form"' in page.text
    assert 'id="observed-pages"' in page.text
    assert "never crawls or changes your site" in page.text
    assert 'method:"POST"' in script.text
    assert "/website-analyses" in script.text
    assert "textContent" in script.text
    assert "innerHTML" not in script.text
