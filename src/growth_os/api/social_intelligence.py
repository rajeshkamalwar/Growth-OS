from collections.abc import AsyncIterator
from datetime import date, datetime
from math import isfinite
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from growth_os.api.errors import ApplicationError, NotFoundError
from growth_os.db.models import (
    AuditEvent,
    GeoAnalysis,
    SocialContentDraft,
    SocialDraftStatus,
    SocialPerformanceObservation,
    SocialStrategy,
    WebsiteAnalysis,
    Workspace,
    WorkspaceBusinessProfile,
    WorkspacePrimaryGrowthGoal,
)
from growth_os.goals import effective_goal_objective
from growth_os.social import (
    SUPPORTED_CHANNELS,
    SocialContext,
    SocialEvidence,
    generate_social_strategy,
)


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SocialStrategyCreate(StrictInput):
    channels: list[str] = Field(min_length=1, max_length=4)
    calendar_start: date


class SocialPerformanceCreate(StrictInput):
    provider: str = Field(min_length=1, max_length=50)
    external_key: str = Field(min_length=1, max_length=200)
    channel: str = Field(min_length=1, max_length=30)
    observed_on: date
    metrics: dict[str, int | float] = Field(min_length=1, max_length=20)


class SocialDraftStatusUpdate(StrictInput):
    status: SocialDraftStatus


class SocialDraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    channel: str
    scheduled_for: date
    content_pillar: str
    brief: str
    body: str
    call_to_action: str
    evidence: dict[str, Any]
    status: SocialDraftStatus
    created_at: datetime


class SocialStrategyResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    workspace_id: UUID
    channels: list[str]
    calendar_start: date
    strategy: dict[str, Any]
    drafts: list[SocialDraftResponse]
    created_at: datetime
    deduplicated: bool = False


class SocialStrategyListResponse(BaseModel):
    items: list[SocialStrategyResponse]
    total: int = Field(ge=0)


class SocialPerformanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    provider: str
    external_key: str
    channel: str
    observed_on: date
    metrics: dict[str, Any]
    source_kind: str
    created_at: datetime
    deduplicated: bool = False


