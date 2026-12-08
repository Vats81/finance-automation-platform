"""Real-Postgres check of the lead store: all fields survive, changes leave a history, delete removes both.
Requires a database (Docker or TEST_DATABASE_URL); skipped otherwise.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services_crm.application.ports import Lead
from app.services_crm.infrastructure.store_impl import SqlAlchemyLeadStore

pytestmark = pytest.mark.integration


async def test_a_lead_is_stored_changed_and_deleted(db_session: AsyncSession) -> None:
    store = SqlAlchemyLeadStore(db_session)
    email = f"{uuid.uuid4().hex}@example.com"
    lead = await store.add(
        Lead(
            id=uuid.uuid4(),
            name="Asha Rao",
            company="Rao Textiles",
            email=email,
            phone="+91 98000 00000",
            industry="manufacturing",
            company_size="6-20",
            challenges="Invoices are typed by hand.",
            existing_tools="Tally, Excel",
            services=["ai-document-processing", "excel-reporting-automation"],
            budget="50k_1l",
            timeline="1_3_months",
            preferred_date=date(2026, 12, 15),
            preferred_slot="morning",
            source="linkedin",
            status="new",
            score=70,
            score_reasons=["budget given"],
            follow_up_on=date(2026, 12, 9),
        )
    )
    assert lead.created_at is not None
    assert await store.has_recent_from(email, since=datetime.now(timezone.utc) - timedelta(hours=1))

    lead.status = "contacted"
    lead.notes = "Called once."
    lead.estimated_value_inr = 60000
    lead.follow_up_on = None
    await store.save(lead, event="status new -> contacted", actor_user_id=uuid.uuid4())

    db_session.expire_all()
    stored = await store.get(lead.id)
    assert stored is not None
    assert stored.services == ["ai-document-processing", "excel-reporting-automation"]
    assert stored.score_reasons == ["budget given"] and stored.preferred_date == date(2026, 12, 15)
    assert (stored.status, stored.notes, stored.estimated_value_inr) == ("contacted", "Called once.", 60000)
    assert stored.follow_up_on is None
    assert [e.detail for e in await store.events(lead.id)] == ["status new -> contacted"]

    assert await store.delete(lead.id)
    assert await store.get(lead.id) is None and await store.events(lead.id) == []
    assert not await store.delete(lead.id)
