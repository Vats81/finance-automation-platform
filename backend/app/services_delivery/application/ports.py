import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime


@dataclass
class BusinessProfile:
    legal_name: str = ""
    address: str = ""
    gstin: str = ""
    pan: str = ""
    payment_instructions: str = ""
    default_terms: str = ""


@dataclass
class Client:
    id: uuid.UUID
    company: str
    contact_name: str
    email: str
    phone: str | None = None
    gstin: str | None = None
    address: str | None = None
    lead_id: uuid.UUID | None = None
    created_at: datetime | None = None


@dataclass
class Project:
    id: uuid.UUID
    client_id: uuid.UUID
    name: str
    service_slug: str | None = None
    description: str | None = None
    status: str = "planned"
    status_note: str | None = None  # shown to the client
    start_on: date | None = None
    due_on: date | None = None
    fee_inr: int | None = None
    created_at: datetime | None = None


@dataclass
class Quote:
    id: uuid.UUID
    client_id: uuid.UUID
    title: str
    items: list[dict]
    gst_percent: int = 0
    number: str | None = None
    project_id: uuid.UUID | None = None
    status: str = "draft"
    valid_until: date | None = None
    intro: str | None = None
    terms: str | None = None
    issued_at: datetime | None = None
    decided_at: datetime | None = None
    created_at: datetime | None = None


@dataclass
class Invoice:
    id: uuid.UUID
    client_id: uuid.UUID
    items: list[dict]
    gst_percent: int = 0
    number: str | None = None
    project_id: uuid.UUID | None = None
    quote_id: uuid.UUID | None = None
    status: str = "draft"
    issue_date: date | None = None
    due_date: date | None = None
    notes: str | None = None
    issued_at: datetime | None = None
    created_at: datetime | None = None


@dataclass
class Payment:
    id: uuid.UUID
    invoice_id: uuid.UUID
    amount_paise: int
    paid_on: date
    method: str
    reference: str | None = None
    created_at: datetime | None = None


@dataclass(frozen=True)
class Event:
    entity: str
    entity_id: uuid.UUID
    actor_user_id: uuid.UUID | None
    detail: str
    created_at: datetime


@dataclass
class ClientUser:
    user_id: uuid.UUID
    email: str
    display_name: str = ""


class IDeliveryStore(ABC):
    @abstractmethod
    async def get_profile(self) -> BusinessProfile: ...

    @abstractmethod
    async def save_profile(self, profile: BusinessProfile) -> None: ...

    # clients and portal access
    @abstractmethod
    async def save_client(self, client: Client) -> Client: ...

    @abstractmethod
    async def get_client(self, client_id: uuid.UUID) -> Client | None: ...

    @abstractmethod
    async def list_clients(self) -> list[Client]: ...

    @abstractmethod
    async def client_for_lead(self, lead_id: uuid.UUID) -> Client | None: ...

    @abstractmethod
    async def client_for_user(self, user_id: uuid.UUID) -> Client | None: ...

    @abstractmethod
    async def portal_users(self, client_id: uuid.UUID) -> list[ClientUser]: ...

    @abstractmethod
    async def link_user(self, client_id: uuid.UUID, user_id: uuid.UUID) -> None: ...

    @abstractmethod
    async def unlink_user(self, client_id: uuid.UUID, user_id: uuid.UUID) -> bool: ...

    # projects
    @abstractmethod
    async def save_project(self, project: Project) -> Project: ...

    @abstractmethod
    async def get_project(self, project_id: uuid.UUID) -> Project | None: ...

    @abstractmethod
    async def list_projects(self, client_id: uuid.UUID | None = None) -> list[Project]: ...

    # quotations
    @abstractmethod
    async def save_quote(self, quote: Quote) -> Quote: ...

    @abstractmethod
    async def get_quote(self, quote_id: uuid.UUID) -> Quote | None: ...

    @abstractmethod
    async def list_quotes(self, client_id: uuid.UUID | None = None) -> list[Quote]: ...

    @abstractmethod
    async def delete_quote(self, quote_id: uuid.UUID) -> bool: ...

    # invoices and payments
    @abstractmethod
    async def save_invoice(self, invoice: Invoice) -> Invoice: ...

    @abstractmethod
    async def get_invoice(self, invoice_id: uuid.UUID) -> Invoice | None: ...

    @abstractmethod
    async def list_invoices(self, client_id: uuid.UUID | None = None) -> list[Invoice]: ...

    @abstractmethod
    async def delete_invoice(self, invoice_id: uuid.UUID) -> bool: ...

    @abstractmethod
    async def add_payment(self, payment: Payment) -> Payment: ...

    @abstractmethod
    async def delete_payment(self, invoice_id: uuid.UUID, payment_id: uuid.UUID) -> bool: ...

    @abstractmethod
    async def payments(self, invoice_id: uuid.UUID | None = None) -> list[Payment]: ...

    @abstractmethod
    async def numbers(self, kind: str) -> list[str]:
        """Every number already given to a quotation ("quote") or invoice ("invoice")."""

    # audit trail
    @abstractmethod
    async def log(
        self, entity: str, entity_id: uuid.UUID, actor_user_id: uuid.UUID | None, detail: str
    ) -> None: ...

    @abstractmethod
    async def events(self, entity: str, entity_id: uuid.UUID) -> list[Event]: ...
