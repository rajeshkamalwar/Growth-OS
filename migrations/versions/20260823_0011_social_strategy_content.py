"""social_strategy_content_engine

Revision ID: 20260823_0011
Revises: 20260823_0010
Create Date: 2026-08-23
"""

import sqlalchemy as sa
from alembic import op

revision = "20260823_0011"
down_revision = "20260823_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "social_strategies",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("channels", sa.JSON(), nullable=False),
        sa.Column("calendar_start", sa.Date(), nullable=False),
        sa.Column("strategy", sa.JSON(), nullable=False),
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
            name="fk_social_strategies_workspace_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "tenant_id", name="uq_social_strategies_id_tenant_id"),
        sa.UniqueConstraint(
            "id",
            "tenant_id",
            "workspace_id",
            name="uq_social_strategies_id_tenant_workspace",
        ),
        sa.UniqueConstraint(
            "tenant_id", "workspace_id", "input_hash", name="uq_social_strategies_input"
        ),
    )
    op.create_index(op.f("ix_social_strategies_tenant_id"), "social_strategies", ["tenant_id"])
    op.create_index(
        op.f("ix_social_strategies_workspace_id"), "social_strategies", ["workspace_id"]
    )
    op.create_table(
        "social_content_drafts",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("strategy_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("scheduled_for", sa.Date(), nullable=False),
        sa.Column("content_pillar", sa.String(length=100), nullable=False),
        sa.Column("brief", sa.String(length=1000), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("call_to_action", sa.String(length=500), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "draft",
                "in_review",
                "approved",
                "rejected",
                name="social_draft_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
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
            ["strategy_id", "tenant_id", "workspace_id"],
            [
                "social_strategies.id",
                "social_strategies.tenant_id",
                "social_strategies.workspace_id",
            ],
            name="fk_social_content_drafts_strategy_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "tenant_id", name="uq_social_content_drafts_id_tenant_id"),
        sa.UniqueConstraint("strategy_id", "channel", name="uq_social_content_drafts_channel"),
    )
    op.create_index(
        op.f("ix_social_content_drafts_tenant_id"), "social_content_drafts", ["tenant_id"]
    )
    op.create_index(
        op.f("ix_social_content_drafts_workspace_id"), "social_content_drafts", ["workspace_id"]
    )
    op.create_index(
        op.f("ix_social_content_drafts_strategy_id"), "social_content_drafts", ["strategy_id"]
    )
    op.create_table(
        "social_performance_observations",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("external_key", sa.String(length=200), nullable=False),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("observed_on", sa.Date(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("source_kind", sa.String(length=30), nullable=False),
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
            name="fk_social_performance_workspace_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "provider",
            "external_key",
            "observed_on",
            name="uq_social_performance_external_key",
        ),
    )
    op.create_index(
        op.f("ix_social_performance_observations_tenant_id"),
        "social_performance_observations",
        ["tenant_id"],
    )
    op.create_index(
        op.f("ix_social_performance_observations_workspace_id"),
        "social_performance_observations",
        ["workspace_id"],
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_social_performance_observations_workspace_id"),
        table_name="social_performance_observations",
    )
    op.drop_index(
        op.f("ix_social_performance_observations_tenant_id"),
        table_name="social_performance_observations",
    )
    op.drop_table("social_performance_observations")
    op.drop_index(op.f("ix_social_content_drafts_strategy_id"), table_name="social_content_drafts")
    op.drop_index(op.f("ix_social_content_drafts_workspace_id"), table_name="social_content_drafts")
    op.drop_index(op.f("ix_social_content_drafts_tenant_id"), table_name="social_content_drafts")
    op.drop_table("social_content_drafts")
    op.drop_index(op.f("ix_social_strategies_workspace_id"), table_name="social_strategies")
    op.drop_index(op.f("ix_social_strategies_tenant_id"), table_name="social_strategies")
    op.drop_table("social_strategies")
