"""Editing a supplier: change or clear what was saved, with the same checks as when it was added."""

import uuid

import pytest

from app.shared.domain.exceptions import ConflictException, ValidationException
from app.vendors.application.commands.create_business_vendor import (
    CreateBusinessVendorCommand,
    CreateBusinessVendorUseCase,
)
from app.vendors.application.commands.update_business_vendor import (
    UpdateBusinessVendorCommand,
    UpdateBusinessVendorUseCase,
)
from tests.fakes.fake_unit_of_work import FakeUnitOfWork

BUSINESS = uuid.uuid4()
GSTIN = "27AAPFU0939F1ZV"
ADDRESS = dict(street="1 Road", city="Pune", state="Maharashtra", postal_code="411001")


async def _supplier(uow: FakeUnitOfWork, name: str = "Gupta Wholesale", **fields: object):
    return await CreateBusinessVendorUseCase(uow).execute(
        CreateBusinessVendorCommand(business_id=BUSINESS, legal_name=name, **fields)  # type: ignore[arg-type]
    )


async def _edit(uow: FakeUnitOfWork, vendor, **fields: object):
    return await UpdateBusinessVendorUseCase(uow).execute(
        UpdateBusinessVendorCommand(business_id=BUSINESS, vendor_id=vendor.id, **fields)  # type: ignore[arg-type]
    )


async def test_a_name_only_supplier_can_be_given_details_later() -> None:
    uow = FakeUnitOfWork()
    vendor = await _supplier(uow)

    edited = await _edit(uow, vendor, contact_email="a@gupta.example", tax_id=GSTIN.lower(), **ADDRESS)

    assert str(edited.contact_email) == "a@gupta.example"
    assert edited.tax_id.unmasked == GSTIN
    assert edited.address.city == "Pune" and edited.address.postal_code == "411001"


async def test_the_name_can_be_changed_and_is_tidied() -> None:
    uow = FakeUnitOfWork()
    vendor = await _supplier(uow)

    edited = await _edit(uow, vendor, legal_name="  Gupta   Traders ")

    assert edited.legal_name == "Gupta Traders"


async def test_a_blank_name_is_refused() -> None:
    uow = FakeUnitOfWork()
    vendor = await _supplier(uow)

    with pytest.raises(ValidationException):
        await _edit(uow, vendor, legal_name="   ")


async def test_a_name_another_supplier_already_has_is_refused_even_in_other_capitals() -> None:
    uow = FakeUnitOfWork()
    await _supplier(uow, "Sharma Stores")
    gupta = await _supplier(uow)

    with pytest.raises(ConflictException):
        await _edit(uow, gupta, legal_name="  sharma   STORES ")
    # keeping its own name (even re-typed in other capitals) is not a clash
    assert (await _edit(uow, gupta, legal_name="GUPTA WHOLESALE")).legal_name == "GUPTA WHOLESALE"


async def test_an_empty_email_or_tax_id_clears_it_and_leaving_it_out_keeps_it() -> None:
    uow = FakeUnitOfWork()
    vendor = await _supplier(uow, contact_email="a@gupta.example", tax_id=GSTIN)

    kept = await _edit(uow, vendor, legal_name="Gupta Traders")
    assert str(kept.contact_email) == "a@gupta.example" and kept.tax_id.unmasked == GSTIN

    cleared = await _edit(uow, vendor, contact_email="", tax_id="  ")
    assert str(cleared.contact_email) == "" and cleared.tax_id.unmasked == ""


@pytest.mark.parametrize("bad", ["27AAPFU0939F1ZW", "nonsense"])
async def test_a_mistyped_tax_id_is_refused(bad: str) -> None:
    uow = FakeUnitOfWork()
    vendor = await _supplier(uow)

    with pytest.raises(ValidationException):
        await _edit(uow, vendor, tax_id=bad)


async def test_a_bad_email_is_refused() -> None:
    uow = FakeUnitOfWork()
    vendor = await _supplier(uow)

    with pytest.raises(ValidationException):
        await _edit(uow, vendor, contact_email="not-an-email")


async def test_an_address_can_be_changed_cleared_but_never_left_half_filled() -> None:
    uow = FakeUnitOfWork()
    vendor = await _supplier(uow, **ADDRESS)

    moved = await _edit(uow, vendor, city="Mumbai")  # only the part given changes
    assert moved.address.city == "Mumbai" and moved.address.street == "1 Road"

    with pytest.raises(ValidationException):
        await _edit(uow, vendor, street="", city="")  # two parts emptied, two left

    cleared = await _edit(uow, vendor, street="", city="", state="", postal_code="")
    assert cleared.address.street == "" and cleared.address.postal_code == ""


async def test_a_half_filled_address_is_refused_for_a_supplier_with_none() -> None:
    uow = FakeUnitOfWork()
    vendor = await _supplier(uow)

    with pytest.raises(ValidationException):
        await _edit(uow, vendor, city="Pune")


async def test_adding_a_supplier_whose_name_already_exists_is_refused() -> None:
    uow = FakeUnitOfWork()
    await _supplier(uow, "Sharma Stores")

    with pytest.raises(ConflictException):
        await _supplier(uow, "  sharma   STORES ")
