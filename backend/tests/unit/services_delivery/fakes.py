"""In-memory stand-ins for the delivery store and the user lookup."""

import uuid
from dataclasses import replace
from datetime import datetime, timezone

from app.services_delivery.application.ports import (
    BusinessProfile,
    Client,
    ClientUser,
    Event,
    IDeliveryStore,
    Invoice,
    Payment,
    Project,
    Quote,
)

NOW = datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)


class FakeStore(IDeliveryStore):
    def __init__(self) -> None:
        self.profile = BusinessProfile()
        self.clients: dict[uuid.UUID, Client] = {}
        self.links: dict[uuid.UUID, uuid.UUID] = {}  # user -> client
        self.user_emails: dict[uuid.UUID, str] = {}
        self.projects: dict[uuid.UUID, Project] = {}
        self.quotes: dict[uuid.UUID, Quote] = {}
        self.invoices: dict[uuid.UUID, Invoice] = {}
        self.pays: dict[uuid.UUID, Payment] = {}
        self.log_rows: list[Event] = []

    async def get_profile(self):
        return replace(self.profile)

    async def save_profile(self, profile):
        self.profile = replace(profile)

    async def save_client(self, client):
        self.clients[client.id] = replace(client, created_at=NOW)
        return replace(self.clients[client.id])

    async def get_client(self, client_id):
        c = self.clients.get(client_id)
        return replace(c) if c else None

    async def list_clients(self):
        return [replace(c) for c in self.clients.values()]

    async def client_for_lead(self, lead_id):
        return next((replace(c) for c in self.clients.values() if c.lead_id == lead_id), None)

    async def client_for_user(self, user_id):
        client_id = self.links.get(user_id)
        return await self.get_client(client_id) if client_id else None

    async def portal_users(self, client_id):
        return [ClientUser(u, self.user_emails.get(u, "")) for u, c in self.links.items() if c == client_id]

    async def link_user(self, client_id, user_id):
        self.links[user_id] = client_id

    async def unlink_user(self, client_id, user_id):
        if self.links.get(user_id) == client_id:
            del self.links[user_id]
            return True
        return False

    async def save_project(self, project):
        self.projects[project.id] = replace(project)
        return replace(project)

    async def get_project(self, project_id):
        p = self.projects.get(project_id)
        return replace(p) if p else None

    async def list_projects(self, client_id=None):
        return [replace(p) for p in self.projects.values() if client_id in (None, p.client_id)]

    async def save_quote(self, quote):
        self.quotes[quote.id] = replace(quote, items=[dict(i) for i in quote.items])
        return replace(self.quotes[quote.id])

    async def get_quote(self, quote_id):
        q = self.quotes.get(quote_id)
        return replace(q, items=[dict(i) for i in q.items]) if q else None

    async def list_quotes(self, client_id=None):
        return [replace(q) for q in self.quotes.values() if client_id in (None, q.client_id)]

    async def delete_quote(self, quote_id):
        return self.quotes.pop(quote_id, None) is not None

    async def save_invoice(self, invoice):
        self.invoices[invoice.id] = replace(invoice, items=[dict(i) for i in invoice.items])
        return replace(self.invoices[invoice.id])

    async def get_invoice(self, invoice_id):
        i = self.invoices.get(invoice_id)
        return replace(i, items=[dict(x) for x in i.items]) if i else None

    async def list_invoices(self, client_id=None):
        return [replace(i) for i in self.invoices.values() if client_id in (None, i.client_id)]

    async def delete_invoice(self, invoice_id):
        return self.invoices.pop(invoice_id, None) is not None

    async def add_payment(self, payment):
        self.pays[payment.id] = replace(payment)
        return replace(payment)

    async def delete_payment(self, invoice_id, payment_id):
        p = self.pays.get(payment_id)
        if p and p.invoice_id == invoice_id:
            del self.pays[payment_id]
            return True
        return False

    async def payments(self, invoice_id=None):
        return [replace(p) for p in self.pays.values() if invoice_id in (None, p.invoice_id)]

    async def numbers(self, kind):
        rows = self.quotes.values() if kind == "quote" else self.invoices.values()
        return [r.number for r in rows if r.number]

    async def log(self, entity, entity_id, actor_user_id, detail):
        self.log_rows.append(Event(entity, entity_id, actor_user_id, detail, NOW))

    async def events(self, entity, entity_id):
        return [e for e in self.log_rows if e.entity == entity and e.entity_id == entity_id]


class FakeUsers:
    def __init__(self, store: FakeStore) -> None:
        self._store = store
        self.by_email: dict[str, uuid.UUID] = {}

    def register(self, email: str) -> uuid.UUID:
        user_id = uuid.uuid4()
        self.by_email[email] = user_id
        self._store.user_emails[user_id] = email
        return user_id

    async def get_by_email(self, email):
        user_id = self.by_email.get(email)
        return type("U", (), {"id": user_id, "email": email})() if user_id else None
