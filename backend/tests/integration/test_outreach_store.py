"""Real-Postgres check of the outreach store. Requires a database (Docker or TEST_DATABASE_URL)."""

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.outreach.application.ports import AgentSettings, Prospect
from app.outreach.infrastructure.store_impl import SqlAlchemyOutreachStore

pytestmark = pytest.mark.integration


async def test_prospects_and_settings_survive_a_round_trip(db_session: AsyncSession) -> None:
    store = SqlAlchemyOutreachStore(db_session)
    token = uuid.uuid4().hex
    prospect = Prospect(
        email=f"{token}@example.com", name="Rao & Co", segment="firm", unsubscribe_token=token, position=1
    )
    await store.add([prospect])
    await store.save_settings(
        AgentSettings(enabled=True, daily_limit=3, templates={"firm": {"subject": "s", "body": "b"}})
    )
    await store.commit()

    prospect.status = "sent"
    prospect.first_sent_at = datetime(2026, 12, 28, 2, 0, tzinfo=timezone.utc)
    await store.save(prospect)
    await store.commit()
    db_session.expire_all()

    stored = await store.find_by_token(token)
    assert stored is not None and stored.status == "sent"
    assert stored.first_sent_at == prospect.first_sent_at
    settings = await store.get_settings(lock=True)
    assert (settings.enabled, settings.daily_limit) == (True, 3)
    assert settings.templates["firm"]["subject"] == "s"

    await store.delete(prospect.id)
    await store.commit()
    assert await store.get(prospect.id) is None
