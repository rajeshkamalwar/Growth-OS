"""customer reports

Revision ID: 20260823_0014
Revises: 20260823_0013
Create Date: 2026-08-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260823_0014"
down_revision: str | None = "20260823_0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "customer_reports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "tenant_id"],
            ["workspaces.id", "workspaces.tenant_id"],
            name="fk_customer_reports_workspace_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "tenant_id", name="uq_customer_reports_id_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "workspace_id",
            "report_date",
            "content_hash",
            name="uq_customer_reports_dedupe",
        ),
    )
    op.create_index(
        op.f("ix_customer_reports_tenant_id"), "customer_reports", ["tenant_id"], unique=False
    )
    op.create_index(
        op.f("ix_customer_reports_workspace_id"), "customer_reports", ["workspace_id"], unique=False
    )
    op.create_index(
        op.f("ix_customer_reports_report_date"), "customer_reports", ["report_date"], unique=False
    )


def downgrade() -> None:
    # Rollback note: this drops generated local report history only. Preserve data first
    # in any non-disposable environment by exporting customer_reports payloads.
    op.drop_index(op.f("ix_customer_reports_report_date"), table_name="customer_reports")
    op.drop_index(op.f("ix_customer_reports_workspace_id"), table_name="customer_reports")
    op.drop_index(op.f("ix_customer_reports_tenant_id"), table_name="customer_reports")
    op.drop_table("customer_reports")
