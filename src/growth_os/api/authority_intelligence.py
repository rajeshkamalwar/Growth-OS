from collections.abc import AsyncIterator
from datetime import date, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from growth_os.api.errors import ApplicationError, NotFoundError
from growth_os.authority import AuthorityContext, BacklinkEvidence, generate_authority_opportunities
from growth_os.db.models import (
    AuditEvent,
    AuthorityOpportunityAnalysis,
    BacklinkEvidenceObservation,
    Site,
    Workspace,
    WorkspaceBusinessProfile,
    WorkspaceCompetitor,
    WorkspacePrimaryGrowthGoal,
)
from growth_os.goals import effective_goal_objective


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class BacklinkEvidenceCreate(StrictInput):
    provider: str = Field(min_length=1, max_length=50)
    external_key: str = Field(min_length=1, max_length=200)
    observed_on: date
    payload: dict[str, Any] = Field(min_length=1, max_length=40)
    source_kind: str = Field(
        default="supplied_fixture", pattern="^(supplied_fixture|supplied_evidence)$"
    )
    observed: bool = True


class BacklinkEvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    provider: str
    external_key: str
    observed_on: date
    payload: dict[str, Any]
    source_kind: str
    observed: bool
    created_at: datetime
    deduplicated: bool = False


class AuthorityAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    tenant_id: UUID
    workspace_id: UUID
    summary: dict[str, Any]
    opportunities: list[dict[str, Any]]
    outreach_drafts: list[dict[str, Any]]
    created_at: datetime
    deduplicated: bool = False


class AuthorityListResponse(BaseModel):
    items: list[AuthorityAnalysisResponse]
    total: int = Field(ge=0)


