"""Add optional locations and markets to business profiles.

Revision ID: 20260823_0007
Revises: 20260816_0006
Create Date: 2026-08-23

Upgrade is additive and rewrites or deletes no existing data. Prefer retaining the
column during rollback. Downgrade drops it and is for disposable environments only;
meaningful data requires an approved backup and recovery plan first.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260823_0007"
down_revision: str | None = "20260816_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "workspace_business_profiles",
        sa.Column("locations_markets", sa.String(length=4000), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("workspace_business_profiles", "locations_markets")
