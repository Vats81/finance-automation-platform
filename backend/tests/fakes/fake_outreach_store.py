import copy
import uuid

from app.outreach.application.ports import AgentSettings, IOutreachStore, Prospect


class FakeOutreachStore(IOutreachStore):
    """Hands out copies, like a real store, so a change only sticks when it is saved."""

    def __init__(self) -> None:
        self.settings = AgentSettings()
        self.rows: dict[uuid.UUID, Prospect] = {}

    async def get_settings(self, *, lock: bool = False) -> AgentSettings:
        return copy.deepcopy(self.settings)

    async def save_settings(self, settings: AgentSettings) -> None:
        self.settings = copy.deepcopy(settings)

    async def list_all(self) -> list[Prospect]:
        return sorted((copy.copy(p) for p in self.rows.values()), key=lambda p: p.position)

    async def get(self, prospect_id: uuid.UUID) -> Prospect | None:
        return copy.copy(self.rows.get(prospect_id))

    async def find_by_token(self, token: str) -> Prospect | None:
        return next((copy.copy(p) for p in self.rows.values() if p.unsubscribe_token == token), None)

    async def add(self, prospects: list[Prospect]) -> None:
        self.rows.update({p.id: copy.copy(p) for p in prospects})

    async def save(self, prospect: Prospect) -> None:
        self.rows[prospect.id] = copy.copy(prospect)

    async def delete(self, prospect_id: uuid.UUID) -> None:
        self.rows.pop(prospect_id, None)

    async def commit(self) -> None:
        pass
