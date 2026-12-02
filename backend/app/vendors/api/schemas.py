import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.vendors.domain.entities import Vendor
from app.vendors.domain.value_objects import VendorStatus


class AddressSchema(BaseModel):
    street: str
    city: str
    state: str
    postal_code: str
    country: str = "US"


class CreateVendorRequest(BaseModel):
    legal_name: str = Field(min_length=1, max_length=255)
    contact_email: EmailStr
    tax_id: str = Field(description="EIN, format ##-#######")
    address: AddressSchema


class CreateBusinessVendorRequest(BaseModel):
    """A small business's supplier: only the name is required."""

    legal_name: str = Field(min_length=1, max_length=255)
    contact_email: EmailStr | None = None
    tax_id: str | None = Field(default=None, max_length=20, description="GSTIN, PAN or US EIN")
    address: AddressSchema | None = None

    @field_validator("contact_email", "tax_id", mode="before")
    @classmethod
    def _blank_means_not_given(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value


class AddressEditSchema(BaseModel):
    """The whole address as the form shows it: empty parts are allowed (all empty clears the address)."""

    street: str = Field(default="", max_length=255)
    city: str = Field(default="", max_length=120)
    state: str = Field(default="", max_length=120)
    postal_code: str = Field(default="", max_length=20)
    country: str = Field(default="US", max_length=2)


class UpdateBusinessVendorRequest(BaseModel):
    """Anything left out is unchanged; an empty email or tax ID clears it."""

    legal_name: str | None = Field(default=None, max_length=255)
    contact_email: str | None = Field(default=None, max_length=320)
    tax_id: str | None = Field(default=None, max_length=20)
    address: AddressEditSchema | None = None


class UpdateVendorRequest(BaseModel):
    legal_name: str | None = None
    contact_email: EmailStr | None = None
    address: AddressSchema | None = None


class VendorResponse(BaseModel):
    id: uuid.UUID
    legal_name: str
    contact_email: str
    tax_id_masked: str
    address: AddressSchema
    status: VendorStatus
    has_w9_on_file: bool
    created_at: datetime

    @classmethod
    def from_domain(cls, vendor: Vendor) -> "VendorResponse":
        return cls(
            id=vendor.id,
            legal_name=vendor.legal_name,
            contact_email=str(vendor.contact_email),
            tax_id_masked=vendor.tax_id.masked(),
            address=AddressSchema(
                street=vendor.address.street,
                city=vendor.address.city,
                state=vendor.address.state,
                postal_code=vendor.address.postal_code,
                country=vendor.address.country,
            ),
            status=vendor.status,
            has_w9_on_file=vendor.w9_document_reference is not None,
            created_at=vendor.created_at,
        )


class PagedVendorsResponse(BaseModel):
    items: list[VendorResponse]
    total: int
    offset: int
    limit: int
