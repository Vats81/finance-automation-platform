import uuid
from dataclasses import asdict, fields
from typing import Any, TypeVar

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity.infrastructure.models import UserModel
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
from app.services_delivery.infrastructure.models import (
    ServiceBusinessProfileModel,
    ServiceClientModel,
    ServiceClientUserModel,
    ServiceEventModel,
    ServiceInvoiceModel,
    ServicePaymentModel,
    ServiceProjectModel,
    ServiceQuoteModel,
)

T = TypeVar("T")
_SERVER_SET = frozenset({"created_at"})


def _to(cls: type[T], model: Any) -> T:
    return cls(**{f.name: getattr(model, f.name) for f in fields(cls)})  # type: ignore[arg-type]


def _values(entity: Any) -> dict[str, Any]:
    return {k: v for k, v in asdict(entity).items() if k not in _SERVER_SET}


class SqlAlchemyDeliveryStore(IDeliveryStore):
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def _upsert(self, model_cls: Any, entity_cls: type[T], entity: Any, key: Any) -> T:
        model = await self._s.get(model_cls, key)
        if model is None:
            model = model_cls(**_values(entity))
            self._s.add(model)
        else:
            for name, value in _values(entity).items():
                setattr(model, name, value)
        await self._s.commit()
        await self._s.refresh(model)
        return _to(entity_cls, model)

    async def _all(self, model_cls: Any, entity_cls: type[T], *where: Any) -> list[T]:
        result = await self._s.execute(select(model_cls).where(*where).order_by(model_cls.created_at.desc()))
        return [_to(entity_cls, m) for m in result.scalars().all()]

    async def _one(self, model_cls: Any, entity_cls: type[T], key: uuid.UUID) -> T | None:
        model = await self._s.get(model_cls, key)
        return _to(entity_cls, model) if model else None

    # business details
    async def get_profile(self) -> BusinessProfile:
        model = await self._s.get(ServiceBusinessProfileModel, 1)
        return _to(BusinessProfile, model) if model else BusinessProfile()

    async def save_profile(self, profile: BusinessProfile) -> None:
        model = await self._s.get(ServiceBusinessProfileModel, 1)
        if model is None:
            model = ServiceBusinessProfileModel(id=1)
            self._s.add(model)
        for name, value in asdict(profile).items():
            setattr(model, name, value)
        await self._s.commit()

    # clients
    async def save_client(self, client: Client) -> Client:
        return await self._upsert(ServiceClientModel, Client, client, client.id)

    async def get_client(self, client_id: uuid.UUID) -> Client | None:
        return await self._one(ServiceClientModel, Client, client_id)

    async def list_clients(self) -> list[Client]:
        return await self._all(ServiceClientModel, Client)

    async def client_for_lead(self, lead_id: uuid.UUID) -> Client | None:
        result = await self._s.execute(
            select(ServiceClientModel).where(ServiceClientModel.lead_id == lead_id)
        )
        model = result.scalars().first()
        return _to(Client, model) if model else None

    async def client_for_user(self, user_id: uuid.UUID) -> Client | None:
        link = await self._s.get(ServiceClientUserModel, user_id)
        return await self.get_client(link.client_id) if link else None

    async def portal_users(self, client_id: uuid.UUID) -> list[ClientUser]:
        result = await self._s.execute(
            select(UserModel.id, UserModel.email, UserModel.display_name)
            .join(ServiceClientUserModel, ServiceClientUserModel.user_id == UserModel.id)
            .where(ServiceClientUserModel.client_id == client_id)
            .order_by(UserModel.email)
        )
        return [
            ClientUser(user_id=r.id, email=r.email, display_name=r.display_name or "") for r in result.all()
        ]

    async def link_user(self, client_id: uuid.UUID, user_id: uuid.UUID) -> None:
        link = await self._s.get(ServiceClientUserModel, user_id)
        if link is None:
            self._s.add(ServiceClientUserModel(user_id=user_id, client_id=client_id))
        else:
            link.client_id = client_id
        await self._s.commit()

    async def unlink_user(self, client_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        result = await self._s.execute(
            delete(ServiceClientUserModel).where(
                ServiceClientUserModel.user_id == user_id, ServiceClientUserModel.client_id == client_id
            )
        )
        await self._s.commit()
        return bool(result.rowcount)  # type: ignore[attr-defined]

    # projects
    async def save_project(self, project: Project) -> Project:
        return await self._upsert(ServiceProjectModel, Project, project, project.id)

    async def get_project(self, project_id: uuid.UUID) -> Project | None:
        return await self._one(ServiceProjectModel, Project, project_id)

    async def list_projects(self, client_id: uuid.UUID | None = None) -> list[Project]:
        where = [ServiceProjectModel.client_id == client_id] if client_id else []
        return await self._all(ServiceProjectModel, Project, *where)

    # quotations
    async def save_quote(self, quote: Quote) -> Quote:
        return await self._upsert(ServiceQuoteModel, Quote, quote, quote.id)

    async def get_quote(self, quote_id: uuid.UUID) -> Quote | None:
        return await self._one(ServiceQuoteModel, Quote, quote_id)

    async def list_quotes(self, client_id: uuid.UUID | None = None) -> list[Quote]:
        where = [ServiceQuoteModel.client_id == client_id] if client_id else []
        return await self._all(ServiceQuoteModel, Quote, *where)

    async def delete_quote(self, quote_id: uuid.UUID) -> bool:
        result = await self._s.execute(delete(ServiceQuoteModel).where(ServiceQuoteModel.id == quote_id))
        await self._s.commit()
        return bool(result.rowcount)  # type: ignore[attr-defined]

    # invoices and payments
    async def save_invoice(self, invoice: Invoice) -> Invoice:
        return await self._upsert(ServiceInvoiceModel, Invoice, invoice, invoice.id)

    async def get_invoice(self, invoice_id: uuid.UUID) -> Invoice | None:
        return await self._one(ServiceInvoiceModel, Invoice, invoice_id)

    async def list_invoices(self, client_id: uuid.UUID | None = None) -> list[Invoice]:
        where = [ServiceInvoiceModel.client_id == client_id] if client_id else []
        return await self._all(ServiceInvoiceModel, Invoice, *where)

    async def delete_invoice(self, invoice_id: uuid.UUID) -> bool:
        result = await self._s.execute(
            delete(ServiceInvoiceModel).where(ServiceInvoiceModel.id == invoice_id)
        )
        await self._s.commit()
        return bool(result.rowcount)  # type: ignore[attr-defined]

    async def add_payment(self, payment: Payment) -> Payment:
        return await self._upsert(ServicePaymentModel, Payment, payment, payment.id)

    async def delete_payment(self, invoice_id: uuid.UUID, payment_id: uuid.UUID) -> bool:
        result = await self._s.execute(
            delete(ServicePaymentModel).where(
                ServicePaymentModel.id == payment_id, ServicePaymentModel.invoice_id == invoice_id
            )
        )
        await self._s.commit()
        return bool(result.rowcount)  # type: ignore[attr-defined]

    async def payments(self, invoice_id: uuid.UUID | None = None) -> list[Payment]:
        where = [ServicePaymentModel.invoice_id == invoice_id] if invoice_id else []
        result = await self._s.execute(
            select(ServicePaymentModel)
            .where(*where)
            .order_by(ServicePaymentModel.paid_on, ServicePaymentModel.created_at)
        )
        return [_to(Payment, m) for m in result.scalars().all()]

    async def numbers(self, kind: str) -> list[str]:
        column = ServiceQuoteModel.number if kind == "quote" else ServiceInvoiceModel.number
        result = await self._s.execute(select(column).where(column.is_not(None)))
        return [n for (n,) in result.all()]

    # audit trail
    async def log(
        self, entity: str, entity_id: uuid.UUID, actor_user_id: uuid.UUID | None, detail: str
    ) -> None:
        self._s.add(
            ServiceEventModel(
                entity=entity, entity_id=entity_id, actor_user_id=actor_user_id, detail=detail[:500]
            )
        )
        await self._s.commit()

    async def events(self, entity: str, entity_id: uuid.UUID) -> list[Event]:
        result = await self._s.execute(
            select(ServiceEventModel)
            .where(ServiceEventModel.entity == entity, ServiceEventModel.entity_id == entity_id)
            .order_by(ServiceEventModel.created_at.desc())
        )
        return [
            Event(m.entity, m.entity_id, m.actor_user_id, m.detail, m.created_at)
            for m in result.scalars().all()
        ]
