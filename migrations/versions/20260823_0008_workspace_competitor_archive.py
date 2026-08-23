"""Add reversible archive state to workspace competitors.

Revision ID: 20260823_0008
Revises: 20260823_0007
Create Date: 2026-08-23

Upgrade is additive and preserves every competitor row. Prefer retaining the
column during rollback. Downgrade drops only archive state and makes every
retained competitor active again; run it only in disposable environments unless
meaningful data is covered by an approved backup and recovery plan.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260823_0008"
down_revision: str | None = "20260823_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "workspace_competitors",
        sa.Column("is_archived", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("workspace_competitors", "is_archived")
