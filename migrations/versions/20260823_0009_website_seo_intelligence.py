"""Add durable tenant-scoped website analyses and SEO findings.

Revision ID: 20260823_0009
Revises: 20260823_0008
Create Date: 2026-08-23

The upgrade is additive. Prefer retaining evidence during rollback. Downgrade
drops analysis history and is disposable-environment-only unless an approved
backup and recovery plan covers meaningful data.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260823_0009"
down_revision: str | None = "20260823_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "website_analyses",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("source_kind", sa.String(length=30), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.Enum("completed", "failed", name="website_analysis_status", native_enum=False),
            nullable=False,
        ),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("health_score", sa.Integer(), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            name="fk_website_analyses_workspace_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["site_id", "workspace_id", "tenant_id"],
            ["sites.id", "sites.workspace_id", "sites.tenant_id"],
            name="fk_website_analyses_site_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_website_analyses"),
        sa.UniqueConstraint("id", "tenant_id", name="uq_website_analyses_id_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "site_id",
            "input_hash",
            name="uq_website_analyses_tenant_workspace_site_input",
        ),
    )
    for column in ("tenant_id", "workspace_id", "site_id"):
        op.create_index(f"ix_website_analyses_{column}", "website_analyses", [column])

    op.create_table(
        "seo_findings",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column(
            "severity",
            sa.Enum("high", "medium", "low", name="seo_finding_severity", native_enum=False),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("explanation", sa.String(length=1000), nullable=False),
        sa.Column("recommendation", sa.String(length=1000), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id", "tenant_id"],
            ["website_analyses.id", "website_analyses.tenant_id"],
            name="fk_seo_findings_analysis_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_seo_findings"),
        sa.UniqueConstraint(
            "analysis_id", "fingerprint", name="uq_seo_findings_analysis_fingerprint"
        ),
    )
    for column in ("tenant_id", "workspace_id", "site_id", "analysis_id"):
        op.create_index(f"ix_seo_findings_{column}", "seo_findings", [column])


def downgrade() -> None:
    op.drop_table("seo_findings")
    op.drop_table("website_analyses")