def create_social_intelligence_router(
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

    async def strategy_response(
        session: AsyncSession, strategy: SocialStrategy, *, deduplicated: bool = False
    ) -> SocialStrategyResponse:
        drafts = list(
            (
                await session.scalars(
                    select(SocialContentDraft)
                    .where(
                        SocialContentDraft.tenant_id == strategy.tenant_id,
                        SocialContentDraft.strategy_id == strategy.id,
                    )
                    .order_by(SocialContentDraft.scheduled_for, SocialContentDraft.channel)
                )
            ).all()
        )
        return SocialStrategyResponse(
            id=strategy.id,
            tenant_id=strategy.tenant_id,
            workspace_id=strategy.workspace_id,
            channels=list(strategy.channels),
            calendar_start=strategy.calendar_start,
            strategy=strategy.strategy,
            drafts=[SocialDraftResponse.model_validate(item) for item in drafts],
            created_at=strategy.created_at,
            deduplicated=deduplicated,
        )

    async def context_for(
        session: AsyncSession, tenant_id: UUID, workspace_id: UUID
    ) -> SocialContext:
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
                "Complete the business profile and primary growth goal before creating a strategy",
            )
        return SocialContext(
            company_name=profile.company_name,
            business_description=profile.business_description or "",
            products_services=profile.products_services or "",
            target_audience=profile.target_audience or "",
            positioning=profile.positioning or "",
            brand_voice=profile.brand_voice or "",
            objective=effective_goal_objective(goal),
            success_definition=goal.success_definition or "",
        )

    async def evidence_for(
        session: AsyncSession, tenant_id: UUID, workspace_id: UUID
    ) -> tuple[SocialEvidence, ...]:
        evidence: list[SocialEvidence] = []
        website = await session.scalar(
            select(WebsiteAnalysis)
            .where(
                WebsiteAnalysis.tenant_id == tenant_id,
                WebsiteAnalysis.workspace_id == workspace_id,
            )
            .order_by(WebsiteAnalysis.created_at.desc())
            .limit(1)
        )
        if website is not None:
            evidence.append(
                SocialEvidence("website_analysis", str(website.id), website.summary, observed=True)
            )
        geo = await session.scalar(
            select(GeoAnalysis)
            .where(GeoAnalysis.tenant_id == tenant_id, GeoAnalysis.workspace_id == workspace_id)
            .order_by(GeoAnalysis.created_at.desc())
            .limit(1)
        )
        if geo is not None:
            evidence.append(SocialEvidence("geo_analysis", str(geo.id), geo.summary, observed=True))
        performance = list(
            (
                await session.scalars(
                    select(SocialPerformanceObservation)
                    .where(
                        SocialPerformanceObservation.tenant_id == tenant_id,
                        SocialPerformanceObservation.workspace_id == workspace_id,
                    )
                    .order_by(SocialPerformanceObservation.observed_on.desc())
                    .limit(20)
                )
            ).all()
        )
        for item in performance:
            evidence.append(
                SocialEvidence(
                    "social_performance",
                    str(item.id),
                    {
                        "provider": item.provider,
                        "channel": item.channel,
                        "observed_on": item.observed_on.isoformat(),
                        "metrics": item.metrics,
                        "source_kind": item.source_kind,
                    },
                    observed=True,
                )
            )
        return tuple(evidence)

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/social-strategies",
        response_model=SocialStrategyResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_strategy(
        workspace_id: UUID, payload: SocialStrategyCreate, tenant_id: TenantId, session: Session
    ) -> SocialStrategyResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        context = await context_for(session, tenant_id, workspace_id)
        evidence = await evidence_for(session, tenant_id, workspace_id)
        try:
            result = generate_social_strategy(
                context=context,
                channels=tuple(payload.channels),
                start_date=payload.calendar_start,
                evidence=evidence,
            )
        except ValueError as error:
            raise ApplicationError(422, "invalid_social_strategy", str(error)) from error
        existing = await session.scalar(
            select(SocialStrategy).where(
                SocialStrategy.tenant_id == tenant_id,
                SocialStrategy.workspace_id == workspace_id,
                SocialStrategy.input_hash == result.input_hash,
            )
        )
        if existing is not None:
            return await strategy_response(session, existing, deduplicated=True)
        strategy = SocialStrategy(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            input_hash=result.input_hash,
            channels=[item.channel for item in result.drafts],
            calendar_start=payload.calendar_start,
            strategy=result.strategy,
        )
        session.add(strategy)
        await session.flush()
        for item in result.drafts:
            session.add(
                SocialContentDraft(
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    strategy_id=strategy.id,
                    channel=item.channel,
                    scheduled_for=item.scheduled_for,
                    content_pillar=item.content_pillar,
                    brief=item.brief,
                    body=item.body,
                    call_to_action=item.call_to_action,
                    evidence=item.evidence,
                    status=SocialDraftStatus.DRAFT,
                )
            )
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="social_strategy.created",
                resource_type="social_strategy",
                resource_id=strategy.id,
                details={
                    "workspace_id": str(workspace_id),
                    "channels": [item.channel for item in result.drafts],
                    "draft_count": len(result.drafts),
                    "evidence_count": len(evidence),
                    "publishing_attempted": False,
                },
            )
        )
        await session.commit()
        await session.refresh(strategy)
        return await strategy_response(session, strategy)

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/social-strategies",
        response_model=SocialStrategyListResponse,
    )
    async def list_strategies(
        workspace_id: UUID, tenant_id: TenantId, session: Session
    ) -> SocialStrategyListResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        strategies = list(
            (
                await session.scalars(
                    select(SocialStrategy)
                    .where(
                        SocialStrategy.tenant_id == tenant_id,
                        SocialStrategy.workspace_id == workspace_id,
                    )
                    .order_by(SocialStrategy.created_at.desc())
                )
            ).all()
        )
        return SocialStrategyListResponse(
            items=[await strategy_response(session, item) for item in strategies],
            total=len(strategies),
        )

    @router.patch(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/social-drafts/{draft_id}/status",
        response_model=SocialDraftResponse,
    )
    async def update_draft_status(
        workspace_id: UUID,
        draft_id: UUID,
        payload: SocialDraftStatusUpdate,
        tenant_id: TenantId,
        session: Session,
    ) -> SocialDraftResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        draft = await session.scalar(
            select(SocialContentDraft).where(
                SocialContentDraft.id == draft_id,
                SocialContentDraft.tenant_id == tenant_id,
                SocialContentDraft.workspace_id == workspace_id,
            )
        )
        if draft is None:
            raise NotFoundError
        allowed = {
            SocialDraftStatus.DRAFT: {SocialDraftStatus.IN_REVIEW},
            SocialDraftStatus.IN_REVIEW: {
                SocialDraftStatus.APPROVED,
                SocialDraftStatus.REJECTED,
                SocialDraftStatus.DRAFT,
            },
            SocialDraftStatus.APPROVED: {SocialDraftStatus.DRAFT},
            SocialDraftStatus.REJECTED: {SocialDraftStatus.DRAFT},
        }
        if payload.status not in allowed[draft.status]:
            raise ApplicationError(
                409, "invalid_state_transition", "Invalid draft status transition"
            )
        previous = draft.status
        draft.status = payload.status
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="social_draft.status_changed",
                resource_type="social_content_draft",
                resource_id=draft.id,
                details={
                    "workspace_id": str(workspace_id),
                    "from": previous.value,
                    "to": payload.status.value,
                    "publishing_attempted": False,
                },
            )
        )
        await session.commit()
        await session.refresh(draft)
        return SocialDraftResponse.model_validate(draft)

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/social-performance",
        response_model=SocialPerformanceResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def ingest_performance(
        workspace_id: UUID,
        payload: SocialPerformanceCreate,
        tenant_id: TenantId,
        session: Session,
    ) -> SocialPerformanceResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        provider = payload.provider.casefold()
        channel = payload.channel.casefold()
        if channel not in SUPPORTED_CHANNELS:
            raise ApplicationError(422, "invalid_social_performance", "Unsupported social channel")
        if any(
            isinstance(value, bool) or not isfinite(value) or value < 0
            for value in payload.metrics.values()
        ):
            raise ApplicationError(
                422,
                "invalid_social_performance",
                "Metrics must be finite, non-negative numbers",
            )
        existing = await session.scalar(
            select(SocialPerformanceObservation).where(
                SocialPerformanceObservation.tenant_id == tenant_id,
                SocialPerformanceObservation.workspace_id == workspace_id,
                SocialPerformanceObservation.provider == provider,
                SocialPerformanceObservation.external_key == payload.external_key,
                SocialPerformanceObservation.observed_on == payload.observed_on,
            )
        )
        if existing is not None:
            return SocialPerformanceResponse.model_validate(existing).model_copy(
                update={"deduplicated": True}
            )
        observation = SocialPerformanceObservation(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            provider=provider,
            external_key=payload.external_key,
            channel=channel,
            observed_on=payload.observed_on,
            metrics=dict(payload.metrics),
            source_kind="supplied_fixture",
        )
        session.add(observation)
        await session.flush()
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="social_performance.ingested",
                resource_type="social_performance_observation",
                resource_id=observation.id,
                details={
                    "workspace_id": str(workspace_id),
                    "provider": provider,
                    "channel": channel,
                    "source_kind": "supplied_fixture",
                },
            )
        )
        await session.commit()
        await session.refresh(observation)
        return SocialPerformanceResponse.model_validate(observation)

    return router
