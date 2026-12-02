"""Real-Postgres check that an edited supplier's tax ID, email and address are actually stored (the fake
repository would hide a mapper that forgets a field, which is how the tax ID was once never written back).
Requires a database (Docker or TEST_DATABASE_URL); skipped otherwise.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap.unit_of_work import AppUnitOfWork
from app.vendors.application.commands.create_business_vendor import (
    CreateBusinessVendorCommand,
    CreateBusinessVendorUseCase,
)
from app.vendors.application.commands.update_business_vendor import (
    UpdateBusinessVendorCommand,
    UpdateBusinessVendorUseCase,
)
from app.vendors.application.queries.get_business_vendor import (
    GetBusinessVendorQuery,
    GetBusinessVendorUseCase,
)

pytestmark = pytest.mark.integration


async def test_an_edited_supplier_is_stored(db_session: AsyncSession) -> None:
    uow = AppUnitOfWork(db_session)
    business_id = uuid.uuid4()
    vendor = await CreateBusinessVendorUseCase(uow).execute(
        CreateBusinessVendorCommand(business_id=business_id, legal_name="Gupta Wholesale")
    )

    await UpdateBusinessVendorUseCase(uow).execute(
        UpdateBusinessVendorCommand(
            business_id=business_id,
            vendor_id=vendor.id,
            legal_name="Gupta Traders",
            contact_email="a@gupta.example",
            tax_id="27AAPFU0939F1ZV",
            street="1 Road",
            city="Pune",
            state="Maharashtra",
            postal_code="411001",
        )
    )

    db_session.expire_all()
    stored = await GetBusinessVendorUseCase(uow).execute(
        GetBusinessVendorQuery(business_id=business_id, vendor_id=vendor.id)
    )
    assert stored.legal_name == "Gupta Traders" and str(stored.contact_email) == "a@gupta.example"
    assert stored.tax_id.unmasked == "27AAPFU0939F1ZV" and stored.address.city == "Pune"

    await UpdateBusinessVendorUseCase(uow).execute(
        UpdateBusinessVendorCommand(business_id=business_id, vendor_id=vendor.id, tax_id="", contact_email="")
    )
    db_session.expire_all()
    cleared = await GetBusinessVendorUseCase(uow).execute(
        GetBusinessVendorQuery(business_id=business_id, vendor_id=vendor.id)
    )
    assert cleared.tax_id.unmasked == "" and str(cleared.contact_email) == ""
