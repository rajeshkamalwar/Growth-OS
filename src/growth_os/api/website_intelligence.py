from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from growth_os.api.errors import ApplicationError, NotFoundError
from growth_os.db.models import (
    AuditEvent,
    SeoFinding,
    SeoFindingSeverity,
    Site,
    WebsiteAnalysis,
    WebsiteAnalysisStatus,
    Workspace,
)
from growth_os.seo import PageInput, analyze_pages


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class WebsitePageObservation(StrictInput):
    url: AnyHttpUrl
    html: str = Field(max_length=1_000_000)
    status_code: int = Field(default=200, ge=100, le=599)


class WebsiteAnalysisCreate(StrictInput):
    site_id: UUID
    pages: list[WebsitePageObservation] = Field(min_length=1, max_length=25)


class SeoFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category: str
    severity: SeoFindingSeverity
    title: str
    explanation: str
    recommendation: str
    source_url: str
    evidence: dict[str, Any]
    confidence: str


class WebsiteAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    tenant_id: UUID
    workspace_id: UUID
    site_id: UUID
    source_kind: str
    status: WebsiteAnalysisStatus
    page_count: int
    health_score: int
    summary: dict[str, Any]
    findings: list[SeoFindingResponse]
    created_at: datetime
    deduplicated: bool = False


class WebsiteAnalysisListResponse(BaseModel):
    items: list[WebsiteAnalysisResponse]
    total: int = Field(ge=0)


def create_website_intelligence_router(
    session_factory: async_sessionmaker[AsyncSession],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    async def get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    Session = Annotated[AsyncSession, Depends(get_session)]

    def tenant_context(
        tenant_id: UUID,
        x_tenant_id: Annotated[UUID, Header(alias="X-Tenant-ID")],
    ) -> UUID:
        if tenant_id != x_tenant_id:
            raise NotFoundError
        return tenant_id

    TenantId = Annotated[UUID, Depends(tenant_context)]

    async def owned_workspace(session: AsyncSession, tenant_id: UUID, workspace_id: UUID) -> None:
        found = await session.scalar(
            select(Workspace.id).where(
                Workspace.id == workspace_id, Workspace.tenant_id == tenant_id
            )
        )
        if found is None:
            raise NotFoundError

    async def owned_site(
        session: AsyncSession, tenant_id: UUID, workspace_id: UUID, site_id: UUID
    ) -> Site:
        site = await session.scalar(
            select(Site).where(
                Site.id == site_id,
                Site.tenant_id == tenant_id,
                Site.workspace_id == workspace_id,
            )
        )
        if site is None:
            raise NotFoundError
        return site

    async def response_for(
        session: AsyncSession, analysis: WebsiteAnalysis, *, deduplicated: bool = False
    ) -> WebsiteAnalysisResponse:
        findings = list(
            (
                await session.scalars(
                    select(SeoFinding)
                    .where(
                        SeoFinding.tenant_id == analysis.tenant_id,
                        SeoFinding.analysis_id == analysis.id,
                    )
                    .order_by(
                        case(
                            (SeoFinding.severity == SeoFindingSeverity.HIGH, 0),
                            (SeoFinding.severity == SeoFindingSeverity.MEDIUM, 1),
                            else_=2,
                        ),
                        SeoFinding.category,
                        SeoFinding.source_url,
                        SeoFinding.title,
                    )
                )
            ).all()
        )
        return WebsiteAnalysisResponse(
            id=analysis.id,
            tenant_id=analysis.tenant_id,
            workspace_id=analysis.workspace_id,
            site_id=analysis.site_id,
            source_kind=analysis.source_kind,
            status=analysis.status,
            page_count=analysis.page_count,
            health_score=analysis.health_score,
            summary=analysis.summary,
            findings=[SeoFindingResponse.model_validate(item) for item in findings],
            created_at=analysis.created_at,
            deduplicated=deduplicated,
        )

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/website-analyses",
        response_model=WebsiteAnalysisResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_analysis(
        workspace_id: UUID,
        payload: WebsiteAnalysisCreate,
        tenant_id: TenantId,
        session: Session,
    ) -> WebsiteAnalysisResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        site = await owned_site(session, tenant_id, workspace_id, payload.site_id)
        try:
            result = analyze_pages(
                site_url=site.url,
                pages=tuple(
                    PageInput(url=str(page.url), html=page.html, status_code=page.status_code)
                    for page in payload.pages
                ),
            )
        except ValueError as error:
            raise ApplicationError(422, "invalid_observation", str(error)) from error

        existing = await session.scalar(
            select(WebsiteAnalysis).where(
                WebsiteAnalysis.tenant_id == tenant_id,
                WebsiteAnalysis.workspace_id == workspace_id,
                WebsiteAnalysis.site_id == site.id,
                WebsiteAnalysis.input_hash == result.input_hash,
            )
        )
        if existing is not None:
            return await response_for(session, existing, deduplicated=True)

        analysis = WebsiteAnalysis(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            site_id=site.id,
            source_kind="supplied_html",
            input_hash=result.input_hash,
            status=WebsiteAnalysisStatus.COMPLETED,
            page_count=len(payload.pages),
            health_score=result.health_score,
            summary=result.summary,
        )
        session.add(analysis)
        await session.flush()
        for item in result.findings:
            session.add(
                SeoFinding(
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    site_id=site.id,
                    analysis_id=analysis.id,
                    fingerprint=item.fingerprint,
                    category=item.category,
                    severity=item.severity,
                    title=item.title,
                    explanation=item.explanation,
                    recommendation=item.recommendation,
                    source_url=item.source_url,
                    evidence=item.evidence,
                    confidence=item.confidence,
                )
            )
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="website_analysis.completed",
                resource_type="website_analysis",
                resource_id=analysis.id,
                actor_id=None,
                details={
                    "workspace_id": str(workspace_id),
                    "site_id": str(site.id),
                    "source_kind": "supplied_html",
                    "page_count": len(payload.pages),
                    "finding_count": len(result.findings),
                },
            )
        )
        await session.commit()
        await session.refresh(analysis)
        return await response_for(session, analysis)

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/website-analyses",
        response_model=WebsiteAnalysisListResponse,
    )
    async def list_analyses(
        workspace_id: UUID, tenant_id: TenantId, session: Session
    ) -> WebsiteAnalysisListResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        analyses = list(
            (
                await session.scalars(
                    select(WebsiteAnalysis)
                    .where(
                        WebsiteAnalysis.tenant_id == tenant_id,
                        WebsiteAnalysis.workspace_id == workspace_id,
                    )
                    .order_by(WebsiteAnalysis.created_at.desc(), WebsiteAnalysis.id.desc())
                    .limit(50)
                )
            ).all()
        )
        return WebsiteAnalysisListResponse(
            items=[await response_for(session, item) for item in analyses], total=len(analyses)
        )

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/website-analyses/{analysis_id}",
        response_model=WebsiteAnalysisResponse,
    )
    async def get_analysis(
        workspace_id: UUID, analysis_id: UUID, tenant_id: TenantId, session: Session
    ) -> WebsiteAnalysisResponse:
        analysis = await session.scalar(
            select(WebsiteAnalysis).where(
                WebsiteAnalysis.id == analysis_id,
                WebsiteAnalysis.tenant_id == tenant_id,
                WebsiteAnalysis.workspace_id == workspace_id,
            )
        )
        if analysis is None:
            raise NotFoundError
        return await response_for(session, analysis)

    return router
