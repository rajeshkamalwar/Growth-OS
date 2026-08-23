"""growth_orchestrator_monitoring

Revision ID: 20260823_0013
Revises: 20260823_0012
Create Date: 2026-08-23

Rollback note: additive V1 local tables only. Downgrade drops monitoring cycles and
recommendation history and is disposable-environment-only unless backed up.
"""

import sqlalchemy as sa
from alembic import op

revision = "20260823_0013"
down_revision = "20260823_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "monitoring_cycles",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "running",
                "completed",
                "partial_failed",
                "paused",
                "killed",
                name="monitoring_cycle_status",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("is_paused", sa.Boolean(), nullable=False),
        sa.Column("is_killed", sa.Boolean(), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("change_set", sa.JSON(), nullable=False),
        sa.Column("failures", sa.JSON(), nullable=False),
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
            name="fk_monitoring_cycles_workspace_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "tenant_id", name="uq_monitoring_cycles_id_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id", "workspace_id", "input_hash", name="uq_monitoring_cycles_input"
        ),
    )
    op.create_index(op.f("ix_monitoring_cycles_tenant_id"), "monitoring_cycles", ["tenant_id"])
    op.create_index(
        op.f("ix_monitoring_cycles_workspace_id"), "monitoring_cycles", ["workspace_id"]
    )
    op.create_table(
        "growth_recommendations",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("cycle_id", sa.Uuid(), nullable=False),
        sa.Column("domain", sa.String(length=40), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("recommendation", sa.String(length=1200), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "recommended",
                "awaiting_approval",
                "approved",
                "rejected",
                "no_action",
                "skipped_duplicate",
                name="growth_recommendation_status",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("priority_score", sa.Integer(), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column(
            "risk_level",
            sa.Enum(
                "READ_ONLY", "LOW", "MEDIUM", "HIGH", name="risklevel", native_enum=False, length=20
            ),
            nullable=False,
        ),
        sa.Column("requires_approval", sa.Boolean(), nullable=False),
        sa.Column("impact", sa.Integer(), nullable=False),
        sa.Column("freshness", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False),
        sa.Column("policy_factor", sa.Integer(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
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
            ["cycle_id", "tenant_id"],
            ["monitoring_cycles.id", "monitoring_cycles.tenant_id"],
            name="fk_growth_recommendations_cycle_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "cycle_id",
            "fingerprint",
            name="uq_growth_recommendation_fingerprint",
        ),
    )
    op.create_index(
        op.f("ix_growth_recommendations_cycle_id"), "growth_recommendations", ["cycle_id"]
    )
    op.create_index(
        op.f("ix_growth_recommendations_tenant_id"), "growth_recommendations", ["tenant_id"]
    )
    op.create_index(
        op.f("ix_growth_recommendations_workspace_id"), "growth_recommendations", ["workspace_id"]
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_growth_recommendations_workspace_id"), table_name="growth_recommendations"
    )
    op.drop_index(op.f("ix_growth_recommendations_tenant_id"), table_name="growth_recommendations")
    op.drop_index(op.f("ix_growth_recommendations_cycle_id"), table_name="growth_recommendations")
    op.drop_table("growth_recommendations")
    op.drop_index(op.f("ix_monitoring_cycles_workspace_id"), table_name="monitoring_cycles")
    op.drop_index(op.f("ix_monitoring_cycles_tenant_id"), table_name="monitoring_cycles")
    op.drop_table("monitoring_cycles")
