from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from growth_os.db.base import Base
from growth_os.db.models import AuditEvent, Site, Tenant, Workspace
from growth_os.main import create_app
from growth_os.repositories import FoundationRepository


@pytest.fixture
async def api() -> AsyncIterator[tuple[AsyncClient, async_sessionmaker[AsyncSession]]]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    app = create_app(readiness_probe=_ready, session_factory=factory)
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as client:
        yield client, factory
    await engine.dispose()


async def _ready() -> None:
    return None


async def setup_workspace(client: AsyncClient, label: str) -> tuple[str, str]:
    tenant = await client.post("/api/v1/tenants", json={"name": f"{label} Org"})
    tenant_id = tenant.json()["id"]
    workspace = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces",
        headers={"X-Tenant-ID": tenant_id},
        json={"name": f"{label} Workspace"},
    )
    return tenant_id, workspace.json()["id"]


def headers(tenant_id: str) -> dict[str, str]:
    return {"X-Tenant-ID": tenant_id}


def context_url(tenant_id: str, workspace_id: str) -> str:
    return f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/business-context"


async def test_context_is_exact_durable_ordered_and_read_only(
    api: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = api
    tenant_id, workspace_id = await setup_workspace(client, "Acme")
    request_headers = headers(tenant_id)
    site = await client.post(
        f"/api/v1/tenants/{tenant_id}/sites",
        headers=request_headers,
        json={"workspace_id": workspace_id, "name": "Main", "url": "https://acme.example"},
    )
    profile = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/business-profile",
        headers=request_headers,
        json={
            "company_name": "Acme",
            "business_description": "Customer supplied context",
            "locations_markets": "India, United Kingdom",
        },
    )
    goal = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/primary-growth-goal",
        headers=request_headers,
        json={"objective": "Increase qualified enquiries"},
    )
    policy = await client.post(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/autonomy-policy",
        headers=request_headers,
        json={"level": "recommend_only"},
    )
    competitors = []
    for name in ("First", "Second"):
        response = await client.post(
            f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/competitors",
            headers=request_headers,
            json={"name": name},
        )
        competitors.append(response.json())
    assert {site.status_code, profile.status_code, goal.status_code, policy.status_code} == {201}

    async with factory() as session:
        before = len(list((await session.scalars(select(AuditEvent))).all()))
    response = await client.get(context_url(tenant_id, workspace_id), headers=request_headers)
    async with factory() as session:
        after = len(list((await session.scalars(select(AuditEvent))).all()))

    assert response.status_code == 200
    body = response.json()
    assert body["workspace"]["id"] == workspace_id
    assert body["sites"] == [site.json()]
    assert body["sites_total"] == 1
    assert body["business_profile"] == profile.json()
    assert body["business_profile"]["locations_markets"] == "India, United Kingdom"
    assert body["primary_goal"] == goal.json()
    assert body["competitors"] == sorted(
        competitors, key=lambda item: (item["created_at"], item["id"])
    )
    assert body["competitors_total"] == 2
    assert body["is_context_truncated"] is False
    assert body["autonomy_preference"] == policy.json()
    assert body["autonomy_preference"]["is_paused"] is True
    assert body["onboarding_status"]["is_foundation_complete"] is True
    assert after == before

    archived = await client.patch(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/competitors/{competitors[0]['id']}",
        headers=request_headers,
        json={"is_archived": True},
    )
    assert archived.status_code == 200
    refreshed = (
        await client.get(context_url(tenant_id, workspace_id), headers=request_headers)
    ).json()
    assert [item["id"] for item in refreshed["competitors"]] == [competitors[1]["id"]]
    assert refreshed["competitors_total"] == 1


