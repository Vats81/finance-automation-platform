import uuid
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.payment_reminders.domain.rules import ReminderSettings, SentReminder
from app.payment_reminders.infrastructure.models import (
    PaymentReminderModel,
    PaymentReminderSettingsModel,
)


class IReminderStore(ABC):
    @abstractmethod
    async def settings(self, business_id: uuid.UUID) -> ReminderSettings: ...

    @abstractmethod
    async def save_settings(self, business_id: uuid.UUID, settings: ReminderSettings) -> None: ...

    @abstractmethod
    async def history(self, business_id: uuid.UUID) -> list[SentReminder]: ...

    @abstractmethod
    async def claim(self, reminders: Sequence[SentReminder]) -> bool:
        """Records them, not yet committed. False if one was already recorded."""

    @abstractmethod
    async def commit(self) -> None: ...

    @abstractmethod
    async def rollback(self) -> None: ...


class SqlAlchemyReminderStore(IReminderStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def settings(self, business_id: uuid.UUID) -> ReminderSettings:
        row = await self._session.get(PaymentReminderSettingsModel, business_id)
        if row is None:
            return ReminderSettings()
        return ReminderSettings(row.credit_days, tuple(int(d) for d in row.stage_days.split(",")))

    async def save_settings(self, business_id: uuid.UUID, settings: ReminderSettings) -> None:
        row = await self._session.get(PaymentReminderSettingsModel, business_id)
        if row is None:
            row = PaymentReminderSettingsModel(business_id=business_id)
            self._session.add(row)
        row.credit_days = settings.credit_days
        row.stage_days = ",".join(str(d) for d in settings.stage_days)
        await self._session.commit()

    async def history(self, business_id: uuid.UUID) -> list[SentReminder]:
        query = select(PaymentReminderModel).where(PaymentReminderModel.business_id == business_id)
        return [
            SentReminder(m.business_id, m.sale_id, m.customer_id, m.stage, m.channel, m.sent_by, m.sent_at)
            for m in (await self._session.execute(query)).scalars()
        ]

    async def claim(self, reminders: Sequence[SentReminder]) -> bool:
        self._session.add_all(PaymentReminderModel(**asdict(r)) for r in reminders)
        try:
            await self._session.flush()
        except IntegrityError:
            await self._session.rollback()
            return False
        return True

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
