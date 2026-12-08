import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.infrastructure.db.base import Base


class ServiceOfferingModel(Base):
    """What the owner can change about a service without a code change. Page text lives in the frontend."""

    __tablename__ = "service_offerings"

    slug: Mapped[str] = mapped_column(String(60), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    starting_price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    timeline: Mapped[str] = mapped_column(String(60), nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ServiceLeadModel(Base):
    __tablename__ = "service_leads"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)  # stored lowercased
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    industry: Mapped[str] = mapped_column(String(30), nullable=False)
    company_size: Mapped[str | None] = mapped_column(String(10), nullable=True)
    challenges: Mapped[str | None] = mapped_column(String(3000), nullable=True)
    existing_tools: Mapped[str | None] = mapped_column(String(500), nullable=True)
    services: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    budget: Mapped[str | None] = mapped_column(String(20), nullable=True)
    timeline: Mapped[str | None] = mapped_column(String(20), nullable=True)
    preferred_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    preferred_slot: Mapped[str | None] = mapped_column(String(20), nullable=True)
    source: Mapped[str | None] = mapped_column(String(60), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="new", index=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    notes: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    follow_up_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    estimated_value_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    won_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # when the visitor ticked the consent box; the form cannot be sent without it
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ServiceLeadEventModel(Base):
    """Who changed what on a lead, and when. Removed with the lead, so deleting a lead removes it all."""

    __tablename__ = "service_lead_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("service_leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    detail: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
