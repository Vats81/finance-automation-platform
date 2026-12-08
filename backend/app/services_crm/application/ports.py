import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class ServiceOffering:
    slug: str
    name: str
    starting_price_inr: int
    timeline: str
    is_published: bool
    position: int


@dataclass
class Lead:
    id: uuid.UUID
    name: str
    company: str
    email: str
    phone: str | None
    industry: str
    company_size: str | None
    challenges: str | None
    existing_tools: str | None
    services: list[str]
    budget: str | None
    timeline: str | None
    preferred_date: date | None
    preferred_slot: str | None
    source: str | None
    status: str
    score: int
    score_reasons: list[str] = field(default_factory=list)
    notes: str | None = None
    follow_up_on: date | None = None
    estimated_value_inr: int | None = None
    won_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class LeadEvent:
    id: uuid.UUID
    lead_id: uuid.UUID
    actor_user_id: uuid.UUID | None
    detail: str
    created_at: datetime


class ILeadStore(ABC):
    @abstractmethod
    async def add(self, lead: Lead) -> Lead: ...

    @abstractmethod
    async def get(self, lead_id: uuid.UUID) -> Lead | None: ...

    @abstractmethod
    async def save(self, lead: Lead, *, event: str, actor_user_id: uuid.UUID | None) -> Lead: ...

    @abstractmethod
    async def delete(self, lead_id: uuid.UUID) -> bool: ...

    @abstractmethod
    async def list_all(self, *, limit: int) -> list[Lead]: ...

    @abstractmethod
    async def events(self, lead_id: uuid.UUID) -> list[LeadEvent]: ...

    @abstractmethod
    async def has_recent_from(self, email: str, *, since: datetime) -> bool: ...


class IOfferingStore(ABC):
    @abstractmethod
    async def list_all(self) -> list[ServiceOffering]: ...

    @abstractmethod
    async def update(
        self, slug: str, *, starting_price_inr: int, timeline: str, is_published: bool
    ) -> ServiceOffering | None: ...
