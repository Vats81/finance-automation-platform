import uuid
from dataclasses import asdict, fields
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services_crm.application.ports import (
    ILeadStore,
    IOfferingStore,
    Lead,
    LeadEvent,
    ServiceOffering,
)
from app.services_crm.infrastructure.models import (
    ServiceLeadEventModel,
    ServiceLeadModel,
    ServiceOfferingModel,
)

_LEAD_FIELDS = tuple(f.name for f in fields(Lead))
_SERVER_SET = frozenset({"id", "created_at", "updated_at"})


def _to_lead(model: ServiceLeadModel) -> Lead:
    return Lead(**{name: getattr(model, name) for name in _LEAD_FIELDS})


def _to_offering(model: ServiceOfferingModel) -> ServiceOffering:
    return ServiceOffering(
        slug=model.slug,
        name=model.name,
        starting_price_inr=model.starting_price_inr,
        timeline=model.timeline,
        is_published=model.is_published,
        position=model.position,
    )


class SqlAlchemyLeadStore(ILeadStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, lead: Lead) -> Lead:
        values = {k: v for k, v in asdict(lead).items() if k not in ("created_at", "updated_at")}
        model = ServiceLeadModel(**values)
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return _to_lead(model)

    async def get(self, lead_id: uuid.UUID) -> Lead | None:
        model = await self._session.get(ServiceLeadModel, lead_id)
        return _to_lead(model) if model else None

    async def save(self, lead: Lead, *, event: str, actor_user_id: uuid.UUID | None) -> Lead:
        model = await self._session.get(ServiceLeadModel, lead.id)
        assert model is not None  # the caller has just read it
        for name, value in asdict(lead).items():
            if name not in _SERVER_SET:
                setattr(model, name, value)
        self._session.add(
            ServiceLeadEventModel(lead_id=lead.id, actor_user_id=actor_user_id, detail=event[:500])
        )
        await self._session.commit()
        await self._session.refresh(model)
        return _to_lead(model)

    async def delete(self, lead_id: uuid.UUID) -> bool:
        await self._session.execute(
            delete(ServiceLeadEventModel).where(ServiceLeadEventModel.lead_id == lead_id)
        )
        result = await self._session.execute(delete(ServiceLeadModel).where(ServiceLeadModel.id == lead_id))
        await self._session.commit()
        return bool(result.rowcount)  # type: ignore[attr-defined]

    async def list_all(self, *, limit: int) -> list[Lead]:
        result = await self._session.execute(
            select(ServiceLeadModel).order_by(ServiceLeadModel.created_at.desc()).limit(limit)
        )
        return [_to_lead(m) for m in result.scalars().all()]

    async def events(self, lead_id: uuid.UUID) -> list[LeadEvent]:
        result = await self._session.execute(
            select(ServiceLeadEventModel)
            .where(ServiceLeadEventModel.lead_id == lead_id)
            .order_by(ServiceLeadEventModel.created_at.desc())
        )
        return [
            LeadEvent(
                id=m.id,
                lead_id=m.lead_id,
                actor_user_id=m.actor_user_id,
                detail=m.detail,
                created_at=m.created_at,
            )
            for m in result.scalars().all()
        ]

    async def has_recent_from(self, email: str, *, since: datetime) -> bool:
        result = await self._session.execute(
            select(ServiceLeadModel.id)
            .where(ServiceLeadModel.email == email, ServiceLeadModel.created_at >= since)
            .limit(1)
        )
        return result.first() is not None


class SqlAlchemyOfferingStore(IOfferingStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_all(self) -> list[ServiceOffering]:
        result = await self._session.execute(
            select(ServiceOfferingModel).order_by(ServiceOfferingModel.position)
        )
        return [_to_offering(m) for m in result.scalars().all()]

    async def update(
        self, slug: str, *, starting_price_inr: int, timeline: str, is_published: bool
    ) -> ServiceOffering | None:
        model = await self._session.get(ServiceOfferingModel, slug)
        if model is None:
            return None
        model.starting_price_inr = starting_price_inr
        model.timeline = timeline
        model.is_published = is_published
        await self._session.commit()
        return _to_offering(model)
