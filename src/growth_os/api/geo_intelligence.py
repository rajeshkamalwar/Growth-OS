from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from growth_os.api.errors import ApplicationError, NotFoundError
from growth_os.db.models import (
    AuditEvent,
    GeoAnalysis,
    GeoAnalysisStatus,
    GeoOpportunity,
    GeoOpportunityPriority,
    Workspace,
)
from growth_os.geo import GeoPromptObservationInput, analyze_geo_observations

CitationString = Annotated[str, Field(min_length=1, max_length=2048)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class GeoPromptObservation(StrictInput):
    prompt: str = Field(min_length=1, max_length=2000)
    response_text: str = Field(max_length=50_000)
    provider: str = Field(default="cached", min_length=1, max_length=80)
    observed_at: str | None = Field(default=None, max_length=80)
    citations: list[CitationString] = Field(default_factory=list, max_length=25)


class GeoAnalysisCreate(StrictInput):
    brand_name: str = Field(min_length=1, max_length=200)
    competitors: list[str] = Field(default_factory=list, max_length=25)
    observations: list[GeoPromptObservation] = Field(min_length=1, max_length=25)


class GeoOpportunityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    opportunity_type: str
    priority: GeoOpportunityPriority
    title: str
    explanation: str
    recommendation: str
    evidence: dict[str, Any]
    confidence: str


class GeoAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    tenant_id: UUID
    workspace_id: UUID
    source_kind: str
    status: GeoAnalysisStatus
    prompt_count: int
    visibility_score: int
    summary: dict[str, Any]
    opportunities: list[GeoOpportunityResponse]
    created_at: datetime
    deduplicated: bool = False


class GeoAnalysisListResponse(BaseModel):
    items: list[GeoAnalysisResponse]
    total: int = Field(ge=0)


def create_geo_intelligence_router(session_factory: async_sessionmaker[AsyncSession]) -> APIRouter:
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

    async def owned_workspace(session: AsyncSession, tenant_id: UUID, workspace_id: UUID) -> None:
        found = await session.scalar(
            select(Workspace.id).where(
                Workspace.id == workspace_id, Workspace.tenant_id == tenant_id
            )
        )
        if found is None:
            raise NotFoundError

    async def response_for(
        session: AsyncSession, analysis: GeoAnalysis, *, deduplicated: bool = False
    ) -> GeoAnalysisResponse:
        opportunities = list(
            (
                await session.scalars(
                    select(GeoOpportunity)
                    .where(
                        GeoOpportunity.tenant_id == analysis.tenant_id,
                        GeoOpportunity.analysis_id == analysis.id,
                    )
                    .order_by(
                        case(
                            (GeoOpportunity.priority == GeoOpportunityPriority.HIGH, 0),
                            (GeoOpportunity.priority == GeoOpportunityPriority.MEDIUM, 1),
                            else_=2,
                        ),
                        GeoOpportunity.opportunity_type,
                        GeoOpportunity.title,
                    )
                )
            ).all()
        )
        return GeoAnalysisResponse(
            id=analysis.id,
            tenant_id=analysis.tenant_id,
            workspace_id=analysis.workspace_id,
            source_kind=analysis.source_kind,
            status=analysis.status,
            prompt_count=analysis.prompt_count,
            visibility_score=analysis.visibility_score,
            summary=analysis.summary,
            opportunities=[GeoOpportunityResponse.model_validate(item) for item in opportunities],
            created_at=analysis.created_at,
            deduplicated=deduplicated,
        )

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses",
        response_model=GeoAnalysisResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_analysis(
        workspace_id: UUID, payload: GeoAnalysisCreate, tenant_id: TenantId, session: Session
    ) -> GeoAnalysisResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        try:
            result = analyze_geo_observations(
                brand_name=payload.brand_name,
                competitors=tuple(payload.competitors),
                observations=tuple(
                    GeoPromptObservationInput(
                        prompt=o.prompt,
                        response_text=o.response_text,
                        provider=o.provider,
                        observed_at=o.observed_at,
                        citations=tuple(o.citations),
                    )
                    for o in payload.observations
                ),
            )
        except ValueError as error:
            raise ApplicationError(422, "invalid_geo_observation", str(error)) from error
        existing = await session.scalar(
            select(GeoAnalysis).where(
                GeoAnalysis.tenant_id == tenant_id,
                GeoAnalysis.workspace_id == workspace_id,
                GeoAnalysis.input_hash == result.input_hash,
            )
        )
        if existing is not None:
            return await response_for(session, existing, deduplicated=True)
        analysis = GeoAnalysis(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            source_kind="supplied_cached_ai",
            input_hash=result.input_hash,
            status=GeoAnalysisStatus.COMPLETED,
            prompt_count=len(payload.observations),
            visibility_score=result.visibility_score,
            summary=result.summary,
        )
        session.add(analysis)
        for item in result.opportunities:
            session.add(
                GeoOpportunity(
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    analysis_id=analysis.id,
                    fingerprint=item.fingerprint,
                    opportunity_type=item.opportunity_type,
                    priority=item.priority,
                    title=item.title,
                    explanation=item.explanation,
                    recommendation=item.recommendation,
                    evidence=item.evidence,
                    confidence=item.confidence,
                )
            )
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="geo_analysis.completed",
                resource_type="geo_analysis",
                resource_id=analysis.id,
                actor_id=None,
                details={
                    "workspace_id": str(workspace_id),
                    "source_kind": analysis.source_kind,
                    "prompt_count": len(payload.observations),
                    "opportunity_count": len(result.opportunities),
                },
            )
        )
        await session.commit()
        await session.refresh(analysis)
        return await response_for(session, analysis)

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses",
        response_model=GeoAnalysisListResponse,
    )
    async def list_analyses(
        workspace_id: UUID, tenant_id: TenantId, session: Session
    ) -> GeoAnalysisListResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        items = list(
            (
                await session.scalars(
                    select(GeoAnalysis)
                    .where(
                        GeoAnalysis.tenant_id == tenant_id, GeoAnalysis.workspace_id == workspace_id
                    )
                    .order_by(GeoAnalysis.created_at.desc(), GeoAnalysis.id.desc())
                )
            ).all()
        )
        return GeoAnalysisListResponse(
            items=[await response_for(session, item) for item in items], total=len(items)
        )

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses/{analysis_id}",
        response_model=GeoAnalysisResponse,
    )
    async def get_analysis(
        workspace_id: UUID, analysis_id: UUID, tenant_id: TenantId, session: Session
    ) -> GeoAnalysisResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        analysis = await session.scalar(
            select(GeoAnalysis).where(
                GeoAnalysis.id == analysis_id,
                GeoAnalysis.tenant_id == tenant_id,
                GeoAnalysis.workspace_id == workspace_id,
            )
        )
        if analysis is None:
            raise NotFoundError
        return await response_for(session, analysis)

    return router
