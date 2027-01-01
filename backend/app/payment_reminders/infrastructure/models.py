import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.business.infrastructure import models as _businesses  # noqa: F401 - the foreign keys point at it
from app.shared.infrastructure.db.base import Base


class PaymentReminderModel(Base):
    """One bill reminded at one stage. The unique key stops two clicks sending the same reminder twice."""

    __tablename__ = "payment_reminders"
    __table_args__ = (UniqueConstraint("business_id", "sale_id", "stage", name="uq_payment_reminder_stage"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sale_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    stage: Mapped[int] = mapped_column(Integer, nullable=False)
    channel: Mapped[str] = mapped_column(String(10), nullable=False)
    sent_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PaymentReminderSettingsModel(Base):
    __tablename__ = "payment_reminder_settings"

    business_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("businesses.id", ondelete="CASCADE"), primary_key=True
    )
    credit_days: Mapped[int] = mapped_column(Integer, nullable=False)
    stage_days: Mapped[str] = mapped_column(String(60), nullable=False)  # "3,7,15"
