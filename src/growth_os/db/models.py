from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import conv

from growth_os.db.base import Base, UUIDTimestampMixin
from growth_os.execution import ExecutionStatus


class MembershipRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class ConnectorStatus(StrEnum):
    NOT_CONFIGURED = "not_configured"
    CONNECTED = "connected"
    DEGRADED = "degraded"
    DISCONNECTED = "disconnected"


class RiskLevel(StrEnum):
    READ_ONLY = "read_only"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ProposalStatus(StrEnum):
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


class ApprovalDecisionValue(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"


class AutonomyLevel(StrEnum):
    OBSERVE_ONLY = "observe_only"
    RECOMMEND_ONLY = "recommend_only"
    APPROVAL_REQUIRED = "approval_required"
    LOW_RISK_AUTO = "low_risk_auto"


class WebsiteAnalysisStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"


class SeoFindingSeverity(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class GeoAnalysisStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"


class GeoOpportunityPriority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SocialDraftStatus(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class MonitoringCycleStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL_FAILED = "partial_failed"
    PAUSED = "paused"
    KILLED = "killed"


class GrowthRecommendationStatus(StrEnum):
    RECOMMENDED = "recommended"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    NO_ACTION = "no_action"
    SKIPPED_DUPLICATE = "skipped_duplicate"


class Tenant(UUIDTimestampMixin, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200), nullable=False)


class Workspace(UUIDTimestampMixin, Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_workspaces_id_tenant_id"),
        UniqueConstraint("tenant_id", "name", name="uq_workspaces_tenant_id_name"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)


class WorkspaceBusinessProfile(UUIDTimestampMixin, Base):
    __tablename__ = "workspace_business_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_workspace_business_profiles_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            name="uq_workspace_business_profiles_tenant_workspace",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    business_description: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    products_services: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    target_audience: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    locations_markets: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    positioning: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    brand_voice: Mapped[str | None] = mapped_column(String(4000), nullable=True)


class WorkspacePrimaryGrowthGoal(UUIDTimestampMixin, Base):
    __tablename__ = "workspace_primary_growth_goals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_workspace_primary_growth_goals_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            name="uq_workspace_primary_growth_goals_tenant_workspace",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    objective: Mapped[str] = mapped_column(String(2000), nullable=False)
    success_definition: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class WorkspaceAutonomyPolicy(UUIDTimestampMixin, Base):
    __tablename__ = "workspace_autonomy_policies"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_workspace_autonomy_policies_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            name="uq_workspace_autonomy_policies_tenant_workspace",
        ),
        CheckConstraint(
            "level IN ('observe_only', 'recommend_only', 'approval_required', 'low_risk_auto')",
            name=conv("ck_workspace_autonomy_policies_autonomy_level"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    level: Mapped[AutonomyLevel] = mapped_column(
        Enum(
            AutonomyLevel,
            native_enum=False,
            create_constraint=False,
            values_callable=lambda enum: [item.value for item in enum],
            length=17,
        ),
        nullable=False,
    )
    is_paused: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("is_paused", True)
        super().__init__(**kwargs)


class WorkspaceCompetitor(UUIDTimestampMixin, Base):
    __tablename__ = "workspace_competitors"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_workspace_competitors_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "name",
            name="uq_workspace_competitors_tenant_workspace_name",
        ),
        CheckConstraint(
            "length(name) BETWEEN 1 AND 200",
            name="workspace_competitor_name_length",
        ),
        CheckConstraint("name = trim(name)", name="workspace_competitor_name_trimmed"),
        CheckConstraint(
            "website_url IS NULL OR length(website_url) <= 2048",
            name=conv("ck_workspace_competitors_workspace_competitor_website_u_a3d8"),
        ),
        CheckConstraint(
            "notes IS NULL OR length(notes) BETWEEN 1 AND 4000",
            name="workspace_competitor_notes_length",
        ),
        CheckConstraint(
            "notes IS NULL OR notes = trim(notes)",
            name="workspace_competitor_notes_trimmed",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_archived: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )

    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("is_archived", False)
        super().__init__(**kwargs)


class WebsiteAnalysis(UUIDTimestampMixin, Base):
    __tablename__ = "website_analyses"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_website_analyses_id_tenant_id"),
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_website_analyses_workspace_tenant",
        ),
        ForeignKeyConstraint(
            ["site_id", "workspace_id", "tenant_id"],
            ["sites.id", "sites.workspace_id", "sites.tenant_id"],
            ondelete="RESTRICT",
            name="fk_website_analyses_site_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "site_id",
            "input_hash",
            name="uq_website_analyses_tenant_workspace_site_input",
        ),
        CheckConstraint(
            "status IN ('completed', 'failed')",
            name=conv("ck_website_analyses_website_analysis_status"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    site_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    source_kind: Mapped[str] = mapped_column(String(30), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[WebsiteAnalysisStatus] = mapped_column(
        Enum(
            WebsiteAnalysisStatus,
            native_enum=False,
            create_constraint=False,
            values_callable=lambda enum: [item.value for item in enum],
            length=9,
        ),
        nullable=False,
    )
    page_count: Mapped[int] = mapped_column(Integer, nullable=False)
    health_score: Mapped[int] = mapped_column(Integer, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SeoFinding(UUIDTimestampMixin, Base):
    __tablename__ = "seo_findings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["analysis_id", "tenant_id"],
            ["website_analyses.id", "website_analyses.tenant_id"],
            ondelete="CASCADE",
            name="fk_seo_findings_analysis_tenant",
        ),
        UniqueConstraint("analysis_id", "fingerprint", name="uq_seo_findings_analysis_fingerprint"),
        CheckConstraint(
            "severity IN ('high', 'medium', 'low')",
            name=conv("ck_seo_findings_seo_finding_severity"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    site_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    analysis_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[SeoFindingSeverity] = mapped_column(
        Enum(
            SeoFindingSeverity,
            native_enum=False,
            create_constraint=False,
            values_callable=lambda enum: [item.value for item in enum],
            length=6,
        ),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(String(1000), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)


class GeoAnalysis(UUIDTimestampMixin, Base):
    __tablename__ = "geo_analyses"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_geo_analyses_id_tenant_id"),
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_geo_analyses_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id", "workspace_id", "input_hash", name="uq_geo_analyses_tenant_workspace_input"
        ),
        CheckConstraint(
            "status IN ('completed', 'failed')",
            name=conv("ck_geo_analyses_geo_analysis_status"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    source_kind: Mapped[str] = mapped_column(String(30), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[GeoAnalysisStatus] = mapped_column(
        Enum(
            GeoAnalysisStatus,
            native_enum=False,
            create_constraint=False,
            values_callable=lambda enum: [item.value for item in enum],
            length=9,
        ),
        nullable=False,
    )
    prompt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    visibility_score: Mapped[int] = mapped_column(Integer, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class GeoOpportunity(UUIDTimestampMixin, Base):
    __tablename__ = "geo_opportunities"
    __table_args__ = (
        ForeignKeyConstraint(
            ["analysis_id", "tenant_id"],
            ["geo_analyses.id", "geo_analyses.tenant_id"],
            ondelete="CASCADE",
            name="fk_geo_opportunities_analysis_tenant",
        ),
        UniqueConstraint(
            "analysis_id",
            "fingerprint",
            name="uq_geo_opportunities_analysis_fingerprint",
        ),
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name=conv("ck_geo_opportunities_geo_opportunity_priority"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    analysis_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    opportunity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    priority: Mapped[GeoOpportunityPriority] = mapped_column(
        Enum(
            GeoOpportunityPriority,
            native_enum=False,
            create_constraint=False,
            values_callable=lambda enum: [item.value for item in enum],
            length=6,
        ),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(String(1000), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(1000), nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)


class SocialStrategy(UUIDTimestampMixin, Base):
    __tablename__ = "social_strategies"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_social_strategies_id_tenant_id"),
        UniqueConstraint(
            "id",
            "tenant_id",
            "workspace_id",
            name="uq_social_strategies_id_tenant_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_social_strategies_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id", "workspace_id", "input_hash", name="uq_social_strategies_input"
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    channels: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    calendar_start: Mapped[date] = mapped_column(Date, nullable=False)
    strategy: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SocialContentDraft(UUIDTimestampMixin, Base):
    __tablename__ = "social_content_drafts"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_social_content_drafts_id_tenant_id"),
        ForeignKeyConstraint(
            ["strategy_id", "tenant_id", "workspace_id"],
            [
                "social_strategies.id",
                "social_strategies.tenant_id",
                "social_strategies.workspace_id",
            ],
            ondelete="CASCADE",
            name="fk_social_content_drafts_strategy_tenant",
        ),
        UniqueConstraint("strategy_id", "channel", name="uq_social_content_drafts_channel"),
        CheckConstraint(
            "status IN ('draft', 'in_review', 'approved', 'rejected')",
            name=conv("ck_social_content_drafts_social_draft_status"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    strategy_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(30), nullable=False)
    scheduled_for: Mapped[date] = mapped_column(Date, nullable=False)
    content_pillar: Mapped[str] = mapped_column(String(100), nullable=False)
    brief: Mapped[str] = mapped_column(String(1000), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    call_to_action: Mapped[str] = mapped_column(String(500), nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[SocialDraftStatus] = mapped_column(
        Enum(
            SocialDraftStatus,
            native_enum=False,
            create_constraint=False,
            values_callable=lambda enum: [item.value for item in enum],
            length=9,
        ),
        nullable=False,
        default=SocialDraftStatus.DRAFT,
    )


class SocialPerformanceObservation(UUIDTimestampMixin, Base):
    __tablename__ = "social_performance_observations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_social_performance_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "provider",
            "external_key",
            "observed_on",
            name="uq_social_performance_external_key",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    external_key: Mapped[str] = mapped_column(String(200), nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False)
    observed_on: Mapped[date] = mapped_column(Date, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_kind: Mapped[str] = mapped_column(String(30), nullable=False)


class Membership(UUIDTimestampMixin, Base):
    __tablename__ = "memberships"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_memberships_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "user_id",
            name="uq_memberships_workspace_user",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    user_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    role: Mapped[MembershipRole] = mapped_column(
        Enum(MembershipRole, native_enum=False, length=20),
        default=MembershipRole.MEMBER,
        nullable=False,
    )


class Site(UUIDTimestampMixin, Base):
    __tablename__ = "sites"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_sites_workspace_tenant",
        ),
        UniqueConstraint(
            "id",
            "workspace_id",
            "tenant_id",
            name="uq_sites_id_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "url",
            name="uq_sites_workspace_url",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)


class Connector(UUIDTimestampMixin, Base):
    """Persistence placeholder for future connector implementations."""

    __tablename__ = "connectors"
    __table_args__ = (
        ForeignKeyConstraint(
            ["site_id", "workspace_id", "tenant_id"],
            ["sites.id", "sites.workspace_id", "sites.tenant_id"],
            ondelete="RESTRICT",
            name="fk_connectors_site_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "site_id",
            "kind",
            name="uq_connectors_site_kind",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    site_id: Mapped[UUID] = mapped_column(nullable=False)
    kind: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[ConnectorStatus] = mapped_column(
        Enum(ConnectorStatus, native_enum=False, length=30),
        default=ConnectorStatus.NOT_CONFIGURED,
        nullable=False,
    )


class ExecutionJob(UUIDTimestampMixin, Base):
    __tablename__ = "execution_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_execution_jobs_workspace_tenant",
        ),
        UniqueConstraint("id", "tenant_id", name="uq_execution_jobs_id_tenant_id"),
        UniqueConstraint(
            "tenant_id", "idempotency_key", name="uq_execution_jobs_tenant_idempotency"
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    kind: Mapped[str] = mapped_column(String(100), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[ExecutionStatus] = mapped_column(
        Enum(ExecutionStatus, native_enum=False, length=30),
        default=ExecutionStatus.QUEUED,
        nullable=False,
    )


class ExecutionRun(UUIDTimestampMixin, Base):
    __tablename__ = "execution_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["job_id", "tenant_id"],
            ["execution_jobs.id", "execution_jobs.tenant_id"],
            ondelete="RESTRICT",
            name="fk_execution_runs_job_tenant",
        ),
        UniqueConstraint("id", "tenant_id", name="uq_execution_runs_id_tenant_id"),
        UniqueConstraint("tenant_id", "job_id", "attempt_number", name="uq_runs_job_attempt"),
        CheckConstraint(
            "attempt_number >= 1",
            name=conv("ck_execution_runs_ck_execution_runs_attempt_positive"),
        ),
        CheckConstraint(
            "max_attempts BETWEEN 1 AND 10",
            name=conv("ck_execution_runs_ck_execution_runs_max_attempts"),
        ),
        CheckConstraint(
            "attempt_number <= max_attempts",
            name=conv("ck_execution_runs_ck_execution_runs_attempt_within_max"),
        ),
        CheckConstraint(
            "retry_delay_seconds BETWEEN 0 AND 86400",
            name=conv("ck_execution_runs_ck_execution_runs_retry_delay"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    job_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    status: Mapped[ExecutionStatus] = mapped_column(
        Enum(ExecutionStatus, native_enum=False, length=30),
        default=ExecutionStatus.QUEUED,
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    retry_delay_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)


class ActionProposal(UUIDTimestampMixin, Base):
    __tablename__ = "action_proposals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["job_id", "tenant_id"],
            ["execution_jobs.id", "execution_jobs.tenant_id"],
            ondelete="RESTRICT",
            name="fk_action_proposals_job_tenant",
        ),
        UniqueConstraint("id", "tenant_id", name="uq_action_proposals_id_tenant_id"),
        CheckConstraint(
            "risk_level != 'HIGH' OR requires_approval",
            name=conv("ck_action_proposals_ck_action_proposals_high_risk_requi_fd41"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    job_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(2000), nullable=False)
    risk_level: Mapped[RiskLevel] = mapped_column(
        Enum(RiskLevel, native_enum=False, length=9), nullable=False
    )
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[ProposalStatus] = mapped_column(
        Enum(ProposalStatus, native_enum=False, length=30),
        default=ProposalStatus.AWAITING_APPROVAL,
        nullable=False,
    )


class ApprovalDecision(Base):
    __tablename__ = "approval_decisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["proposal_id", "tenant_id"],
            ["action_proposals.id", "action_proposals.tenant_id"],
            ondelete="RESTRICT",
            name="fk_approval_decisions_proposal_tenant",
        ),
        UniqueConstraint("tenant_id", "proposal_id", name="uq_decisions_final_proposal"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    proposal_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    decision: Mapped[ApprovalDecisionValue] = mapped_column(
        Enum(ApprovalDecisionValue, native_enum=False, length=20), nullable=False
    )
    decided_by: Mapped[UUID] = mapped_column(nullable=False)
    reason: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    actor_id: Mapped[UUID | None] = mapped_column(nullable=True)
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BacklinkEvidenceObservation(UUIDTimestampMixin, Base):
    __tablename__ = "backlink_evidence_observations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_backlink_evidence_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "provider",
            "external_key",
            "observed_on",
            name="uq_backlink_evidence_external_key",
        ),
        CheckConstraint(
            "source_kind IN ('supplied_fixture','supplied_evidence')",
            name="backlink_evidence_source_kind",
        ),
    )
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    external_key: Mapped[str] = mapped_column(String(200), nullable=False)
    observed_on: Mapped[date] = mapped_column(Date, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_kind: Mapped[str] = mapped_column(String(30), nullable=False)
    observed: Mapped[bool] = mapped_column(Boolean, nullable=False)


class AuthorityOpportunityAnalysis(UUIDTimestampMixin, Base):
    __tablename__ = "authority_opportunity_analyses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_authority_analyses_workspace_tenant",
        ),
        UniqueConstraint("id", "tenant_id", name="uq_authority_analyses_id_tenant_id"),
        UniqueConstraint(
            "tenant_id", "workspace_id", "input_hash", name="uq_authority_analyses_input"
        ),
    )
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    opportunities: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    outreach_drafts: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)


class MonitoringCycle(UUIDTimestampMixin, Base):
    __tablename__ = "monitoring_cycles"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_monitoring_cycles_id_tenant_id"),
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_monitoring_cycles_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id", "workspace_id", "input_hash", name="uq_monitoring_cycles_input"
        ),
    )
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[MonitoringCycleStatus] = mapped_column(
        Enum(
            MonitoringCycleStatus,
            native_enum=False,
            create_constraint=True,
            name="monitoring_cycle_status",
            values_callable=lambda enum: [item.value for item in enum],
            length=20,
        ),
        nullable=False,
    )
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_killed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    change_set: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    failures: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)


class GrowthRecommendation(UUIDTimestampMixin, Base):
    __tablename__ = "growth_recommendations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["cycle_id", "tenant_id"],
            ["monitoring_cycles.id", "monitoring_cycles.tenant_id"],
            ondelete="CASCADE",
            name="fk_growth_recommendations_cycle_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "cycle_id",
            "fingerprint",
            name="uq_growth_recommendation_fingerprint",
        ),
    )
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    cycle_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(40), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(1200), nullable=False)
    status: Mapped[GrowthRecommendationStatus] = mapped_column(
        Enum(
            GrowthRecommendationStatus,
            native_enum=False,
            create_constraint=True,
            name="growth_recommendation_status",
            values_callable=lambda enum: [item.value for item in enum],
            length=30,
        ),
        nullable=False,
    )
    priority_score: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)
    risk_level: Mapped[RiskLevel] = mapped_column(
        Enum(RiskLevel, native_enum=False, length=20), nullable=False
    )
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False)
    impact: Mapped[int] = mapped_column(Integer, nullable=False)
    freshness: Mapped[int] = mapped_column(Integer, nullable=False)
    cost: Mapped[int] = mapped_column(Integer, nullable=False)
    policy_factor: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class CustomerReport(Base):
    __tablename__ = "customer_reports"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_customer_reports_id_tenant_id"),
        ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            ondelete="RESTRICT",
            name="fk_customer_reports_workspace_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "report_date",
            "content_hash",
            name="uq_customer_reports_dedupe",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    report_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
