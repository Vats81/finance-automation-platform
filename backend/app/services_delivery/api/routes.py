import uuid
from dataclasses import asdict
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.bootstrap.container import get_clock, get_uow
from app.bootstrap.unit_of_work import AppUnitOfWork
from app.identity.api.dependencies import get_current_local_user, require_platform_admin
from app.identity.domain.entities import User
from app.services_crm.infrastructure.store_impl import SqlAlchemyLeadStore, SqlAlchemyOfferingStore
from app.services_delivery.application.pdf import render_document
from app.services_delivery.application.ports import (
    BusinessProfile,
    Client,
    Invoice,
    Payment,
    Project,
    Quote,
)
from app.services_delivery.application.service import DeliveryService, InvoiceView, with_status
from app.services_delivery.domain.documents import totals
from app.services_delivery.infrastructure.store_impl import SqlAlchemyDeliveryStore
from app.shared.application.ports import IClock

admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_platform_admin)])
portal_router = APIRouter(prefix="/portal", tags=["client portal"])


async def get_delivery_service(
    uow: AppUnitOfWork = Depends(get_uow), clock: IClock = Depends(get_clock)
) -> DeliveryService:
    session = uow.session
    return DeliveryService(
        SqlAlchemyDeliveryStore(session),
        SqlAlchemyLeadStore(session),
        SqlAlchemyOfferingStore(session),
        uow.users,
        now=clock.now(),
    )


# ---- request and response shapes ----
class Item(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    description: str = Field(min_length=1, max_length=300)
    quantity: int = Field(ge=1, le=100_000)
    unit_price_inr: int = Field(ge=0, le=100_000_000)


class ProfileBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    legal_name: str = Field(max_length=200)
    address: str = Field(max_length=500)
    gstin: str = Field(max_length=20)
    pan: str = Field(max_length=20)
    payment_instructions: str = Field(max_length=1000)
    default_terms: str = Field(max_length=2000)


class ClientBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    company: str = Field(min_length=1, max_length=200)
    contact_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30, pattern=r"^[0-9+()\- ]*$")
    gstin: str | None = Field(default=None, max_length=20)
    address: str | None = Field(default=None, max_length=500)


class ClientChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    company: str | None = Field(default=None, max_length=200)
    contact_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30, pattern=r"^[0-9+()\- ]*$")
    gstin: str | None = Field(default=None, max_length=20)
    address: str | None = Field(default=None, max_length=500)


class PortalAccessBody(BaseModel):
    email: EmailStr


class ProjectBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    client_id: uuid.UUID
    name: str = Field(min_length=1, max_length=200)
    service_slug: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=3000)
    start_on: date | None = None
    due_on: date | None = None
    fee_inr: int | None = Field(default=None, ge=0, le=1_000_000_000)


class ProjectChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=3000)
    status: Literal["planned", "in_progress", "on_hold", "completed", "cancelled"] | None = None
    status_note: str | None = Field(default=None, max_length=1000)
    start_on: date | None = None
    due_on: date | None = None
    fee_inr: int | None = Field(default=None, ge=0, le=1_000_000_000)


class QuoteBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    client_id: uuid.UUID
    title: str = Field(min_length=1, max_length=200)
    items: list[Item] = Field(min_length=1, max_length=50)
    gst_percent: int = Field(default=0, ge=0, le=28)
    project_id: uuid.UUID | None = None
    valid_until: date | None = None
    intro: str | None = Field(default=None, max_length=3000)
    terms: str | None = Field(default=None, max_length=3000)


class QuoteChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=200)
    items: list[Item] | None = Field(default=None, min_length=1, max_length=50)
    gst_percent: int | None = Field(default=None, ge=0, le=28)
    project_id: uuid.UUID | None = None
    valid_until: date | None = None
    intro: str | None = Field(default=None, max_length=3000)
    terms: str | None = Field(default=None, max_length=3000)


class InvoiceBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    client_id: uuid.UUID
    items: list[Item] = Field(min_length=1, max_length=50)
    gst_percent: int = Field(default=0, ge=0, le=28)
    project_id: uuid.UUID | None = None
    issue_date: date | None = None
    due_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)


class InvoiceChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    items: list[Item] | None = Field(default=None, min_length=1, max_length=50)
    gst_percent: int | None = Field(default=None, ge=0, le=28)
    project_id: uuid.UUID | None = None
    issue_date: date | None = None
    due_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)


class PaymentBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    amount_paise: int = Field(gt=0, le=100_000_000_000)
    paid_on: date
    method: Literal["bank_transfer", "upi", "cash", "cheque", "other"]
    reference: str | None = Field(default=None, max_length=100)


class RespondBody(BaseModel):
    accept: bool


class ClientOut(BaseModel):
    id: uuid.UUID
    company: str
    contact_name: str
    email: str
    phone: str | None
    gstin: str | None
    address: str | None
    lead_id: uuid.UUID | None
    created_at: datetime | None


class PortalUserOut(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str


class ProjectOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    name: str
    service_slug: str | None
    description: str | None
    status: str
    status_note: str | None
    start_on: date | None
    due_on: date | None
    fee_inr: int | None


class TotalsOut(BaseModel):
    subtotal_paise: int
    gst_paise: int
    total_paise: int


class QuoteOut(BaseModel):
    id: uuid.UUID
    number: str | None
    client_id: uuid.UUID
    project_id: uuid.UUID | None
    title: str
    status: str
    valid_until: date | None
    gst_percent: int
    items: list[Item]
    intro: str | None
    terms: str | None
    totals: TotalsOut
    issued_at: datetime | None
    decided_at: datetime | None


class PaymentOut(BaseModel):
    id: uuid.UUID
    amount_paise: int
    paid_on: date
    method: str
    reference: str | None


class InvoiceOut(BaseModel):
    id: uuid.UUID
    number: str | None
    client_id: uuid.UUID
    project_id: uuid.UUID | None
    quote_id: uuid.UUID | None
    status: str
    payment_status: str
    issue_date: date | None
    due_date: date | None
    gst_percent: int
    items: list[Item]
    notes: str | None
    totals: TotalsOut
    paid_paise: int
    balance_paise: int
    payments: list[PaymentOut]


class EventOut(BaseModel):
    detail: str
    created_at: datetime


def _client(c: Client) -> ClientOut:
    return ClientOut(**asdict(c))


def _project(p: Project) -> ProjectOut:
    values = asdict(p)
    values.pop("created_at")
    return ProjectOut(**values)


def _quote(q: Quote, today: date) -> QuoteOut:
    return QuoteOut(
        id=q.id,
        number=q.number,
        client_id=q.client_id,
        project_id=q.project_id,
        title=q.title,
        status=with_status(q, today),
        valid_until=q.valid_until,
        gst_percent=q.gst_percent,
        items=[Item(**i) for i in q.items],
        intro=q.intro,
        terms=q.terms,
        totals=TotalsOut(**asdict(totals(q.items, q.gst_percent))),
        issued_at=q.issued_at,
        decided_at=q.decided_at,
    )


async def _invoice(service: DeliveryService, view: InvoiceView) -> InvoiceOut:
    i = view.invoice
    payments: list[Payment] = await service.store.payments(i.id)
    return InvoiceOut(
        id=i.id,
        number=i.number,
        client_id=i.client_id,
        project_id=i.project_id,
        quote_id=i.quote_id,
        status=i.status,
        payment_status=view.payment_status,
        issue_date=i.issue_date,
        due_date=i.due_date,
        gst_percent=i.gst_percent,
        items=[Item(**x) for x in i.items],
        notes=i.notes,
        totals=TotalsOut(**asdict(totals(i.items, i.gst_percent))),
        paid_paise=view.paid_paise,
        balance_paise=view.balance_paise,
        payments=[
            PaymentOut(
                id=p.id,
                amount_paise=p.amount_paise,
                paid_on=p.paid_on,
                method=p.method,
                reference=p.reference,
            )
            for p in payments
        ],
    )


def _items(items: list[Item]) -> list[dict]:
    return [i.model_dump() for i in items]


def _pdf(content: bytes, name: str) -> Response:
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


async def _quote_pdf(service: DeliveryService, quote: Quote) -> Response:
    client = await service.store.get_client(quote.client_id)
    assert client is not None
    content = render_document(
        kind="quote", doc=quote, client=client, profile=await service.store.get_profile()
    )
    return _pdf(content, quote.number or "quotation-draft")


async def _invoice_pdf(service: DeliveryService, invoice: Invoice) -> Response:
    client = await service.store.get_client(invoice.client_id)
    assert client is not None
    content = render_document(
        kind="invoice",
        doc=invoice,
        client=client,
        profile=await service.store.get_profile(),
        payments=await service.store.payments(invoice.id),
    )
    return _pdf(content, invoice.number or "invoice-draft")


# ---- admin ----
@admin_router.get("/business-profile", response_model=ProfileBody)
async def get_profile(service: DeliveryService = Depends(get_delivery_service)) -> ProfileBody:
    return ProfileBody(**asdict(await service.store.get_profile()))


@admin_router.put("/business-profile", response_model=ProfileBody)
async def put_profile(
    body: ProfileBody,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> ProfileBody:
    await service.store.save_profile(BusinessProfile(**body.model_dump()))
    await service.store.log("profile", uuid.UUID(int=1), admin.id, "business details saved")
    return body


class OverviewOut(BaseModel):
    clients: int
    active_projects: int
    quotes_issued: int
    quotes_accepted: int
    quote_value_open_paise: int
    invoiced_paise: int
    received_paise: int
    outstanding_paise: int
    overdue_paise: int


@admin_router.get("/finance-overview", response_model=OverviewOut)
async def finance_overview(service: DeliveryService = Depends(get_delivery_service)) -> OverviewOut:
    return OverviewOut(**asdict(await service.overview()))


@admin_router.get("/clients", response_model=list[ClientOut])
async def list_clients(service: DeliveryService = Depends(get_delivery_service)) -> list[ClientOut]:
    return [_client(c) for c in await service.store.list_clients()]


@admin_router.post("/clients", response_model=ClientOut, status_code=201)
async def create_client(
    body: ClientBody,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> ClientOut:
    data = body.model_dump()
    client = await service.create_client(admin.id, **{**data, "email": str(body.email)})
    return _client(client)


@admin_router.post("/leads/{lead_id}/client", response_model=ClientOut)
async def make_client_from_lead(
    lead_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> ClientOut:
    return _client(await service.convert_lead(admin.id, lead_id))


@admin_router.patch("/clients/{client_id}", response_model=ClientOut)
async def edit_client(
    client_id: uuid.UUID,
    body: ClientChange,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> ClientOut:
    return _client(await service.update_client(admin.id, client_id, **body.model_dump(exclude_unset=True)))


@admin_router.get("/clients/{client_id}/portal-users", response_model=list[PortalUserOut])
async def portal_users(
    client_id: uuid.UUID, service: DeliveryService = Depends(get_delivery_service)
) -> list[PortalUserOut]:
    return [PortalUserOut(**asdict(u)) for u in await service.store.portal_users(client_id)]


@admin_router.post("/clients/{client_id}/portal-users", response_model=list[PortalUserOut], status_code=201)
async def grant_portal_access(
    client_id: uuid.UUID,
    body: PortalAccessBody,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> list[PortalUserOut]:
    users = await service.grant_portal_access(admin.id, client_id, str(body.email))
    return [PortalUserOut(**asdict(u)) for u in users]


@admin_router.delete("/clients/{client_id}/portal-users/{user_id}", status_code=204)
async def revoke_portal_access(
    client_id: uuid.UUID,
    user_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> Response:
    await service.revoke_portal_access(admin.id, client_id, user_id)
    return Response(status_code=204)


@admin_router.get("/projects", response_model=list[ProjectOut])
async def list_projects(service: DeliveryService = Depends(get_delivery_service)) -> list[ProjectOut]:
    return [_project(p) for p in await service.store.list_projects()]


@admin_router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_project(
    body: ProjectBody,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> ProjectOut:
    data = body.model_dump()
    client_id = data.pop("client_id")
    return _project(await service.create_project(admin.id, client_id, **data))


@admin_router.patch("/projects/{project_id}", response_model=ProjectOut)
async def edit_project(
    project_id: uuid.UUID,
    body: ProjectChange,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> ProjectOut:
    return _project(await service.update_project(admin.id, project_id, **body.model_dump(exclude_unset=True)))


@admin_router.get("/quotes", response_model=list[QuoteOut])
async def list_quotes(
    service: DeliveryService = Depends(get_delivery_service), clock: IClock = Depends(get_clock)
) -> list[QuoteOut]:
    return [_quote(q, clock.now().date()) for q in await service.store.list_quotes()]


@admin_router.post("/quotes", response_model=QuoteOut, status_code=201)
async def create_quote(
    body: QuoteBody,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
    clock: IClock = Depends(get_clock),
) -> QuoteOut:
    data = body.model_dump(exclude_none=True)
    data["items"] = _items(body.items)
    client_id = data.pop("client_id")
    return _quote(await service.create_quote(admin.id, client_id, **data), clock.now().date())


@admin_router.post("/leads/{lead_id}/quote-draft", response_model=QuoteOut, status_code=201)
async def draft_quote_from_lead(
    lead_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
    clock: IClock = Depends(get_clock),
) -> QuoteOut:
    return _quote(await service.draft_quote_from_lead(admin.id, lead_id), clock.now().date())


@admin_router.patch("/quotes/{quote_id}", response_model=QuoteOut)
async def edit_quote(
    quote_id: uuid.UUID,
    body: QuoteChange,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
    clock: IClock = Depends(get_clock),
) -> QuoteOut:
    data = body.model_dump(exclude_unset=True)
    if body.items is not None:
        data["items"] = _items(body.items)
    return _quote(await service.update_quote(admin.id, quote_id, **data), clock.now().date())


@admin_router.post("/quotes/{quote_id}/issue", response_model=QuoteOut)
async def issue_quote(
    quote_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
    clock: IClock = Depends(get_clock),
) -> QuoteOut:
    return _quote(await service.issue_quote(admin.id, quote_id), clock.now().date())


@admin_router.post("/quotes/{quote_id}/withdraw", response_model=QuoteOut)
async def withdraw_quote(
    quote_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
    clock: IClock = Depends(get_clock),
) -> QuoteOut:
    return _quote(await service.withdraw_quote(admin.id, quote_id), clock.now().date())


@admin_router.delete("/quotes/{quote_id}", status_code=204)
async def delete_quote(
    quote_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> Response:
    await service.delete_quote(admin.id, quote_id)
    return Response(status_code=204)


@admin_router.get("/quotes/{quote_id}/pdf")
async def quote_pdf(
    quote_id: uuid.UUID, service: DeliveryService = Depends(get_delivery_service)
) -> Response:
    return await _quote_pdf(service, await service.get_quote(quote_id))


@admin_router.post("/quotes/{quote_id}/invoice", response_model=InvoiceOut, status_code=201)
async def invoice_from_quote(
    quote_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> InvoiceOut:
    invoice = await service.invoice_from_quote(admin.id, quote_id)
    return await _invoice(service, await service.invoice_view(invoice))


@admin_router.get("/quotes/{quote_id}/history", response_model=list[EventOut])
async def quote_history(
    quote_id: uuid.UUID, service: DeliveryService = Depends(get_delivery_service)
) -> list[EventOut]:
    return [
        EventOut(detail=e.detail, created_at=e.created_at)
        for e in await service.store.events("quote", quote_id)
    ]


@admin_router.get("/invoices", response_model=list[InvoiceOut])
async def list_invoices(service: DeliveryService = Depends(get_delivery_service)) -> list[InvoiceOut]:
    return [await _invoice(service, v) for v in await service.invoice_views()]


@admin_router.post("/invoices", response_model=InvoiceOut, status_code=201)
async def create_invoice(
    body: InvoiceBody,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> InvoiceOut:
    data = body.model_dump(exclude_none=True)
    data["items"] = _items(body.items)
    client_id = data.pop("client_id")
    invoice = await service.create_invoice(admin.id, client_id, **data)
    return await _invoice(service, await service.invoice_view(invoice))


@admin_router.patch("/invoices/{invoice_id}", response_model=InvoiceOut)
async def edit_invoice(
    invoice_id: uuid.UUID,
    body: InvoiceChange,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> InvoiceOut:
    data = body.model_dump(exclude_unset=True)
    if body.items is not None:
        data["items"] = _items(body.items)
    invoice = await service.update_invoice(admin.id, invoice_id, **data)
    return await _invoice(service, await service.invoice_view(invoice))


@admin_router.post("/invoices/{invoice_id}/issue", response_model=InvoiceOut)
async def issue_invoice(
    invoice_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> InvoiceOut:
    invoice = await service.issue_invoice(admin.id, invoice_id)
    return await _invoice(service, await service.invoice_view(invoice))


@admin_router.post("/invoices/{invoice_id}/void", response_model=InvoiceOut)
async def void_invoice(
    invoice_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> InvoiceOut:
    invoice = await service.void_invoice(admin.id, invoice_id)
    return await _invoice(service, await service.invoice_view(invoice))


@admin_router.delete("/invoices/{invoice_id}", status_code=204)
async def delete_invoice(
    invoice_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> Response:
    await service.delete_invoice(admin.id, invoice_id)
    return Response(status_code=204)


@admin_router.post("/invoices/{invoice_id}/payments", response_model=InvoiceOut, status_code=201)
async def record_payment(
    invoice_id: uuid.UUID,
    body: PaymentBody,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> InvoiceOut:
    view = await service.record_payment(admin.id, invoice_id, **body.model_dump())
    return await _invoice(service, view)


@admin_router.delete("/invoices/{invoice_id}/payments/{payment_id}", response_model=InvoiceOut)
async def remove_payment(
    invoice_id: uuid.UUID,
    payment_id: uuid.UUID,
    admin: User = Depends(require_platform_admin),
    service: DeliveryService = Depends(get_delivery_service),
) -> InvoiceOut:
    return await _invoice(service, await service.remove_payment(admin.id, invoice_id, payment_id))


@admin_router.get("/invoices/{invoice_id}/pdf")
async def invoice_pdf(
    invoice_id: uuid.UUID, service: DeliveryService = Depends(get_delivery_service)
) -> Response:
    return await _invoice_pdf(service, await service.get_invoice(invoice_id))


@admin_router.get("/invoices/{invoice_id}/history", response_model=list[EventOut])
async def invoice_history(
    invoice_id: uuid.UUID, service: DeliveryService = Depends(get_delivery_service)
) -> list[EventOut]:
    return [
        EventOut(detail=e.detail, created_at=e.created_at)
        for e in await service.store.events("invoice", invoice_id)
    ]


# ---- client portal ----
class PortalOut(BaseModel):
    client: ClientOut
    projects: list[ProjectOut]
    quotes: list[QuoteOut]
    invoices: list[InvoiceOut]
    business_name: str


async def _portal_client(
    user: User = Depends(get_current_local_user), service: DeliveryService = Depends(get_delivery_service)
) -> Client:
    return await service.client_for_login(user.id)


@portal_router.get("/me", response_model=PortalOut)
async def portal_home(
    client: Client = Depends(_portal_client),
    service: DeliveryService = Depends(get_delivery_service),
    clock: IClock = Depends(get_clock),
) -> PortalOut:
    return PortalOut(
        client=_client(client),
        projects=[_project(p) for p in await service.store.list_projects(client.id)],
        quotes=[_quote(q, clock.now().date()) for q in await service.portal_quotes(client)],
        invoices=[
            await _invoice(service, v) for v in await service.invoice_views(client.id, issued_only=True)
        ],
        business_name=(await service.store.get_profile()).legal_name,
    )


@portal_router.post("/quotes/{quote_id}/respond", response_model=QuoteOut)
async def respond_to_quote(
    quote_id: uuid.UUID,
    body: RespondBody,
    user: User = Depends(get_current_local_user),
    client: Client = Depends(_portal_client),
    service: DeliveryService = Depends(get_delivery_service),
    clock: IClock = Depends(get_clock),
) -> QuoteOut:
    quote = await service.respond_to_quote(client, user.id, quote_id, accept=body.accept)
    return _quote(quote, clock.now().date())


@portal_router.get("/quotes/{quote_id}/pdf")
async def portal_quote_pdf(
    quote_id: uuid.UUID,
    client: Client = Depends(_portal_client),
    service: DeliveryService = Depends(get_delivery_service),
) -> Response:
    return await _quote_pdf(service, await service.portal_quote(client, quote_id))


@portal_router.get("/invoices/{invoice_id}/pdf")
async def portal_invoice_pdf(
    invoice_id: uuid.UUID,
    client: Client = Depends(_portal_client),
    service: DeliveryService = Depends(get_delivery_service),
) -> Response:
    view = await service.portal_invoice(client, invoice_id)
    return await _invoice_pdf(service, view.invoice)
