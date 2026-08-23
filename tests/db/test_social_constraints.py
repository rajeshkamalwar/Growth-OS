from collections.abc import AsyncIterator
from datetime import date

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from growth_os.db.base import Base
from growth_os.db.models import (
    SocialContentDraft,
    SocialDraftStatus,
    SocialStrategy,
    Tenant,
    Workspace,
)


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as database_session:
        yield database_session
    await engine.dispose()


async def test_database_rejects_cross_workspace_social_draft(session: AsyncSession) -> None:
    tenant = Tenant(name="Tenant")
    workspace_a = Workspace(tenant_id=tenant.id, name="A")
    workspace_b = Workspace(tenant_id=tenant.id, name="B")
    session.add_all([tenant, workspace_a, workspace_b])
    await session.commit()

    strategy = SocialStrategy(
        tenant_id=tenant.id,
        workspace_id=workspace_a.id,
        input_hash="a" * 64,
        channels=["linkedin"],
        calendar_start=date(2026, 8, 24),
        strategy={},
    )
    session.add(strategy)
    await session.commit()

    session.add(
        SocialContentDraft(
            tenant_id=tenant.id,
            workspace_id=workspace_b.id,
            strategy_id=strategy.id,
            channel="linkedin",
            scheduled_for=date(2026, 8, 24),
            content_pillar="guidance",
            brief="Brief",
            body="Body",
            call_to_action="Learn more",
            evidence={},
            status=SocialDraftStatus.DRAFT,
        )
    )
    with pytest.raises(IntegrityError):
        await session.commit()
