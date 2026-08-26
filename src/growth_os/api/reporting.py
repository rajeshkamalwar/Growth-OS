from collections.abc import AsyncIterator
from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from growth_os.api.errors import NotFoundError
from growth_os.db.models import CustomerReport, Workspace
from growth_os.reporting import build_customer_dashboard, generate_customer_report


class DashboardResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    tenant_id: str
    workspace_id: str
    report_date: str
    generated_at: str
    truth_policy: str
    summary: dict[str, Any]
    business_memory: dict[str, Any]
    customer_assets: dict[str, Any]
    metrics: list[dict[str, Any]]
    priorities: list[dict[str, Any]]
    findings: dict[str, list[dict[str, Any]]]
    monitoring: dict[str, Any]
    approvals: list[dict[str, Any]]
    audit_history: list[dict[str, Any]]
    evidence_quality: dict[str, Any]
    provenance: dict[str, Any]
    content_hash: str


class ReportHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    report_date: date
    content_hash: str
    created_at: Any


class ReportHistoryResponse(BaseModel):
    items: list[ReportHistoryItem]
    total: int = Field(ge=0)


class GenerateReportResponse(BaseModel):
    report: DashboardResponse
    report_id: UUID
    deduplicated: bool


def create_reporting_router(session_factory: async_sessionmaker[AsyncSession]) -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    async def get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    Session = Annotated[AsyncSession, Depends(get_session)]

    def tenant_context(
        tenant_id: UUID, x_tenant_id: Annotated[UUID, Header(alias="X-Tenant-ID")]
    ) -> UUID:
        if tenant_id != x_tenant_id:
            raise NotFoundError
        return tenant_id

    TenantId = Annotated[UUID, Depends(tenant_context)]

    async def ensure_workspace(session: AsyncSession, tenant_id: UUID, workspace_id: UUID) -> None:
        found = await session.scalar(
            select(Workspace.id).where(
                Workspace.id == workspace_id, Workspace.tenant_id == tenant_id
            )
        )
        if found is None:
            raise NotFoundError

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/dashboard", response_model=DashboardResponse
    )
    async def dashboard(
        tenant_id: TenantId, workspace_id: UUID, session: Session
    ) -> dict[str, Any]:
        await ensure_workspace(session, tenant_id, workspace_id)
        return await build_customer_dashboard(session, tenant_id, workspace_id)

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/reports",
        response_model=GenerateReportResponse,
        status_code=201,
    )
    async def generate_report(
        tenant_id: TenantId, workspace_id: UUID, session: Session
    ) -> GenerateReportResponse:
        await ensure_workspace(session, tenant_id, workspace_id)
        report, deduped = await generate_customer_report(session, tenant_id, workspace_id)
        return GenerateReportResponse(
            report=DashboardResponse.model_validate(report.payload),
            report_id=report.id,
            deduplicated=deduped,
        )

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/reports",
        response_model=ReportHistoryResponse,
    )
    async def report_history(
        tenant_id: TenantId, workspace_id: UUID, session: Session
    ) -> ReportHistoryResponse:
        await ensure_workspace(session, tenant_id, workspace_id)
        items = list(
            (
                await session.scalars(
                    select(CustomerReport)
                    .where(
                        CustomerReport.tenant_id == tenant_id,
                        CustomerReport.workspace_id == workspace_id,
                    )
                    .order_by(CustomerReport.report_date.desc(), CustomerReport.created_at.desc())
                )
            ).all()
        )
        return ReportHistoryResponse(
            items=[ReportHistoryItem.model_validate(item) for item in items], total=len(items)
        )

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/reports/{report_id}",
        response_model=DashboardResponse,
    )
    async def report_detail(
        tenant_id: TenantId, workspace_id: UUID, report_id: UUID, session: Session
    ) -> dict[str, Any]:
        await ensure_workspace(session, tenant_id, workspace_id)
        report = await session.scalar(
            select(CustomerReport).where(
                CustomerReport.id == report_id,
                CustomerReport.tenant_id == tenant_id,
                CustomerReport.workspace_id == workspace_id,
            )
        )
        if report is None:
            raise NotFoundError
        return report.payload

    return router
