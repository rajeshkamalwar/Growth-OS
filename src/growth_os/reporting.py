from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from growth_os.db.models import (
    ActionProposal,
    ApprovalDecision,
    AuditEvent,
    AuthorityOpportunityAnalysis,
    BacklinkEvidenceObservation,
    Connector,
    CustomerReport,
    ExecutionJob,
    GeoAnalysis,
    GeoOpportunity,
    GrowthRecommendation,
    MonitoringCycle,
    SeoFinding,
    Site,
    SocialContentDraft,
    SocialPerformanceObservation,
    WebsiteAnalysis,
    Workspace,
    WorkspaceAutonomyPolicy,
    WorkspaceBusinessProfile,
    WorkspacePrimaryGrowthGoal,
)
from growth_os.goals import effective_goal_objective


@dataclass(frozen=True)
class EvidenceRef:
    source_type: str
    source_id: str | None
    observed_at: str | None
    freshness: str

    def as_dict(self) -> dict[str, str | None]:
        return {
            "source_type": self.source_type,
            "source_id": self.source_id,
            "observed_at": self.observed_at,
            "freshness": self.freshness,
        }


def _dt(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _freshness(observed_at: datetime | date | None, report_date: date) -> str:
    if observed_at is None:
        return "unknown"
    observed_date = observed_at.date() if isinstance(observed_at, datetime) else observed_at
    age = (report_date - observed_date).days
    if age <= 1:
        return "current"
    if age <= 14:
        return "recent"
    return "stale"


def _metric(
    label: str, value: Any, evidence: EvidenceRef | None, *, inferred: bool = False
) -> dict[str, Any]:
    if evidence is None or value is None:
        return {
            "label": label,
            "value": None,
            "state": "unavailable",
            "explanation": "No stored evidence is available yet.",
            "evidence": [],
        }
    return {
        "label": label,
        "value": value,
        "state": "inferred" if inferred else "observed",
        "explanation": "Traced to stored local Growth OS evidence.",
        "evidence": [evidence.as_dict()],
    }


def _item(
    title: str,
    body: str,
    evidence: EvidenceRef | None,
    *,
    state: str = "observed",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "title": title,
        "body": body,
        "state": state if evidence is not None else "unavailable",
        "evidence": [evidence.as_dict()] if evidence else [],
        **(extra or {}),
    }


def _digest(payload: dict[str, Any]) -> str:
    import json

    stable = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return sha256(stable.encode()).hexdigest()


def _evidence_refs(value: object) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    if isinstance(value, dict):
        evidence = value.get("evidence")
        if isinstance(evidence, list):
            refs.extend(item for item in evidence if isinstance(item, dict))
        for key, child in value.items():
            if key not in {"evidence", "provenance", "content_hash"}:
                refs.extend(_evidence_refs(child))
    elif isinstance(value, list):
        for child in value:
            refs.extend(_evidence_refs(child))
    return refs


async def build_customer_dashboard(
    session: AsyncSession, tenant_id: UUID, workspace_id: UUID, report_date: date | None = None
) -> dict[str, Any]:
    report_date = report_date or datetime.now(UTC).date()
    workspace = await session.scalar(
        select(Workspace).where(Workspace.id == workspace_id, Workspace.tenant_id == tenant_id)
    )
    if workspace is None:
        from growth_os.api.errors import NotFoundError

        raise NotFoundError()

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
    policy = await session.scalar(
        select(WorkspaceAutonomyPolicy).where(
            WorkspaceAutonomyPolicy.tenant_id == tenant_id,
            WorkspaceAutonomyPolicy.workspace_id == workspace_id,
        )
    )
    sites = list(
        (
            await session.scalars(
                select(Site).where(Site.tenant_id == tenant_id, Site.workspace_id == workspace_id)
            )
        ).all()
    )
    connectors = list(
        (
            await session.scalars(
                select(Connector).where(
                    Connector.tenant_id == tenant_id, Connector.workspace_id == workspace_id
                )
            )
        ).all()
    )
    website = await session.scalar(
        select(WebsiteAnalysis)
        .where(WebsiteAnalysis.tenant_id == tenant_id, WebsiteAnalysis.workspace_id == workspace_id)
        .order_by(WebsiteAnalysis.created_at.desc(), WebsiteAnalysis.id.desc())
    )
    geo = await session.scalar(
        select(GeoAnalysis)
        .where(GeoAnalysis.tenant_id == tenant_id, GeoAnalysis.workspace_id == workspace_id)
        .order_by(GeoAnalysis.created_at.desc(), GeoAnalysis.id.desc())
    )
    authority = await session.scalar(
        select(AuthorityOpportunityAnalysis)
        .where(
            AuthorityOpportunityAnalysis.tenant_id == tenant_id,
            AuthorityOpportunityAnalysis.workspace_id == workspace_id,
        )
        .order_by(
            AuthorityOpportunityAnalysis.created_at.desc(), AuthorityOpportunityAnalysis.id.desc()
        )
    )
    cycle = await session.scalar(
        select(MonitoringCycle)
        .where(MonitoringCycle.tenant_id == tenant_id, MonitoringCycle.workspace_id == workspace_id)
        .order_by(
            MonitoringCycle.updated_at.desc(),
            MonitoringCycle.created_at.desc(),
            MonitoringCycle.id.desc(),
        )
    )
    seo_findings = list(
        (
            await session.scalars(
                select(SeoFinding)
                .where(SeoFinding.tenant_id == tenant_id, SeoFinding.workspace_id == workspace_id)
                .order_by(SeoFinding.created_at.desc())
                .limit(10)
            )
        ).all()
    )
    geo_ops = list(
        (
            await session.scalars(
                select(GeoOpportunity)
                .where(
                    GeoOpportunity.tenant_id == tenant_id,
                    GeoOpportunity.workspace_id == workspace_id,
                )
                .order_by(GeoOpportunity.created_at.desc())
                .limit(10)
            )
        ).all()
    )
    drafts = list(
        (
            await session.scalars(
                select(SocialContentDraft)
                .where(
                    SocialContentDraft.tenant_id == tenant_id,
                    SocialContentDraft.workspace_id == workspace_id,
                )
                .order_by(SocialContentDraft.created_at.desc())
                .limit(10)
            )
        ).all()
    )
    perf = list(
        (
            await session.scalars(
                select(SocialPerformanceObservation)
                .where(
                    SocialPerformanceObservation.tenant_id == tenant_id,
                    SocialPerformanceObservation.workspace_id == workspace_id,
                )
                .order_by(SocialPerformanceObservation.observed_on.desc())
                .limit(10)
            )
        ).all()
    )
    backlinks = list(
        (
            await session.scalars(
                select(BacklinkEvidenceObservation)
                .where(
                    BacklinkEvidenceObservation.tenant_id == tenant_id,
                    BacklinkEvidenceObservation.workspace_id == workspace_id,
                )
                .order_by(BacklinkEvidenceObservation.observed_on.desc())
                .limit(10)
            )
        ).all()
    )
    recs = list(
        (
            await session.scalars(
                select(GrowthRecommendation)
                .where(
                    GrowthRecommendation.tenant_id == tenant_id,
                    GrowthRecommendation.workspace_id == workspace_id,
                )
                .order_by(
                    GrowthRecommendation.priority_score.desc(),
                    GrowthRecommendation.created_at.desc(),
                )
                .limit(10)
            )
        ).all()
    )
    proposals = list(
        (
            await session.scalars(
                select(ActionProposal)
                .join(
                    ExecutionJob,
                    (ExecutionJob.id == ActionProposal.job_id)
                    & (ExecutionJob.tenant_id == ActionProposal.tenant_id),
                )
                .where(
                    ActionProposal.tenant_id == tenant_id,
                    ExecutionJob.workspace_id == workspace_id,
                )
                .order_by(ActionProposal.created_at.desc())
                .limit(10)
            )
        ).all()
    )
    decisions = (
        list(
            (
                await session.scalars(
                    select(ApprovalDecision).where(
                        ApprovalDecision.tenant_id == tenant_id,
                        ApprovalDecision.proposal_id.in_([proposal.id for proposal in proposals]),
                    )
                )
            ).all()
        )
        if proposals
        else []
    )
    decisions_by_proposal = {decision.proposal_id: decision for decision in decisions}
    audits = list(
        (
            await session.scalars(
                select(AuditEvent)
                .where(
                    AuditEvent.tenant_id == tenant_id,
                    AuditEvent.event_type != "customer_report.generated",
                    (AuditEvent.resource_id == workspace_id)
                    | (AuditEvent.details["workspace_id"].as_string() == str(workspace_id)),
                )
                .order_by(AuditEvent.created_at.desc())
                .limit(10)
            )
        ).all()
    )

    onboarding_known = bool(profile and goal and sites)
    website_ref = (
        EvidenceRef(
            "website_analysis",
            str(website.id),
            _dt(website.created_at),
            _freshness(website.created_at, report_date),
        )
        if website
        else None
    )
    geo_ref = (
        EvidenceRef(
            "geo_analysis",
            str(geo.id),
            _dt(geo.created_at),
            _freshness(geo.created_at, report_date),
        )
        if geo
        else None
    )
    cycle_ref = (
        EvidenceRef(
            "monitoring_cycle",
            str(cycle.id),
            _dt(cycle.created_at),
            _freshness(cycle.created_at, report_date),
        )
        if cycle
        else None
    )
    authority_ref = (
        EvidenceRef(
            "authority_opportunity_analysis",
            str(authority.id),
            _dt(authority.created_at),
            _freshness(authority.created_at, report_date),
        )
        if authority
        else None
    )

    dashboard: dict[str, Any] = {
        "tenant_id": str(tenant_id),
        "workspace_id": str(workspace_id),
        "report_date": report_date.isoformat(),
        "generated_at": datetime.now(UTC).isoformat(),
        "truth_policy": (
            "Every shown metric is observed, inferred from stored evidence, or marked unavailable."
        ),
        "summary": {
            "customer": profile.company_name if profile else workspace.name,
            "plain_language_status": "Growth OS has enough setup to monitor and prioritize work."
            if onboarding_known
            else "Growth OS is still missing setup data before it can make confident claims.",
            "overall_state": "observed"
            if cycle
            else ("partial" if onboarding_known else "unavailable"),
        },
        "business_memory": {
            "company": _metric(
                "Company",
                profile.company_name if profile else None,
                EvidenceRef(
                    "business_profile",
                    str(profile.id),
                    _dt(profile.updated_at),
                    _freshness(profile.updated_at, report_date),
                )
                if profile
                else None,
            ),
            "goal": _metric(
                "Primary goal",
                effective_goal_objective(goal) if goal else None,
                EvidenceRef(
                    "primary_growth_goal",
                    str(goal.id),
                    _dt(goal.updated_at),
                    _freshness(goal.updated_at, report_date),
                )
                if goal
                else None,
            ),
            "autonomy": _metric(
                "Autonomy level",
                policy.level.value if policy else None,
                EvidenceRef(
                    "autonomy_policy",
                    str(policy.id),
                    _dt(policy.updated_at),
                    _freshness(policy.updated_at, report_date),
                )
                if policy
                else None,
            ),
            "onboarding_status": _metric(
                "Onboarding",
                "ready" if onboarding_known else "incomplete",
                EvidenceRef(
                    "workspace_assets",
                    str(workspace.id),
                    _dt(workspace.updated_at),
                    _freshness(workspace.updated_at, report_date),
                ),
                inferred=True,
            ),
        },
        "customer_assets": {
            "sites": [
                _item(
                    s.name,
                    s.url,
                    EvidenceRef(
                        "site", str(s.id), _dt(s.created_at), _freshness(s.created_at, report_date)
                    ),
                )
                for s in sites
            ],
            "connectors": [
                _item(
                    c.kind,
                    c.status.value,
                    EvidenceRef(
                        "connector",
                        str(c.id),
                        _dt(c.updated_at),
                        _freshness(c.updated_at, report_date),
                    ),
                )
                for c in connectors
            ]
            or [_item("Connectors", "No connectors configured yet.", None)],
        },
        "metrics": [
            _metric("Website health score", website.health_score if website else None, website_ref),
            _metric("Website pages checked", website.page_count if website else None, website_ref),
            _metric("AI visibility score", geo.visibility_score if geo else None, geo_ref),
            _metric("GEO prompts checked", geo.prompt_count if geo else None, geo_ref),
            _metric(
                "Social drafts",
                len(drafts),
                EvidenceRef(
                    "social_content_draft",
                    str(drafts[0].id),
                    _dt(drafts[0].created_at),
                    _freshness(drafts[0].created_at, report_date),
                )
                if drafts
                else None,
                inferred=True,
            ),
            _metric(
                "Authority opportunities",
                len(authority.opportunities) if authority else None,
                authority_ref,
                inferred=True,
            ),
        ],
        "priorities": [
            _item(
                r.title,
                r.recommendation,
                EvidenceRef(
                    "growth_recommendation",
                    str(r.id),
                    _dt(r.created_at),
                    _freshness(r.created_at, report_date),
                ),
                extra={
                    "domain": r.domain,
                    "status": r.status.value,
                    "priority_score": r.priority_score,
                    "requires_approval": r.requires_approval,
                },
            )
            for r in recs
        ]
        or [
            _item(
                "No prioritized work yet", "Run monitoring after setup evidence is available.", None
            )
        ],
        "findings": {
            "website_seo": [
                _item(
                    f.title,
                    f.recommendation,
                    EvidenceRef(
                        "seo_finding",
                        str(f.id),
                        _dt(f.created_at),
                        _freshness(f.created_at, report_date),
                    ),
                    extra={"severity": f.severity.value, "source_url": f.source_url},
                )
                for f in seo_findings
            ],
            "geo_aeo": [
                _item(
                    o.title,
                    o.recommendation,
                    EvidenceRef(
                        "geo_opportunity",
                        str(o.id),
                        _dt(o.created_at),
                        _freshness(o.created_at, report_date),
                    ),
                    extra={"priority": o.priority.value},
                )
                for o in geo_ops
            ],
            "social": [
                _item(
                    d.brief,
                    d.body,
                    EvidenceRef(
                        "social_content_draft",
                        str(d.id),
                        _dt(d.created_at),
                        _freshness(d.created_at, report_date),
                    ),
                    extra={"channel": d.channel, "status": d.status.value},
                )
                for d in drafts
            ],
            "authority": [
                _item(
                    str(o.get("title", "Authority opportunity")),
                    str(o.get("recommendation", o)),
                    authority_ref,
                )
                for o in (authority.opportunities if authority else [])
            ],
        },
        "performance": [
            _item(
                p.channel,
                str(p.metrics),
                EvidenceRef(
                    "social_performance_observation",
                    str(p.id),
                    _dt(p.observed_on),
                    _freshness(p.observed_on, report_date),
                ),
            )
            for p in perf
        ],
        "monitoring": {
            "status": _metric(
                "Monitoring status", cycle.status.value if cycle else None, cycle_ref
            ),
            "completed_work": [_item("Monitoring completed", str(cycle.summary), cycle_ref)]
            if cycle and cycle.status.value == "completed"
            else [],
            "blocked_work": [_item("Monitoring blocked", str(cycle.failures), cycle_ref)]
            if cycle and cycle.failures
            else [],
            "changes": [_item("Detected changes", str(cycle.change_set), cycle_ref)]
            if cycle
            else [],
        },
        "approvals": [
            _item(
                p.action_type,
                p.description,
                EvidenceRef(
                    "action_proposal",
                    str(p.id),
                    _dt(p.created_at),
                    _freshness(p.created_at, report_date),
                ),
                extra={
                    "status": p.status.value,
                    "risk_level": p.risk_level.value,
                    "requires_approval": p.requires_approval,
                    "decision": (
                        {
                            "value": decisions_by_proposal[p.id].decision.value,
                            "decided_by": str(decisions_by_proposal[p.id].decided_by),
                            "reason": decisions_by_proposal[p.id].reason,
                            "decided_at": _dt(decisions_by_proposal[p.id].created_at),
                            "evidence": [
                                EvidenceRef(
                                    "approval_decision",
                                    str(decisions_by_proposal[p.id].id),
                                    _dt(decisions_by_proposal[p.id].created_at),
                                    _freshness(decisions_by_proposal[p.id].created_at, report_date),
                                ).as_dict()
                            ],
                        }
                        if p.id in decisions_by_proposal
                        else None
                    ),
                },
            )
            for p in proposals
        ],
        "authority_backlinks": [
            _item(
                b.external_key,
                str(b.payload),
                EvidenceRef(
                    "backlink_evidence_observation",
                    str(b.id),
                    _dt(b.observed_on),
                    _freshness(b.observed_on, report_date),
                ),
                extra={"observed": b.observed},
            )
            for b in backlinks
        ],
        "audit_history": [
            _item(
                a.event_type,
                str(a.details),
                EvidenceRef(
                    "audit_event",
                    str(a.id),
                    _dt(a.created_at),
                    _freshness(a.created_at, report_date),
                ),
                extra={"resource_type": a.resource_type},
            )
            for a in audits
        ],
        "evidence_quality": {
            "unknowns": ["website", "geo", "social", "authority", "monitoring"]
            if not any([website, geo, drafts, authority, cycle])
            else [],
            "stale_sections": [],
            "partial_sections": [
                name
                for name, present in {
                    "business_memory": bool(profile and goal),
                    "connectors": bool(connectors),
                    "approvals": bool(proposals),
                }.items()
                if not present
            ],
        },
    }
    section_refs = {
        key: _evidence_refs(value)
        for key, value in dashboard.items()
        if key not in {"provenance", "content_hash", "evidence_quality"}
    }
    refs = [reference for values in section_refs.values() for reference in values]
    dashboard["evidence_quality"]["stale_sections"] = [
        section
        for section, values in section_refs.items()
        if any(reference.get("freshness") == "stale" for reference in values)
    ]
    dashboard["provenance"] = {"evidence_count": len(refs), "evidence": refs[:100]}
    dashboard["content_hash"] = _digest(
        {k: v for k, v in dashboard.items() if k not in {"generated_at", "content_hash"}}
    )
    return dashboard


async def generate_customer_report(
    session: AsyncSession, tenant_id: UUID, workspace_id: UUID, report_date: date | None = None
) -> tuple[CustomerReport, bool]:
    dashboard = await build_customer_dashboard(session, tenant_id, workspace_id, report_date)
    existing = await session.scalar(
        select(CustomerReport).where(
            CustomerReport.tenant_id == tenant_id,
            CustomerReport.workspace_id == workspace_id,
            CustomerReport.report_date == date.fromisoformat(dashboard["report_date"]),
            CustomerReport.content_hash == dashboard["content_hash"],
        )
    )
    if existing:
        return existing, True
    report = CustomerReport(
        id=uuid4(),
        tenant_id=tenant_id,
        workspace_id=workspace_id,
        report_date=date.fromisoformat(dashboard["report_date"]),
        content_hash=dashboard["content_hash"],
        payload=dashboard,
    )
    session.add(report)
    session.add(
        AuditEvent(
            id=uuid4(),
            tenant_id=tenant_id,
            event_type="customer_report.generated",
            resource_type="customer_report",
            resource_id=report.id,
            actor_id=None,
            details={
                "workspace_id": str(workspace_id),
                "report_date": dashboard["report_date"],
                "content_hash": dashboard["content_hash"],
            },
        )
    )
    await session.commit()
    return report, False
