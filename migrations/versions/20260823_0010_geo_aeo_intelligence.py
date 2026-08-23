"""geo_aeo_intelligence

Revision ID: 20260823_0010
Revises: 20260823_0009
Create Date: 2026-08-23
"""

import sqlalchemy as sa
from alembic import op

revision = "20260823_0010"
down_revision = "20260823_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "geo_analyses",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("source_kind", sa.String(length=30), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "completed",
                "failed",
                name="geo_analysis_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("prompt_count", sa.Integer(), nullable=False),
        sa.Column("visibility_score", sa.Integer(), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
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
            name="fk_geo_analyses_workspace_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "tenant_id", name="uq_geo_analyses_id_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id", "workspace_id", "input_hash", name="uq_geo_analyses_tenant_workspace_input"
        ),
    )
    op.create_index(op.f("ix_geo_analyses_tenant_id"), "geo_analyses", ["tenant_id"], unique=False)
    op.create_index(
        op.f("ix_geo_analyses_workspace_id"), "geo_analyses", ["workspace_id"], unique=False
    )
    op.create_table(
        "geo_opportunities",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("opportunity_type", sa.String(length=60), nullable=False),
        sa.Column(
            "priority",
            sa.Enum(
                "high",
                "medium",
                "low",
                name="geo_opportunity_priority",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("explanation", sa.String(length=1000), nullable=False),
        sa.Column("recommendation", sa.String(length=1000), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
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
            ["analysis_id", "tenant_id"],
            ["geo_analyses.id", "geo_analyses.tenant_id"],
            name="fk_geo_opportunities_analysis_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "analysis_id", "fingerprint", name="uq_geo_opportunities_analysis_fingerprint"
        ),
    )
    op.create_index(
        op.f("ix_geo_opportunities_analysis_id"), "geo_opportunities", ["analysis_id"], unique=False
    )
    op.create_index(
        op.f("ix_geo_opportunities_tenant_id"), "geo_opportunities", ["tenant_id"], unique=False
    )
    op.create_index(
        op.f("ix_geo_opportunities_workspace_id"),
        "geo_opportunities",
        ["workspace_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_geo_opportunities_workspace_id"), table_name="geo_opportunities")
    op.drop_index(op.f("ix_geo_opportunities_tenant_id"), table_name="geo_opportunities")
    op.drop_index(op.f("ix_geo_opportunities_analysis_id"), table_name="geo_opportunities")
    op.drop_table("geo_opportunities")
    op.drop_index(op.f("ix_geo_analyses_workspace_id"), table_name="geo_analyses")
    op.drop_index(op.f("ix_geo_analyses_tenant_id"), table_name="geo_analyses")
    op.drop_table("geo_analyses")
