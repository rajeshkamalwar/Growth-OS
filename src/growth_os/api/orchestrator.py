from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from growth_os.api.errors import NotFoundError
from growth_os.db.models import (
    AuditEvent,
    AuthorityOpportunityAnalysis,
    GeoOpportunity,
    GrowthRecommendation,
    GrowthRecommendationStatus,
    MonitoringCycle,
    MonitoringCycleStatus,
    SeoFinding,
    SocialContentDraft,
    SocialPerformanceObservation,
    Workspace,
    WorkspaceAutonomyPolicy,
    WorkspacePrimaryGrowthGoal,
)
from growth_os.goals import effective_goal_objective
from growth_os.orchestrator import build_growth_queue


class RecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    domain: str
    title: str
    recommendation: str
    status: GrowthRecommendationStatus
    priority_score: int
    confidence: str
    risk_level: str
    requires_approval: bool
    impact: int
    freshness: int
    cost: int
    policy_factor: int
    evidence: dict[str, Any]
    created_at: datetime


class MonitoringCycleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    tenant_id: UUID
    workspace_id: UUID
    input_hash: str
    status: MonitoringCycleStatus
    is_paused: bool
    is_killed: bool
    summary: dict[str, Any]
    change_set: dict[str, Any]
    failures: list[dict[str, Any]]
    recommendations: list[RecommendationResponse]
    deduplicated: bool = False
    created_at: datetime


class MonitoringCycleListResponse(BaseModel):
    items: list[MonitoringCycleResponse]
    total: int = Field(ge=0)


class CycleControlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_status: MonitoringCycleStatus | None = None


