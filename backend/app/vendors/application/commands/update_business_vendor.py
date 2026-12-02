import uuid
from dataclasses import dataclass

from app.shared.domain.exceptions import ConflictException, ValidationException
from app.vendors.application.ports import VendorsUnitOfWork
from app.vendors.domain.entities import Vendor
from app.vendors.domain.exceptions import VendorNotFoundException
from app.vendors.domain.value_objects import Address, TaxId, VendorEmailAddress


@dataclass(frozen=True)
class UpdateBusinessVendorCommand:
    """Anything left as None is unchanged. For the email and tax ID, an empty string clears it. For the
    address, each part given replaces that part (an empty string clears it); once every part is empty the
    address is cleared, and a half-filled address is refused.
    """

    business_id: uuid.UUID
    vendor_id: uuid.UUID
    legal_name: str | None = None
    contact_email: str | None = None
    tax_id: str | None = None
    street: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None


def _same_name(a: str, b: str) -> bool:
    return " ".join(a.split()).lower() == " ".join(b.split()).lower()


class UpdateBusinessVendorUseCase:
    """Loads via get_by_id_for_business (not get_by_id) so a vendor outside
    the acting business — including AP-automation vendors, which always
    have business_id=None — can never be edited from here.
    """

    def __init__(self, uow: VendorsUnitOfWork) -> None:
        self._uow = uow

    async def execute(self, command: UpdateBusinessVendorCommand) -> Vendor:
        vendor = await self._uow.vendors.get_by_id_for_business(command.vendor_id, command.business_id)
        if vendor is None:
            raise VendorNotFoundException(f"Vendor {command.vendor_id} not found")

        name = None
        if command.legal_name is not None:
            name = " ".join(command.legal_name.split())
            if not name:
                raise ValidationException("Enter the supplier's name.")
            others, _ = await self._uow.vendors.list_for_business(command.business_id, offset=0, limit=10_000)
            if any(o.id != vendor.id and _same_name(o.legal_name, name) for o in others):
                raise ConflictException(f"You already have a supplier called {name}.")

        email = None
        if command.contact_email is not None:
            given = command.contact_email.strip()
            email = VendorEmailAddress(given) if given else VendorEmailAddress.not_provided()

        tax_id = None
        if command.tax_id is not None:
            given = "".join(command.tax_id.split()).upper()
            tax_id = TaxId(given) if given else TaxId.not_provided()

        address = None
        parts = [command.street, command.city, command.state, command.postal_code]
        if any(part is not None for part in parts):
            current = vendor.address
            street, city, state, postal_code = (
                (new if new is not None else old).strip()
                for new, old in zip(
                    parts,
                    [current.street, current.city, current.state, current.postal_code],
                    strict=True,
                )
            )
            if not any([street, city, state, postal_code]):
                address = Address.not_provided()
            elif all([street, city, state, postal_code]):
                address = Address(
                    street=street,
                    city=city,
                    state=state,
                    postal_code=postal_code,
                    country=command.country or current.country,
                )
            else:
                raise ValidationException(
                    "Fill in the whole address (street, city, state and postal code) or leave it empty."
                )

        vendor.update_details(legal_name=name, contact_email=email, tax_id=tax_id, address=address)
        await self._uow.vendors.update(vendor)
        await self._uow.commit()
        return vendor
