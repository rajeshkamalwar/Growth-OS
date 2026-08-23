"""authority_opportunities

Revision ID: 20260823_0012
Revises: 20260823_0011
Create Date: 2026-08-23
"""

import sqlalchemy as sa
from alembic import op

revision = "20260823_0012"
down_revision = "20260823_0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "backlink_evidence_observations",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("external_key", sa.String(length=200), nullable=False),
        sa.Column("observed_on", sa.Date(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("source_kind", sa.String(length=30), nullable=False),
        sa.Column("observed", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            name="fk_backlink_evidence_workspace_tenant",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "source_kind IN ('supplied_fixture','supplied_evidence')",
            name="backlink_evidence_source_kind",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "provider",
            "external_key",
            "observed_on",
            name="uq_backlink_evidence_external_key",
        ),
    )
    op.create_index(
        op.f("ix_backlink_evidence_observations_tenant_id"),
        "backlink_evidence_observations",
        ["tenant_id"],
    )
    op.create_index(
        op.f("ix_backlink_evidence_observations_workspace_id"),
        "backlink_evidence_observations",
        ["workspace_id"],
    )
    op.create_table(
        "authority_opportunity_analyses",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("opportunities", sa.JSON(), nullable=False),
        sa.Column("outreach_drafts", sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            name="fk_authority_analyses_workspace_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "tenant_id", name="uq_authority_analyses_id_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id", "workspace_id", "input_hash", name="uq_authority_analyses_input"
        ),
    )
    op.create_index(
        op.f("ix_authority_opportunity_analyses_tenant_id"),
        "authority_opportunity_analyses",
        ["tenant_id"],
    )
    op.create_index(
        op.f("ix_authority_opportunity_analyses_workspace_id"),
        "authority_opportunity_analyses",
        ["workspace_id"],
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_authority_opportunity_analyses_workspace_id"),
        table_name="authority_opportunity_analyses",
    )
    op.drop_index(
        op.f("ix_authority_opportunity_analyses_tenant_id"),
        table_name="authority_opportunity_analyses",
    )
    op.drop_table("authority_opportunity_analyses")
    op.drop_index(
        op.f("ix_backlink_evidence_observations_workspace_id"),
        table_name="backlink_evidence_observations",
    )
    op.drop_index(
        op.f("ix_backlink_evidence_observations_tenant_id"),
        table_name="backlink_evidence_observations",
    )
    op.drop_table("backlink_evidence_observations")
