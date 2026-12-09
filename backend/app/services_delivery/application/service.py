"""Everything the admin and the client portal can do with clients, projects, quotations and invoices.

One class so the rules (who may see what, which moves are allowed, when a number is given) are in one place.
The routes only translate HTTP to these calls.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.identity.domain.repository import IUserRepository
from app.services_crm.application.ports import ILeadStore, IOfferingStore
from app.services_delivery.application.ports import (
    BusinessProfile,
    Client,
    ClientUser,
    IDeliveryStore,
    Invoice,
    Payment,
    Project,
    Quote,
)
from app.services_delivery.domain.documents import (
    MAX_GST_PERCENT,
    MAX_ITEMS,
    PAYMENT_METHODS,
    QUOTE_ADMIN_MOVES,
    QUOTE_CLIENT_MOVES,
    QUOTE_CLIENT_VISIBLE,
    QUOTE_VALID_DAYS,
    InvoiceStatus,
    ProjectStatus,
    QuoteStatus,
    next_number,
    payment_status,
    quote_is_expired,
    totals,
)
from app.shared.domain.exceptions import ConflictException, NotFoundException, ValidationException

DEFAULT_GST_PERCENT = 18
STANDARD_TERMS = (
    "50% is payable to start and 50% on delivery. Third-party licences and usage fees are paid by the "
    "client to the provider. Work outside the scope above is quoted separately."
)


def clean_items(items: list[dict]) -> list[dict]:
    if not 1 <= len(items) <= MAX_ITEMS:
        raise ValidationException(f"A document needs between 1 and {MAX_ITEMS} line items.")
    cleaned = []
    for item in items:
        description = str(item.get("description", "")).strip()
        quantity, price = item.get("quantity"), item.get("unit_price_inr")
        if not description:
            raise ValidationException("Every line item needs a description.")
        if not isinstance(quantity, int) or not 1 <= quantity <= 100_000:
            raise ValidationException("Quantity must be a whole number from 1 to 100000.")
        if not isinstance(price, int) or not 0 <= price <= 100_000_000:
            raise ValidationException("Unit price must be a whole number of rupees, 0 or more.")
        cleaned.append({"description": description[:300], "quantity": quantity, "unit_price_inr": price})
    return cleaned


def _check_gst(percent: int) -> int:
    if not 0 <= percent <= MAX_GST_PERCENT:
        raise ValidationException(f"GST must be between 0 and {MAX_GST_PERCENT} percent.")
    return percent


@dataclass(frozen=True)
class InvoiceView:
    invoice: Invoice
    paid_paise: int
    total_paise: int

    @property
    def balance_paise(self) -> int:
        return max(self.total_paise - self.paid_paise, 0)

    @property
    def payment_status(self) -> str:
        return payment_status(self.total_paise, self.paid_paise)


@dataclass(frozen=True)
class FinanceOverview:
    clients: int
    active_projects: int
    quotes_issued: int
    quotes_accepted: int
    quote_value_open_paise: int
    invoiced_paise: int
    received_paise: int
    outstanding_paise: int
    overdue_paise: int


class DeliveryService:
    def __init__(
        self,
        store: IDeliveryStore,
        leads: ILeadStore,
        offerings: IOfferingStore,
        users: IUserRepository,
        *,
        now: datetime,
    ) -> None:
        self.store = store
        self._leads = leads
        self._offerings = offerings
        self._users = users
        self._now = now
        self._today = now.date()

    # ---- business details -------------------------------------------------------------------------------
    async def require_profile(self) -> BusinessProfile:
        profile = await self.store.get_profile()
        if not profile.legal_name.strip():
            raise ValidationException("Add your business details (legal name) before issuing a document.")
        return profile

    # ---- clients ----------------------------------------------------------------------------------------
    async def create_client(
        self, actor: uuid.UUID, *, company: str, contact_name: str, email: str, **extra: str | None
    ) -> Client:
        client = await self.store.save_client(
            Client(
                id=uuid.uuid4(),
                company=company.strip(),
                contact_name=contact_name.strip(),
                email=email.strip().lower(),
                phone=extra.get("phone") or None,
                gstin=(extra.get("gstin") or "").upper() or None,
                address=extra.get("address") or None,
            )
        )
        await self.store.log("client", client.id, actor, "client added")
        return client

    async def update_client(self, actor: uuid.UUID, client_id: uuid.UUID, **changes: str | None) -> Client:
        client = await self._client(client_id)
        for name in ("company", "contact_name"):
            value = (changes.get(name) or "").strip()
            if name in changes and changes[name] is not None:
                if not value:
                    raise ValidationException(f"{name.replace('_', ' ').capitalize()} cannot be empty.")
                setattr(client, name, value)
        for name in ("phone", "gstin", "address"):
            if changes.get(name) is not None:
                value = (changes[name] or "").strip()
                setattr(client, name, (value.upper() if name == "gstin" else value) or None)
        await self.store.save_client(client)
        await self.store.log("client", client.id, actor, "client details edited")
        return client

    async def convert_lead(self, actor: uuid.UUID, lead_id: uuid.UUID) -> Client:
        existing = await self.store.client_for_lead(lead_id)
        if existing:
            return existing
        lead = await self._leads.get(lead_id)
        if lead is None:
            raise NotFoundException("Lead not found")
        client = await self.store.save_client(
            Client(
                id=uuid.uuid4(),
                company=lead.company,
                contact_name=lead.name,
                email=lead.email,
                phone=lead.phone,
                lead_id=lead.id,
            )
        )
        await self.store.log("client", client.id, actor, f"made from lead {lead.id}")
        return client

    async def grant_portal_access(
        self, actor: uuid.UUID, client_id: uuid.UUID, email: str
    ) -> list[ClientUser]:
        await self._client(client_id)
        user = await self._users.get_by_email(email.strip().lower())
        if user is None:
            raise ValidationException(
                "Nobody has signed up with that email. Ask them to create a login at /app/signup first."
            )
        elsewhere = await self.store.client_for_user(user.id)
        if elsewhere and elsewhere.id != client_id:
            raise ConflictException(f"That login already belongs to {elsewhere.company}.")
        await self.store.link_user(client_id, user.id)
        await self.store.log("client", client_id, actor, f"portal access given to {user.email}")
        return await self.store.portal_users(client_id)

    async def revoke_portal_access(self, actor: uuid.UUID, client_id: uuid.UUID, user_id: uuid.UUID) -> None:
        if not await self.store.unlink_user(client_id, user_id):
            raise NotFoundException("That login does not have access.")
        await self.store.log("client", client_id, actor, f"portal access removed for user {user_id}")

    async def _client(self, client_id: uuid.UUID) -> Client:
        client = await self.store.get_client(client_id)
        if client is None:
            raise NotFoundException("Client not found")
        return client

    # ---- projects ---------------------------------------------------------------------------------------
    async def create_project(self, actor: uuid.UUID, client_id: uuid.UUID, **fields) -> Project:
        await self._client(client_id)
        project = await self.store.save_project(Project(id=uuid.uuid4(), client_id=client_id, **fields))
        await self.store.log("project", project.id, actor, "project created")
        return project

    async def update_project(self, actor: uuid.UUID, project_id: uuid.UUID, **changes) -> Project:
        project = await self.store.get_project(project_id)
        if project is None:
            raise NotFoundException("Project not found")
        if "status" in changes and changes["status"] is not None:
            ProjectStatus(changes["status"])  # validates
        note = []
        for name, value in changes.items():
            if value is not None and getattr(project, name) != value:
                setattr(project, name, value)
                note.append(name)
        if note:
            await self.store.save_project(project)
            await self.store.log("project", project.id, actor, "changed " + ", ".join(note))
        return project

    # ---- quotations -------------------------------------------------------------------------------------
    async def draft_quote_from_lead(self, actor: uuid.UUID, lead_id: uuid.UUID) -> Quote:
        """A starting point built from the enquiry and the price list. A person reviews and edits it."""
        client = await self.convert_lead(actor, lead_id)
        lead = await self._leads.get(lead_id)
        assert lead is not None
        prices = {o.slug: o for o in await self._offerings.list_all()}
        items = [
            {
                "description": f"{prices[s].name}: first scope",
                "quantity": 1,
                "unit_price_inr": prices[s].starting_price_inr,
            }
            for s in lead.services
            if s in prices
        ] or [{"description": "Scope to be agreed after discovery", "quantity": 1, "unit_price_inr": 0}]
        profile = await self.store.get_profile()
        intro = (
            f"What you told us: {lead.challenges.strip()}"
            if lead.challenges and lead.challenges.strip()
            else None
        )
        return await self._new_quote(
            actor,
            client.id,
            title=f"Proposal for {lead.company}",
            items=items,
            gst_percent=DEFAULT_GST_PERCENT if profile.gstin.strip() else 0,
            intro=intro,
            terms=profile.default_terms.strip() or STANDARD_TERMS,
        )

    async def create_quote(self, actor: uuid.UUID, client_id: uuid.UUID, **fields) -> Quote:
        await self._client(client_id)
        profile = await self.store.get_profile()
        fields.setdefault("terms", profile.default_terms.strip() or STANDARD_TERMS)
        return await self._new_quote(actor, client_id, **fields)

    async def _new_quote(self, actor: uuid.UUID, client_id: uuid.UUID, **fields) -> Quote:
        fields["items"] = clean_items(fields["items"])
        fields["gst_percent"] = _check_gst(fields.get("gst_percent", 0))
        fields.setdefault("valid_until", self._today + timedelta(days=QUOTE_VALID_DAYS))
        quote = await self.store.save_quote(Quote(id=uuid.uuid4(), client_id=client_id, **fields))
        await self.store.log("quote", quote.id, actor, "draft created")
        return quote

    async def update_quote(self, actor: uuid.UUID, quote_id: uuid.UUID, **changes) -> Quote:
        quote = await self.get_quote(quote_id)
        if quote.status != QuoteStatus.DRAFT:
            raise ConflictException(
                "Only a draft can be edited. Withdraw an issued quotation and write a new one."
            )
        if changes.get("items") is not None:
            changes["items"] = clean_items(changes["items"])
        if changes.get("gst_percent") is not None:
            _check_gst(changes["gst_percent"])
        for name, value in changes.items():
            if value is not None:
                setattr(quote, name, value)
        await self.store.save_quote(quote)
        await self.store.log("quote", quote.id, actor, "draft edited")
        return quote

    async def issue_quote(self, actor: uuid.UUID, quote_id: uuid.UUID) -> Quote:
        quote = await self.get_quote(quote_id)
        self._allow_admin_move(quote, QuoteStatus.ISSUED)
        await self.require_profile()
        if totals(quote.items, quote.gst_percent).total_paise <= 0:
            raise ValidationException("The total must be more than zero before the quotation is issued.")
        quote.number = next_number("Q", self._today.year, await self.store.numbers("quote"))
        quote.status = QuoteStatus.ISSUED.value
        quote.issued_at = self._now
        await self.store.save_quote(quote)
        await self.store.log("quote", quote.id, actor, f"issued as {quote.number}")
        return quote

    async def withdraw_quote(self, actor: uuid.UUID, quote_id: uuid.UUID) -> Quote:
        quote = await self.get_quote(quote_id)
        self._allow_admin_move(quote, QuoteStatus.WITHDRAWN)
        quote.status = QuoteStatus.WITHDRAWN.value
        await self.store.save_quote(quote)
        await self.store.log("quote", quote.id, actor, "withdrawn")
        return quote

    async def delete_quote(self, actor: uuid.UUID, quote_id: uuid.UUID) -> None:
        quote = await self.get_quote(quote_id)
        if quote.status != QuoteStatus.DRAFT:
            raise ConflictException("Only a draft can be deleted.")
        await self.store.delete_quote(quote_id)
        await self.store.log("quote", quote_id, actor, "draft deleted")

    def _allow_admin_move(self, quote: Quote, target: QuoteStatus) -> None:
        if target not in QUOTE_ADMIN_MOVES[QuoteStatus(quote.status)]:
            raise ConflictException(f"A {quote.status} quotation cannot become {target.value}.")

    async def get_quote(self, quote_id: uuid.UUID) -> Quote:
        quote = await self.store.get_quote(quote_id)
        if quote is None:
            raise NotFoundException("Quotation not found")
        return quote

    # ---- invoices ---------------------------------------------------------------------------------------
    async def create_invoice(self, actor: uuid.UUID, client_id: uuid.UUID, **fields) -> Invoice:
        await self._client(client_id)
        fields["items"] = clean_items(fields["items"])
        fields["gst_percent"] = _check_gst(fields.get("gst_percent", 0))
        invoice = await self.store.save_invoice(Invoice(id=uuid.uuid4(), client_id=client_id, **fields))
        await self.store.log("invoice", invoice.id, actor, "draft created")
        return invoice

    async def invoice_from_quote(self, actor: uuid.UUID, quote_id: uuid.UUID) -> Invoice:
        quote = await self.get_quote(quote_id)
        if quote.status != QuoteStatus.ACCEPTED:
            raise ConflictException("Only an accepted quotation can be turned into an invoice.")
        return await self.create_invoice(
            actor,
            quote.client_id,
            items=[dict(i) for i in quote.items],
            gst_percent=quote.gst_percent,
            project_id=quote.project_id,
            quote_id=quote.id,
            notes=f"Against quotation {quote.number}.",
        )

    async def update_invoice(self, actor: uuid.UUID, invoice_id: uuid.UUID, **changes) -> Invoice:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status != InvoiceStatus.DRAFT:
            raise ConflictException("Only a draft invoice can be edited.")
        if changes.get("items") is not None:
            changes["items"] = clean_items(changes["items"])
        if changes.get("gst_percent") is not None:
            _check_gst(changes["gst_percent"])
        for name, value in changes.items():
            if value is not None:
                setattr(invoice, name, value)
        await self.store.save_invoice(invoice)
        await self.store.log("invoice", invoice.id, actor, "draft edited")
        return invoice

    async def issue_invoice(self, actor: uuid.UUID, invoice_id: uuid.UUID) -> Invoice:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status != InvoiceStatus.DRAFT:
            raise ConflictException(f"A {invoice.status} invoice cannot be issued.")
        await self.require_profile()
        if totals(invoice.items, invoice.gst_percent).total_paise <= 0:
            raise ValidationException("The total must be more than zero before the invoice is issued.")
        invoice.number = next_number("INV", self._today.year, await self.store.numbers("invoice"))
        invoice.status = InvoiceStatus.ISSUED.value
        invoice.issue_date = invoice.issue_date or self._today
        invoice.due_date = invoice.due_date or invoice.issue_date + timedelta(days=7)
        invoice.issued_at = self._now
        await self.store.save_invoice(invoice)
        await self.store.log("invoice", invoice.id, actor, f"issued as {invoice.number}")
        return invoice

    async def void_invoice(self, actor: uuid.UUID, invoice_id: uuid.UUID) -> Invoice:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status != InvoiceStatus.ISSUED:
            raise ConflictException("Only an issued invoice can be voided.")
        if await self.store.payments(invoice_id):
            raise ConflictException(
                "An invoice with payments recorded cannot be voided. Remove the payments first."
            )
        invoice.status = InvoiceStatus.VOID.value
        await self.store.save_invoice(invoice)
        await self.store.log("invoice", invoice.id, actor, "voided")
        return invoice

    async def delete_invoice(self, actor: uuid.UUID, invoice_id: uuid.UUID) -> None:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status != InvoiceStatus.DRAFT:
            raise ConflictException("Only a draft invoice can be deleted. Issued invoices are voided.")
        await self.store.delete_invoice(invoice_id)
        await self.store.log("invoice", invoice_id, actor, "draft deleted")

    async def record_payment(
        self,
        actor: uuid.UUID,
        invoice_id: uuid.UUID,
        *,
        amount_paise: int,
        paid_on: date,
        method: str,
        reference: str | None,
    ) -> InvoiceView:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status != InvoiceStatus.ISSUED:
            raise ConflictException("Payments can only be recorded against an issued invoice.")
        if method not in PAYMENT_METHODS:
            raise ValidationException("Unknown payment method.")
        if amount_paise <= 0:
            raise ValidationException("The amount must be more than zero.")
        if paid_on > self._today:
            raise ValidationException("The payment date cannot be in the future.")
        view = await self.invoice_view(invoice)
        if amount_paise > view.balance_paise:
            raise ValidationException("That is more than the balance still due on this invoice.")
        payment = await self.store.add_payment(
            Payment(
                id=uuid.uuid4(),
                invoice_id=invoice_id,
                amount_paise=amount_paise,
                paid_on=paid_on,
                method=method,
                reference=(reference or "").strip()[:100] or None,
            )
        )
        await self.store.log(
            "invoice", invoice_id, actor, f"payment of {amount_paise} paise recorded ({payment.method})"
        )
        return await self.invoice_view(invoice)

    async def remove_payment(
        self, actor: uuid.UUID, invoice_id: uuid.UUID, payment_id: uuid.UUID
    ) -> InvoiceView:
        invoice = await self.get_invoice(invoice_id)
        if not await self.store.delete_payment(invoice_id, payment_id):
            raise NotFoundException("Payment not found")
        await self.store.log("invoice", invoice_id, actor, f"payment {payment_id} removed")
        return await self.invoice_view(invoice)

    async def get_invoice(self, invoice_id: uuid.UUID) -> Invoice:
        invoice = await self.store.get_invoice(invoice_id)
        if invoice is None:
            raise NotFoundException("Invoice not found")
        return invoice

    async def invoice_view(self, invoice: Invoice) -> InvoiceView:
        paid = sum(p.amount_paise for p in await self.store.payments(invoice.id))
        return InvoiceView(invoice, paid, totals(invoice.items, invoice.gst_percent).total_paise)

    async def invoice_views(
        self, client_id: uuid.UUID | None = None, *, issued_only: bool = False
    ) -> list[InvoiceView]:
        by_invoice: dict[uuid.UUID, int] = {}
        for p in await self.store.payments():
            by_invoice[p.invoice_id] = by_invoice.get(p.invoice_id, 0) + p.amount_paise
        invoices = await self.store.list_invoices(client_id)
        if issued_only:
            invoices = [i for i in invoices if i.status == InvoiceStatus.ISSUED]
        return [
            InvoiceView(i, by_invoice.get(i.id, 0), totals(i.items, i.gst_percent).total_paise)
            for i in invoices
        ]

    async def overview(self) -> FinanceOverview:
        views = [v for v in await self.invoice_views() if v.invoice.status == InvoiceStatus.ISSUED]
        quotes = await self.store.list_quotes()
        open_quotes = [
            q
            for q in quotes
            if q.status == QuoteStatus.ISSUED and not quote_is_expired(q.valid_until, self._today)
        ]
        return FinanceOverview(
            clients=len(await self.store.list_clients()),
            active_projects=sum(
                1
                for p in await self.store.list_projects()
                if p.status in (ProjectStatus.PLANNED.value, ProjectStatus.IN_PROGRESS.value)
            ),
            quotes_issued=len(open_quotes),
            quotes_accepted=sum(1 for q in quotes if q.status == QuoteStatus.ACCEPTED),
            quote_value_open_paise=sum(totals(q.items, q.gst_percent).total_paise for q in open_quotes),
            invoiced_paise=sum(v.total_paise for v in views),
            received_paise=sum(v.paid_paise for v in views),
            outstanding_paise=sum(v.balance_paise for v in views),
            overdue_paise=sum(
                v.balance_paise for v in views if v.invoice.due_date and v.invoice.due_date < self._today
            ),
        )

    # ---- the client's own view --------------------------------------------------------------------------
    async def client_for_login(self, user_id: uuid.UUID) -> Client:
        client = await self.store.client_for_user(user_id)
        if client is None:
            raise NotFoundException("This login is not linked to a client account.")
        return client

    async def portal_quotes(self, client: Client) -> list[Quote]:
        return [
            q
            for q in await self.store.list_quotes(client.id)
            if q.status in {s.value for s in QUOTE_CLIENT_VISIBLE}
        ]

    async def portal_quote(self, client: Client, quote_id: uuid.UUID) -> Quote:
        quote = await self.store.get_quote(quote_id)
        # another client's document, or a draft, is reported as missing: its existence is not revealed
        if (
            quote is None
            or quote.client_id != client.id
            or quote.status not in {s.value for s in QUOTE_CLIENT_VISIBLE}
        ):
            raise NotFoundException("Quotation not found")
        return quote

    async def portal_invoice(self, client: Client, invoice_id: uuid.UUID) -> InvoiceView:
        invoice = await self.store.get_invoice(invoice_id)
        if invoice is None or invoice.client_id != client.id or invoice.status != InvoiceStatus.ISSUED:
            raise NotFoundException("Invoice not found")
        return await self.invoice_view(invoice)

    async def respond_to_quote(
        self, client: Client, user_id: uuid.UUID, quote_id: uuid.UUID, *, accept: bool
    ) -> Quote:
        quote = await self.portal_quote(client, quote_id)
        target = QuoteStatus.ACCEPTED if accept else QuoteStatus.DECLINED
        if quote.status != QuoteStatus.ISSUED or target not in QUOTE_CLIENT_MOVES:
            raise ConflictException("This quotation has already been answered.")
        if quote_is_expired(quote.valid_until, self._today):
            raise ConflictException("This quotation has expired. Ask for a new one.")
        quote.status = target.value
        quote.decided_at = self._now
        await self.store.save_quote(quote)
        await self.store.log("quote", quote.id, user_id, f"{target.value} by the client")
        return quote


def with_status(quote: Quote, today: date) -> str:
    """The status to show: an issued quotation past its date reads as expired."""
    if quote.status == QuoteStatus.ISSUED and quote_is_expired(quote.valid_until, today):
        return "expired"
    return quote.status