def create_authority_intelligence_router(
    session_factory: async_sessionmaker[AsyncSession],
) -> APIRouter:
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

    async def context_for(
        session: AsyncSession, tenant_id: UUID, workspace_id: UUID
    ) -> AuthorityContext:
        profile = await session.scalar(
            select(WorkspaceBusinessProfile).where(
                WorkspaceBusinessProfile.tenant_id == tenant_id,
                WorkspaceBusinessProfile.workspace_id == workspace_id,
            )
        )
        goal = await session.scalar(
            select(WorkspacePrimaryGrowthGoal).where(
                WorkspacePrimaryGrowthGoal.tenant_id == tenant_id,
                WorkspacePrimaryGrowthGoal.workspace_id == workspace_id,
            )
        )
        if profile is None or goal is None:
            raise ApplicationError(
                409,
                "business_memory_incomplete",
                "Complete the business profile and primary growth goal before creating "
                "authority opportunities",
            )
        site = await session.scalar(
            select(Site)
            .where(Site.tenant_id == tenant_id, Site.workspace_id == workspace_id)
            .order_by(Site.created_at.desc())
            .limit(1)
        )
        competitors = list(
            (
                await session.scalars(
                    select(WorkspaceCompetitor.name).where(
                        WorkspaceCompetitor.tenant_id == tenant_id,
                        WorkspaceCompetitor.workspace_id == workspace_id,
                    )
                )
            ).all()
        )
        return AuthorityContext(
            company_name=profile.company_name,
            website_url=site.url if site else "",
            objective=effective_goal_objective(goal),
            competitors=tuple(competitors),
        )

    async def evidence_for(
        session: AsyncSession, tenant_id: UUID, workspace_id: UUID
    ) -> tuple[BacklinkEvidence, ...]:
        rows = list(
            (
                await session.scalars(
                    select(BacklinkEvidenceObservation)
                    .where(
                        BacklinkEvidenceObservation.tenant_id == tenant_id,
                        BacklinkEvidenceObservation.workspace_id == workspace_id,
                    )
                    .order_by(BacklinkEvidenceObservation.observed_on.desc())
                    .limit(200)
                )
            ).all()
        )
        return tuple(
            BacklinkEvidence(
                source_type="backlink_evidence",
                source_id=str(r.id),
                observed_on=r.observed_on,
                observed=r.observed,
                payload=r.payload,
            )
            for r in rows
        )

    async def audit(
        session: AsyncSession,
        tenant_id: UUID,
        event: str,
        resource: str,
        resource_id: UUID,
        details: dict[str, object],
    ) -> None:
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type=event,
                resource_type=resource,
                resource_id=resource_id,
                actor_id=None,
                details=details,
            )
        )

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/backlink-evidence",
        response_model=BacklinkEvidenceResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def ingest_evidence(
        tenant_id: TenantId, workspace_id: UUID, payload: BacklinkEvidenceCreate, session: Session
    ) -> BacklinkEvidenceResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        if (
            "referring_domain" not in payload.payload
            and "domain" not in payload.payload
            and "source_domain" not in payload.payload
        ):
            raise ApplicationError(
                422,
                "missing_referring_domain",
                "Evidence must include a referring_domain, domain, or source_domain",
            )
        existing = await session.scalar(
            select(BacklinkEvidenceObservation).where(
                BacklinkEvidenceObservation.tenant_id == tenant_id,
                BacklinkEvidenceObservation.workspace_id == workspace_id,
                BacklinkEvidenceObservation.provider == payload.provider,
                BacklinkEvidenceObservation.external_key == payload.external_key,
                BacklinkEvidenceObservation.observed_on == payload.observed_on,
            )
        )
        if existing is not None:
            return BacklinkEvidenceResponse.model_validate(existing).model_copy(
                update={"deduplicated": True}
            )
        row = BacklinkEvidenceObservation(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            provider=payload.provider,
            external_key=payload.external_key,
            observed_on=payload.observed_on,
            payload=payload.payload,
            source_kind=payload.source_kind,
            observed=payload.observed,
        )
        session.add(row)
        await session.flush()
        await audit(
            session,
            tenant_id,
            "backlink_evidence.ingested",
            "backlink_evidence",
            row.id,
            {
                "workspace_id": str(workspace_id),
                "source_kind": payload.source_kind,
                "external_side_effects": "none",
            },
        )
        await session.commit()
        return BacklinkEvidenceResponse.model_validate(row)

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/authority-opportunities",
        response_model=AuthorityAnalysisResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_analysis(
        tenant_id: TenantId, workspace_id: UUID, session: Session
    ) -> AuthorityAnalysisResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        result = generate_authority_opportunities(
            context=await context_for(session, tenant_id, workspace_id),
            evidence=await evidence_for(session, tenant_id, workspace_id),
        )
        existing = await session.scalar(
            select(AuthorityOpportunityAnalysis).where(
                AuthorityOpportunityAnalysis.tenant_id == tenant_id,
                AuthorityOpportunityAnalysis.workspace_id == workspace_id,
                AuthorityOpportunityAnalysis.input_hash == result.input_hash,
            )
        )
        if existing is not None:
            return AuthorityAnalysisResponse.model_validate(existing).model_copy(
                update={"deduplicated": True}
            )
        row = AuthorityOpportunityAnalysis(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            input_hash=result.input_hash,
            summary=result.summary,
            opportunities=list(result.opportunities),
            outreach_drafts=list(result.outreach_drafts),
        )
        session.add(row)
        await session.flush()
        await audit(
            session,
            tenant_id,
            "authority_opportunities.created",
            "authority_opportunity_analysis",
            row.id,
            {
                "workspace_id": str(workspace_id),
                "opportunity_count": len(result.opportunities),
                "outreach_sent": False,
            },
        )
        await session.commit()
        return AuthorityAnalysisResponse.model_validate(row)

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/authority-opportunities",
        response_model=AuthorityListResponse,
    )
    async def list_analyses(
        tenant_id: TenantId, workspace_id: UUID, session: Session
    ) -> AuthorityListResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        rows = list(
            (
                await session.scalars(
                    select(AuthorityOpportunityAnalysis)
                    .where(
                        AuthorityOpportunityAnalysis.tenant_id == tenant_id,
                        AuthorityOpportunityAnalysis.workspace_id == workspace_id,
                    )
                    .order_by(AuthorityOpportunityAnalysis.created_at.desc())
                )
            ).all()
        )
        return AuthorityListResponse(
            items=[AuthorityAnalysisResponse.model_validate(r) for r in rows], total=len(rows)
        )

    return router
