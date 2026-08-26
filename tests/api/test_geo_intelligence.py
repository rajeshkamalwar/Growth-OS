from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from growth_os.db.base import Base
from growth_os.db.models import AuditEvent, GeoAnalysis
from growth_os.geo import GeoPromptObservationInput, analyze_geo_observations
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


async def setup_workspace(client: AsyncClient, name: str) -> tuple[str, str]:
    tenant = (await client.post("/api/v1/tenants", json={"name": name})).json()
    tenant_id = tenant["id"]
    headers = {"X-Tenant-ID": tenant_id}
    workspace = (
        await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces", headers=headers, json={"name": "Main"}
        )
    ).json()
    return tenant_id, workspace["id"]


def test_geo_analyzer_tracks_mentions_citations_trends_and_opportunities() -> None:
    result = analyze_geo_observations(
        brand_name="Acme",
        competitors=("OtherCo",),
        observations=(
            GeoPromptObservationInput(
                prompt="best tools",
                response_text="OtherCo is cited often.",
                citations=("https://example.org/report",),
            ),
            GeoPromptObservationInput(
                prompt="acme reviews",
                response_text="Acme helps teams answer questions.",
                citations=(),
            ),
        ),
    )
    assert result.summary["brand_mentions"] == 1
    assert result.summary["competitor_mentions"] == {"OtherCo": 1}
    assert result.summary["citation_domains"] == ["example.org"]
    assert result.summary["visibility_trend"] == "partial_visibility"
    assert {item.opportunity_type for item in result.opportunities} >= {
        "brand_visibility_gap",
        "competitor_visibility_gap",
        "citation_gap",
    }
    assert result.summary["input_context"] == {
        "brand_name": "acme",
        "competitors": ["otherco"],
    }


def test_geo_input_hash_includes_normalized_brand_and_competitor_context() -> None:
    observations = (
        GeoPromptObservationInput(
            prompt="best tools",
            response_text="Acme and OtherCo are cited often.",
            citations=("https://example.org/report",),
        ),
    )

    base = analyze_geo_observations(
        brand_name=" Acme ", competitors=("OtherCo",), observations=observations
    )
    differently_spaced_same_context = analyze_geo_observations(
        brand_name="acme", competitors=(" otherco ", "OtherCo"), observations=observations
    )
    different_brand = analyze_geo_observations(
        brand_name="Globex", competitors=("OtherCo",), observations=observations
    )
    different_competitor = analyze_geo_observations(
        brand_name="Acme", competitors=("RivalCo",), observations=observations
    )

    assert base.input_hash == differently_spaced_same_context.input_hash
    assert base.input_hash != different_brand.input_hash
    assert base.input_hash != different_competitor.input_hash


async def test_geo_analysis_flow_is_durable_deduplicated_audited_and_tenant_safe(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, factory = database
    tenant_id, workspace_id = await setup_workspace(client, "One")
    other_tenant, _ = await setup_workspace(client, "Two")
    url = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses"
    payload = {
        "brand_name": "Acme",
        "competitors": ["OtherCo"],
        "observations": [
            {
                "prompt": "best tools",
                "response_text": "OtherCo is cited often.",
                "provider": "cached",
                "citations": ["https://example.org/report"],
            }
        ],
    }

    created = await client.post(url, headers={"X-Tenant-ID": tenant_id}, json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["deduplicated"] is False
    assert body["prompt_count"] == 1
    assert body["summary"]["source_status"]["live_ai_access"] == "unavailable"
    assert body["opportunities"][0]["confidence"] in {"high", "medium"}
    assert "response_text" not in body["opportunities"][0]["evidence"]

    repeated = await client.post(url, headers={"X-Tenant-ID": tenant_id}, json=payload)
    assert repeated.status_code == 201
    assert repeated.json()["id"] == body["id"]
    assert repeated.json()["deduplicated"] is True

    different_brand = await client.post(
        url, headers={"X-Tenant-ID": tenant_id}, json={**payload, "brand_name": "Globex"}
    )
    assert different_brand.status_code == 201
    assert different_brand.json()["id"] != body["id"]
    assert different_brand.json()["deduplicated"] is False

    listed = await client.get(url, headers={"X-Tenant-ID": tenant_id})
    assert listed.status_code == 200
    assert listed.json()["total"] == 2
    assert (await client.get(url, headers={"X-Tenant-ID": other_tenant})).status_code == 404
    assert (
        await client.get(f"{url}/{uuid4()}", headers={"X-Tenant-ID": tenant_id})
    ).status_code == 404

    async with factory() as session:
        assert len(list((await session.scalars(select(GeoAnalysis))).all())) == 2
        audits = list(
            (
                await session.scalars(
                    select(AuditEvent).where(AuditEvent.event_type == "geo_analysis.completed")
                )
            ).all()
        )
        assert len(audits) == 2
        assert set(audits[0].details) == {
            "workspace_id",
            "source_kind",
            "prompt_count",
            "opportunity_count",
        }


async def test_geo_analysis_rejects_bad_observations(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = database
    tenant_id, workspace_id = await setup_workspace(client, "One")
    response = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses",
        headers={"X-Tenant-ID": tenant_id},
        json={"brand_name": "Acme", "observations": [{"prompt": " ", "response_text": "x"}]},
    )
    assert response.status_code == 422


async def test_geo_analysis_accepts_citation_at_string_length_boundary(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = database
    tenant_id, workspace_id = await setup_workspace(client, "One")
    citation = "https://example.org/" + "a" * (2048 - len("https://example.org/"))

    response = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses",
        headers={"X-Tenant-ID": tenant_id},
        json={
            "brand_name": "Acme",
            "observations": [
                {"prompt": "best tools", "response_text": "Acme is cited.", "citations": [citation]}
            ],
        },
    )

    assert response.status_code == 201


async def test_geo_analysis_rejects_oversize_citation_before_analysis(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, factory = database
    tenant_id, workspace_id = await setup_workspace(client, "One")

    response = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses",
        headers={"X-Tenant-ID": tenant_id},
        json={
            "brand_name": "Acme",
            "observations": [
                {
                    "prompt": "best tools",
                    "response_text": "Acme is cited.",
                    "citations": ["x" * 2049],
                }
            ],
        },
    )

    assert response.status_code == 422
    async with factory() as session:
        assert list((await session.scalars(select(GeoAnalysis))).all()) == []


async def test_geo_customer_page_assets_and_openapi_contract(
    database: tuple[AsyncClient, async_sessionmaker],
) -> None:
    client, _ = database

    page = await client.get("/geo-intelligence")
    stylesheet = await client.get("/geo-intelligence.css")
    script = await client.get("/geo-intelligence.js")
    schema = (await client.get("/openapi.json")).json()

    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    assert "AI answer visibility intelligence" in page.text
    assert "does not contact external AI" in page.text
    assert 'id="geo-form"' in page.text
    assert "does not contact an AI provider or start monitoring" in page.text
    assert stylesheet.status_code == 200
    assert stylesheet.headers["content-type"].startswith("text/css")
    assert script.status_code == 200
    assert script.headers["content-type"].startswith("text/javascript")
    assert 'method:"POST"' in script.text
    assert "/geo-analyses" in script.text
    assert "textContent" in script.text
    assert "innerHTML" not in script.text

    create_path = "/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses"
    assert "post" in schema["paths"][create_path]
    citation_schema = schema["components"]["schemas"]["GeoPromptObservation"]["properties"]
    citation_items = citation_schema["citations"]["items"]
    assert citation_schema["citations"]["maxItems"] == 25
    assert citation_items["minLength"] == 1
    assert citation_items["maxLength"] == 2048
