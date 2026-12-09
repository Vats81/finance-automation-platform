"""Real-Postgres check of the delivery store.

Documents round-trip, numbers stay unique, payments add up, and a login sees only the client it is linked to.
Requires a database (Docker or TEST_DATABASE_URL); skipped otherwise.
"""

import uuid
from datetime import date, datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap.unit_of_work import AppUnitOfWork
from app.identity.domain.entities import User
from app.identity.domain.value_objects import EmailAddress
from app.services_crm.infrastructure.store_impl import SqlAlchemyLeadStore, SqlAlchemyOfferingStore
from app.services_delivery.application.ports import BusinessProfile, Client, Invoice, Payment, Quote
from app.services_delivery.application.service import DeliveryService
from app.services_delivery.infrastructure.store_impl import SqlAlchemyDeliveryStore

pytestmark = pytest.mark.integration

ITEMS = [{"description": "Dashboard", "quantity": 2, "unit_price_inr": 10000}]


async def test_documents_numbers_payments_and_portal_links_in_a_real_database(
    db_session: AsyncSession,
) -> None:
    store = SqlAlchemyDeliveryStore(db_session)
    uow = AppUnitOfWork(db_session)

    assert (await store.get_profile()).legal_name == ""
    await store.save_profile(BusinessProfile(legal_name="Finverlo Services", gstin="27AAPFU0939F1ZV"))
    assert (await store.get_profile()).legal_name == "Finverlo Services"
    await store.save_profile(
        BusinessProfile(legal_name="Finverlo Services Pvt", gstin="")
    )  # saved twice: one row
    assert (await store.get_profile()).legal_name == "Finverlo Services Pvt"

    tag = uuid.uuid4().hex[:8]
    asha = await store.save_client(
        Client(id=uuid.uuid4(), company=f"Asha {tag}", contact_name="Asha", email="a@x.in")
    )
    ravi = await store.save_client(
        Client(id=uuid.uuid4(), company=f"Ravi {tag}", contact_name="Ravi", email="r@x.in")
    )

    quote = await store.save_quote(
        Quote(
            id=uuid.uuid4(),
            client_id=asha.id,
            title="P",
            items=ITEMS,
            gst_percent=18,
            valid_until=date(2026, 12, 24),
        )
    )
    quote.number, quote.status = f"Q-2099-{tag}", "issued"
    await store.save_quote(quote)
    db_session.expire_all()
    stored = await store.get_quote(quote.id)
    assert stored is not None and stored.items == ITEMS and stored.valid_until == date(2026, 12, 24)
    assert stored.status == "issued" and stored.created_at is not None
    assert quote.number in await store.numbers("quote")

    duplicate = await store.save_quote(Quote(id=uuid.uuid4(), client_id=asha.id, title="Q", items=ITEMS))
    duplicate.number = quote.number
    with pytest.raises(IntegrityError):  # two documents can never share a number
        await store.save_quote(duplicate)
    await db_session.rollback()

    invoice = await store.save_invoice(
        Invoice(id=uuid.uuid4(), client_id=asha.id, items=ITEMS, gst_percent=18)
    )
    for amount in (5_000_00, 2_500_00):
        await store.add_payment(
            Payment(
                id=uuid.uuid4(),
                invoice_id=invoice.id,
                amount_paise=amount,
                paid_on=date(2026, 12, 9),
                method="upi",
            )
        )
    assert sum(p.amount_paise for p in await store.payments(invoice.id)) == 7_500_00
    assert [i.id for i in await store.list_invoices(ravi.id)] == []

    # a login is linked to one client; the store answers for that client only
    user = User.register(
        email=EmailAddress(f"portal-{tag}@example.com"),
        display_name="Portal",
        password_hash="x",
        verification_token="t",
        verification_expires_at=datetime(2099, 1, 1, tzinfo=timezone.utc),
    )
    uow.users.add(user)
    await db_session.commit()
    await store.link_user(asha.id, user.id)
    assert (await store.client_for_user(user.id)).id == asha.id  # type: ignore[union-attr]
    assert [u.email for u in await store.portal_users(asha.id)] == [f"portal-{tag}@example.com"]
    assert await store.portal_users(ravi.id) == []
    assert not await store.unlink_user(ravi.id, user.id)
    assert await store.unlink_user(asha.id, user.id)
    assert await store.client_for_user(user.id) is None

    await store.log("quote", quote.id, None, "issued")
    assert [e.detail for e in await store.events("quote", quote.id)] == ["issued"]

    # the real thing end to end: issuing numbers a quotation from the numbers already in the table
    now = datetime(2099, 1, 5, tzinfo=timezone.utc)
    service = DeliveryService(
        store, SqlAlchemyLeadStore(db_session), SqlAlchemyOfferingStore(db_session), uow.users, now=now
    )
    fresh = await service.create_quote(None, ravi.id, title="Ravi", items=ITEMS)  # type: ignore[arg-type]
    issued = await service.issue_quote(None, fresh.id)  # type: ignore[arg-type]
    assert issued.number == "Q-2099-0001"
