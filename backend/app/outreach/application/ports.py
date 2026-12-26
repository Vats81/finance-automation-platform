import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Prospect:
    email: str
    name: str
    segment: str
    unsubscribe_token: str
    context: str = ""
    status: str = "new"
    subject: str | None = None
    first_claimed_at: datetime | None = None
    first_sent_at: datetime | None = None
    follow_up_claimed_at: datetime | None = None
    follow_up_sent_at: datetime | None = None
    replied_at: datetime | None = None
    last_error: str | None = None
    position: int = 0
    id: uuid.UUID = field(default_factory=uuid.uuid4)


@dataclass
class AgentSettings:
    enabled: bool = False
    daily_limit: int = 8
    follow_up_days: int = 0  # 0 = no follow-up
    use_ai: bool = False
    sender_name: str = "Finverlo"
    templates: dict[str, dict[str, str]] = field(default_factory=dict)  # only what the owner changed


class IOutreachStore(ABC):
    @abstractmethod
    async def get_settings(self, *, lock: bool = False) -> AgentSettings:
        """`lock` holds the settings row until commit, so two runs can't claim the same people."""

    @abstractmethod
    async def save_settings(self, settings: AgentSettings) -> None: ...

    @abstractmethod
    async def list_all(self) -> list[Prospect]:
        """In the order they were imported."""

    @abstractmethod
    async def get(self, prospect_id: uuid.UUID) -> Prospect | None: ...

    @abstractmethod
    async def find_by_token(self, token: str) -> Prospect | None: ...

    @abstractmethod
    async def add(self, prospects: list[Prospect]) -> None: ...

    @abstractmethod
    async def save(self, prospect: Prospect) -> None: ...

    @abstractmethod
    async def delete(self, prospect_id: uuid.UUID) -> None: ...

    @abstractmethod
    async def commit(self) -> None: ...
