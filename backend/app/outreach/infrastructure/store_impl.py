import uuid
from dataclasses import asdict, fields
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.outreach.application.ports import AgentSettings, IOutreachStore, Prospect
from app.outreach.infrastructure.models import OutreachProspectModel, OutreachSettingsModel

_PROSPECT_FIELDS = tuple(f.name for f in fields(Prospect))
_SETTINGS_FIELDS = tuple(f.name for f in fields(AgentSettings))


def _aware(value: object) -> object:
    # SQLite drops the time zone; everything is stored as UTC.
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _to_prospect(model: OutreachProspectModel) -> Prospect:
    return Prospect(**{name: _aware(getattr(model, name)) for name in _PROSPECT_FIELDS})  # type: ignore[arg-type]


class SqlAlchemyOutreachStore(IOutreachStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _settings_row(self, *, lock: bool = False) -> OutreachSettingsModel:
        query = select(OutreachSettingsModel).where(OutreachSettingsModel.id == 1)
        if lock:
            query = query.with_for_update()
        row = (await self._session.execute(query)).scalar_one_or_none()
        if row is None:
            row = OutreachSettingsModel(id=1, **asdict(AgentSettings()))
            self._session.add(row)
            await self._session.flush()
        return row

    async def get_settings(self, *, lock: bool = False) -> AgentSettings:
        row = await self._settings_row(lock=lock)
        return AgentSettings(**{name: getattr(row, name) for name in _SETTINGS_FIELDS})

    async def save_settings(self, settings: AgentSettings) -> None:
        row = await self._settings_row()
        for name, value in asdict(settings).items():
            setattr(row, name, value)

    async def list_all(self) -> list[Prospect]:
        query = select(OutreachProspectModel).order_by(OutreachProspectModel.position)
        return [_to_prospect(row) for row in (await self._session.execute(query)).scalars()]

    async def get(self, prospect_id: uuid.UUID) -> Prospect | None:
        row = await self._session.get(OutreachProspectModel, prospect_id)
        return _to_prospect(row) if row else None

    async def find_by_token(self, token: str) -> Prospect | None:
        query = select(OutreachProspectModel).where(OutreachProspectModel.unsubscribe_token == token)
        row = (await self._session.execute(query)).scalar_one_or_none()
        return _to_prospect(row) if row else None

    async def add(self, prospects: list[Prospect]) -> None:
        self._session.add_all(OutreachProspectModel(**asdict(p)) for p in prospects)
        await self._session.flush()

    async def save(self, prospect: Prospect) -> None:
        row = await self._session.get(OutreachProspectModel, prospect.id)
        if row is not None:
            for name, value in asdict(prospect).items():
                setattr(row, name, value)

    async def delete(self, prospect_id: uuid.UUID) -> None:
        await self._session.execute(
            delete(OutreachProspectModel).where(OutreachProspectModel.id == prospect_id)
        )

    async def commit(self) -> None:
        await self._session.commit()