def create_orchestrator_router(session_factory: async_sessionmaker[AsyncSession]) -> APIRouter:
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
        session: AsyncSession, cycle: MonitoringCycle, *, deduplicated: bool = False
    ) -> MonitoringCycleResponse:
        recs = list(
            (
                await session.scalars(
                    select(GrowthRecommendation)
                    .where(
                        GrowthRecommendation.tenant_id == cycle.tenant_id,
                        GrowthRecommendation.cycle_id == cycle.id,
                    )
                    .order_by(
                        GrowthRecommendation.priority_score.desc(),
                        GrowthRecommendation.domain,
                        GrowthRecommendation.created_at,
                    )
                )
            ).all()
        )
        return MonitoringCycleResponse(
            id=cycle.id,
            tenant_id=cycle.tenant_id,
            workspace_id=cycle.workspace_id,
            input_hash=cycle.input_hash,
            status=cycle.status,
            is_paused=cycle.is_paused,
            is_killed=cycle.is_killed,
            summary=cycle.summary,
            change_set=cycle.change_set,
            failures=cycle.failures,
            recommendations=[RecommendationResponse.model_validate(r) for r in recs],
            deduplicated=deduplicated,
            created_at=cycle.created_at,
        )

    async def collect_inputs(
        session: AsyncSession, tenant_id: UUID, workspace_id: UUID
    ) -> tuple[
        dict[str, Any],
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
    ]:
        goal = await session.scalar(
            select(WorkspacePrimaryGrowthGoal).where(
                WorkspacePrimaryGrowthGoal.tenant_id == tenant_id,
                WorkspacePrimaryGrowthGoal.workspace_id == workspace_id,
            )
        )
        policy = await session.scalar(
            select(WorkspaceAutonomyPolicy).where(
                WorkspaceAutonomyPolicy.tenant_id == tenant_id,
                WorkspaceAutonomyPolicy.workspace_id == workspace_id,
            )
        )
        seo = [
            {
                "id": str(s.id),
                "fingerprint": s.fingerprint,
                "severity": s.severity.value,
                "title": s.title,
                "recommendation": s.recommendation,
                "confidence": s.confidence,
                "source_url": s.source_url,
                "evidence": s.evidence,
            }
            for s in (
                await session.scalars(
                    select(SeoFinding).where(
                        SeoFinding.tenant_id == tenant_id, SeoFinding.workspace_id == workspace_id
                    )
                )
            ).all()
        ]
        geo = [
            {
                "id": str(g.id),
                "fingerprint": g.fingerprint,
                "priority": g.priority.value,
                "title": g.title,
                "recommendation": g.recommendation,
                "confidence": g.confidence,
                "evidence": g.evidence,
            }
            for g in (
                await session.scalars(
                    select(GeoOpportunity).where(
                        GeoOpportunity.tenant_id == tenant_id,
                        GeoOpportunity.workspace_id == workspace_id,
                    )
                )
            ).all()
        ]
        social_drafts = [
            {
                "id": str(d.id),
                "channel": d.channel,
                "status": d.status.value,
                "recommendation": d.brief,
                "evidence": d.evidence,
            }
            for d in (
                await session.scalars(
                    select(SocialContentDraft).where(
                        SocialContentDraft.tenant_id == tenant_id,
                        SocialContentDraft.workspace_id == workspace_id,
                    )
                )
            ).all()
        ]
        social_perf = [
            {
                "id": str(p.id),
                "channel": p.channel,
                "status": "performance_observed",
                "engagement": int(
                    p.metrics.get("engagement", 0) if isinstance(p.metrics, dict) else 0
                ),
                "recommendation": "Use supplied social performance to adjust next drafts.",
                "evidence": p.metrics,
            }
            for p in (
                await session.scalars(
                    select(SocialPerformanceObservation).where(
                        SocialPerformanceObservation.tenant_id == tenant_id,
                        SocialPerformanceObservation.workspace_id == workspace_id,
                    )
                )
            ).all()
        ]
        auth = await session.scalar(
            select(AuthorityOpportunityAnalysis)
            .where(
                AuthorityOpportunityAnalysis.tenant_id == tenant_id,
                AuthorityOpportunityAnalysis.workspace_id == workspace_id,
            )
            .order_by(AuthorityOpportunityAnalysis.created_at.desc())
        )
        authority = list(auth.opportunities) if auth else []
        meta = {
            "goal": effective_goal_objective(goal) if goal else None,
            "autonomy_level": policy.level if policy else None,
            "policy_paused": bool(policy.is_paused) if policy else True,
        }
        return meta, seo, geo, social_drafts + social_perf, authority, []

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/monitoring-cycles",
        response_model=MonitoringCycleResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def run_cycle(
        workspace_id: UUID, tenant_id: TenantId, session: Session, killed: bool = False
    ) -> MonitoringCycleResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        latest = await session.scalar(
            select(MonitoringCycle)
            .where(
                MonitoringCycle.tenant_id == tenant_id,
                MonitoringCycle.workspace_id == workspace_id,
            )
            .order_by(MonitoringCycle.created_at.desc(), MonitoringCycle.id.desc())
        )
        if latest is not None and (latest.is_paused or latest.is_killed):
            return await response_for(session, latest, deduplicated=True)
        meta, seo, geo, social, authority, failures = await collect_inputs(
            session, tenant_id, workspace_id
        )
        input_hash, summary, drafts = build_growth_queue(
            goal=meta["goal"],
            autonomy_level=meta["autonomy_level"],
            policy_paused=meta["policy_paused"],
            killed=killed,
            seo_findings=seo,
            geo_opportunities=geo,
            social_items=social,
            authority_items=authority,
        )
        existing = await session.scalar(
            select(MonitoringCycle).where(
                MonitoringCycle.tenant_id == tenant_id,
                MonitoringCycle.workspace_id == workspace_id,
                MonitoringCycle.input_hash == input_hash,
            )
        )
        if existing:
            return await response_for(session, existing, deduplicated=True)
        prior = await session.scalar(
            select(MonitoringCycle)
            .where(
                MonitoringCycle.tenant_id == tenant_id, MonitoringCycle.workspace_id == workspace_id
            )
            .order_by(MonitoringCycle.created_at.desc())
        )
        status_value = (
            MonitoringCycleStatus.KILLED
            if killed
            else MonitoringCycleStatus.PAUSED
            if meta["policy_paused"]
            else MonitoringCycleStatus.PARTIAL_FAILED
            if failures
            else MonitoringCycleStatus.COMPLETED
        )
        cycle = MonitoringCycle(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            input_hash=input_hash,
            status=status_value,
            is_paused=meta["policy_paused"],
            is_killed=killed,
            summary=summary,
            change_set={
                "previous_cycle_id": str(prior.id) if prior else None,
                "input_hash_changed": prior.input_hash != input_hash if prior else True,
            },
            failures=failures,
        )
        session.add(cycle)
        for d in drafts:
            prior_rec = await session.scalar(
                select(GrowthRecommendation.id).where(
                    GrowthRecommendation.tenant_id == tenant_id,
                    GrowthRecommendation.workspace_id == workspace_id,
                    GrowthRecommendation.fingerprint == d.fingerprint,
                )
            )
            session.add(
                GrowthRecommendation(
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    cycle_id=cycle.id,
                    domain=d.domain,
                    fingerprint=d.fingerprint,
                    title=d.title,
                    recommendation=d.recommendation,
                    status=GrowthRecommendationStatus.SKIPPED_DUPLICATE
                    if prior_rec
                    else GrowthRecommendationStatus(d.status),
                    priority_score=d.priority_score,
                    confidence=d.confidence,
                    risk_level=d.risk_level,
                    requires_approval=d.requires_approval,
                    impact=d.impact,
                    freshness=d.freshness,
                    cost=d.cost,
                    policy_factor=d.policy_factor,
                    evidence=d.evidence,
                )
            )
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="monitoring_cycle.completed",
                resource_type="monitoring_cycle",
                resource_id=cycle.id,
                details={
                    "workspace_id": str(workspace_id),
                    "input_hash": input_hash,
                    "external_writes": "none",
                    "status": status_value.value,
                },
                created_at=datetime.now(UTC),
            )
        )
        await session.commit()
        await session.refresh(cycle)
        return await response_for(session, cycle)

    @router.get(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/monitoring-cycles",
        response_model=MonitoringCycleListResponse,
    )
    async def list_cycles(
        workspace_id: UUID, tenant_id: TenantId, session: Session
    ) -> MonitoringCycleListResponse:
        await owned_workspace(session, tenant_id, workspace_id)
        rows = list(
            (
                await session.scalars(
                    select(MonitoringCycle)
                    .where(
                        MonitoringCycle.tenant_id == tenant_id,
                        MonitoringCycle.workspace_id == workspace_id,
                    )
                    .order_by(MonitoringCycle.created_at.desc())
                )
            ).all()
        )
        return MonitoringCycleListResponse(
            items=[await response_for(session, r) for r in rows], total=len(rows)
        )

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/monitoring-cycles/{cycle_id}/pause",
        response_model=MonitoringCycleResponse,
    )
    async def pause_cycle(
        workspace_id: UUID,
        cycle_id: UUID,
        tenant_id: TenantId,
        session: Session,
        payload: CycleControlRequest | None = None,
    ) -> MonitoringCycleResponse:
        cycle = await session.scalar(
            select(MonitoringCycle).where(
                MonitoringCycle.id == cycle_id,
                MonitoringCycle.tenant_id == tenant_id,
                MonitoringCycle.workspace_id == workspace_id,
            )
        )
        if cycle is None or (
            payload and payload.expected_status and cycle.status != payload.expected_status
        ):
            raise NotFoundError
        cycle.status = MonitoringCycleStatus.PAUSED
        cycle.is_paused = True
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="monitoring_cycle.paused",
                resource_type="monitoring_cycle",
                resource_id=cycle.id,
                details={"workspace_id": str(workspace_id)},
                created_at=datetime.now(UTC),
            )
        )
        await session.commit()
        await session.refresh(cycle)
        return await response_for(session, cycle)

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/monitoring-cycles/{cycle_id}/kill",
        response_model=MonitoringCycleResponse,
    )
    async def kill_cycle(
        workspace_id: UUID, cycle_id: UUID, tenant_id: TenantId, session: Session
    ) -> MonitoringCycleResponse:
        cycle = await session.scalar(
            select(MonitoringCycle).where(
                MonitoringCycle.id == cycle_id,
                MonitoringCycle.tenant_id == tenant_id,
                MonitoringCycle.workspace_id == workspace_id,
            )
        )
        if cycle is None:
            raise NotFoundError
        cycle.status = MonitoringCycleStatus.KILLED
        cycle.is_killed = True
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="monitoring_cycle.killed",
                resource_type="monitoring_cycle",
                resource_id=cycle.id,
                details={"workspace_id": str(workspace_id), "external_writes": "none"},
                created_at=datetime.now(UTC),
            )
        )
        await session.commit()
        await session.refresh(cycle)
        return await response_for(session, cycle)

    @router.post(
        "/tenants/{tenant_id}/workspaces/{workspace_id}/monitoring-cycles/{cycle_id}/resume",
        response_model=MonitoringCycleResponse,
    )
    async def resume_cycle(
        workspace_id: UUID, cycle_id: UUID, tenant_id: TenantId, session: Session
    ) -> MonitoringCycleResponse:
        cycle = await session.scalar(
            select(MonitoringCycle).where(
                MonitoringCycle.id == cycle_id,
                MonitoringCycle.tenant_id == tenant_id,
                MonitoringCycle.workspace_id == workspace_id,
            )
        )
        if cycle is None or not (cycle.is_paused or cycle.is_killed):
            raise NotFoundError
        cycle.status = MonitoringCycleStatus.COMPLETED
        cycle.is_paused = False
        cycle.is_killed = False
        session.add(
            AuditEvent(
                tenant_id=tenant_id,
                event_type="monitoring_cycle.resumed",
                resource_type="monitoring_cycle",
                resource_id=cycle.id,
                details={"workspace_id": str(workspace_id), "external_writes": "none"},
                created_at=datetime.now(UTC),
            )
        )
        await session.commit()
        await session.refresh(cycle)
        return await response_for(session, cycle)

    return router