async def test_context_empty_and_cross_tenant_are_non_disclosing(
    api: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _factory = api
    tenant_a, workspace_a = await setup_workspace(client, "A")
    _tenant_b, workspace_b = await setup_workspace(client, "B")

    empty = await client.get(context_url(tenant_a, workspace_a), headers=headers(tenant_a))
    assert empty.status_code == 200
    assert empty.json()["sites"] == []
    assert empty.json()["sites_total"] == 0
    assert empty.json()["competitors"] == []
    assert empty.json()["competitors_total"] == 0
    assert empty.json()["business_profile"] is None
    assert empty.json()["primary_goal"] is None
    assert empty.json()["autonomy_preference"] is None

    expected = {"error": {"code": "not_found", "message": "Resource not found"}}
    for workspace_id in (workspace_b, str(uuid4())):
        response = await client.get(context_url(tenant_a, workspace_id), headers=headers(tenant_a))
        assert response.status_code == 404
        assert response.json() == expected


async def test_locations_markets_is_optional_bounded_and_patchable(
    api: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _factory = api
    tenant_id, workspace_id = await setup_workspace(client, "Profile")
    url = f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/business-profile"
    request_headers = headers(tenant_id)

    created = await client.post(url, headers=request_headers, json={"company_name": "Acme"})
    assert created.status_code == 201
    assert created.json()["locations_markets"] is None
    too_long = await client.patch(
        url, headers=request_headers, json={"locations_markets": "x" * 4001}
    )
    assert too_long.status_code == 422
    patched = await client.patch(
        url, headers=request_headers, json={"locations_markets": "APAC and Europe"}
    )
    assert patched.status_code == 200
    assert patched.json()["locations_markets"] == "APAC and Europe"


async def test_foundation_onboarding_mutations_are_value_redacted(
    api: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = api
    tenant_id, workspace_id = await setup_workspace(client, "Secret Tenant Name")
    request_headers = headers(tenant_id)
    site = await client.post(
        f"/api/v1/tenants/{tenant_id}/sites",
        headers=request_headers,
        json={
            "workspace_id": workspace_id,
            "name": "Secret Site Name",
            "url": "https://secret.example/path",
        },
    )
    assert site.status_code == 201
    await client.patch(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}",
        headers=request_headers,
        json={"name": "Secret Workspace Rename"},
    )

    async with factory() as session:
        events = list(
            (await session.scalars(select(AuditEvent).order_by(AuditEvent.created_at))).all()
        )
    event_types = {event.event_type for event in events}
    assert {
        "tenant.created",
        "workspace.created",
        "site.created",
        "workspace.updated",
    } <= event_types
    details = str([event.details for event in events])
    for secret in ("Secret", "https://", "example/path"):
        assert secret not in details


async def test_failed_tenant_transaction_leaves_no_tenant_or_audit(
    api: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api

    async def fail_commit(_repository: FoundationRepository) -> None:
        raise RuntimeError("forced transaction failure")

    monkeypatch.setattr(FoundationRepository, "commit", fail_commit)
    response = await client.post("/api/v1/tenants", json={"name": "Rollback"})
    assert response.status_code == 500
    async with factory() as session:
        assert await session.scalar(select(func.count()).select_from(Tenant)) == 0
        assert await session.scalar(select(func.count()).select_from(AuditEvent)) == 0


async def test_failed_site_transaction_leaves_no_site_or_site_audit(
    api: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api
    tenant_id, workspace_id = await setup_workspace(client, "Rollback")

    async def fail_commit(_repository: FoundationRepository) -> None:
        raise RuntimeError("forced transaction failure")

    monkeypatch.setattr(FoundationRepository, "commit", fail_commit)
    response = await client.post(
        f"/api/v1/tenants/{tenant_id}/sites",
        headers=headers(tenant_id),
        json={"workspace_id": workspace_id, "name": "Nope", "url": "https://nope.example"},
    )
    assert response.status_code == 500
    async with factory() as session:
        assert await session.scalar(select(func.count()).select_from(Site)) == 0
        site_audits = list(
            (
                await session.scalars(select(AuditEvent).where(AuditEvent.resource_type == "site"))
            ).all()
        )
    assert site_audits == []


@pytest.mark.parametrize("failure_method", ["flush", "commit"])
async def test_failed_workspace_update_restores_value_without_audit(
    api: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
    failure_method: str,
) -> None:
    client, factory = api
    tenant_id, workspace_id = await setup_workspace(client, "Original")

    async def fail_transaction(_repository: FoundationRepository) -> None:
        raise RuntimeError("forced transaction failure")

    monkeypatch.setattr(FoundationRepository, failure_method, fail_transaction)
    response = await client.patch(
        f"/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}",
        headers=headers(tenant_id),
        json={"name": "Changed"},
    )
    assert response.status_code == 500
    async with factory() as session:
        workspace = await session.get(Workspace, UUID(workspace_id))
        updated_audits = list(
            (
                await session.scalars(
                    select(AuditEvent).where(AuditEvent.event_type == "workspace.updated")
                )
            ).all()
        )
    assert workspace is not None and workspace.name == "Original Workspace"
    assert updated_audits == []
