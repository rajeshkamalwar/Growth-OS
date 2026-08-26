"""Align website and SEO enum integrity constraints.

Revision ID: 20260825_0015
Revises: 20260823_0014
Create Date: 2026-08-25

The upgrade adds and validates two CHECK constraints after a caller-verified
zero-violation preflight. It does not alter columns or transform data.
The downgrade removes only these two constraints.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260825_0015"
down_revision: str | None = "20260823_0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_LOCK_TIMEOUT = "5s"
_STATEMENT_TIMEOUT = "30s"


def _set_bounded_timeouts() -> None:
    op.execute(f"SET LOCAL lock_timeout = '{_LOCK_TIMEOUT}'")
    op.execute(f"SET LOCAL statement_timeout = '{_STATEMENT_TIMEOUT}'")


def upgrade() -> None:
    _set_bounded_timeouts()
    op.execute(
        "ALTER TABLE website_analyses "
        "ADD CONSTRAINT ck_website_analyses_website_analysis_status "
        "CHECK (status IN ('completed', 'failed')) NOT VALID"
    )
    op.execute(
        "ALTER TABLE website_analyses "
        "VALIDATE CONSTRAINT ck_website_analyses_website_analysis_status"
    )
    op.execute(
        "ALTER TABLE seo_findings "
        "ADD CONSTRAINT ck_seo_findings_seo_finding_severity "
        "CHECK (severity IN ('high', 'medium', 'low')) NOT VALID"
    )
    op.execute("ALTER TABLE seo_findings VALIDATE CONSTRAINT ck_seo_findings_seo_finding_severity")


def downgrade() -> None:
    _set_bounded_timeouts()
    op.execute("ALTER TABLE seo_findings DROP CONSTRAINT ck_seo_findings_seo_finding_severity")
    op.execute(
        "ALTER TABLE website_analyses DROP CONSTRAINT ck_website_analyses_website_analysis_status"
    )
