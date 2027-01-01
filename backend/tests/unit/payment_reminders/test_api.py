"""The reminder screen's API on the real reminder tables (in-memory SQLite)."""

import asyncio
import uuid
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.rate_limit import limiter
from app.bootstrap.app_factory import create_app
from app.bootstrap.container import get_email_sender, get_uow
from app.business.application.commands.register_business import (
    RegisterBusinessCommand,
    RegisterBusinessUseCase,
)
from app.customers.domain.entities import Customer
from app.customers.domain.value_objects import CustomerEmailAddress
from app.identity.api.dependencies import get_current_local_user
from app.identity.domain.entities import User
from app.identity.domain.value_objects import EmailAddress
from app.payment_reminders.api.routes import get_now, get_reminder_store
from app.payment_reminders.infrastructure.models import (
    PaymentReminderModel,
    PaymentReminderSettingsModel,
)
from app.payment_reminders.infrastructure.store import SqlAlchemyReminderStore
from app.sales.application.commands.create_sale import (
    CreateSaleCommand,
    CreateSaleLineItemInput,
    CreateSaleUseCase,
)
from app.shared.infrastructure.db.base import Base
from tests.fakes.fake_ports import FakeEmailSender, FakePasswordHasher
from tests.fakes.fake_unit_of_work import FakeUnitOfWork

NOW = datetime(2027, 3, 31, 6, 0, tzinfo=timezone.utc)


class _Async:
    """The few async session calls the store makes, over an ordinary SQLite session."""

    def __init__(self, session: Session) -> None:
        self._s = session

    async def get(self, *a: Any) -> Any:
        return self._s.get(*a)

    async def execute(self, *a: Any) -> Any:
        return self._s.execute(*a)

    def add(self, item: Any) -> None:
        self._s.add(item)

    def add_all(self, items: Any) -> None:
        self._s.add_all(items)

    async def flush(self) -> None:
        self._s.flush()

    async def commit(self) -> None:
        self._s.commit()

    async def rollback(self) -> None:
        self._s.rollback()


class Shop:
    def __init__(self) -> None:
        self.uow = FakeUnitOfWork()
        self.mail = FakeEmailSender()
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(
            engine, tables=[PaymentReminderModel.__table__, PaymentReminderSettingsModel.__table__]
        )
        self.db = Session(engine, autoflush=False)
        self.store = SqlAlchemyReminderStore(_Async(self.db))  # type: ignore[arg-type]
        self.owner = User.register(
            email=EmailAddress("owner@example.com"),
            display_name="Owner",
            password_hash=FakePasswordHasher().hash("pw"),
            verification_token="tok",
            verification_expires_at=NOW + timedelta(hours=1),
        )
        self.uow.users.add(self.owner)
        business = asyncio.run(
            RegisterBusinessUseCase(self.uow).execute(
                RegisterBusinessCommand(owner_user_id=self.owner.id, name="Gupta Stores")
            )
        )
        self.business = business.id

    def customer(self, name: str, email: str | None) -> uuid.UUID:
        customer = Customer.create(
            business_id=self.business,
            name=name,
            email=CustomerEmailAddress(email) if email else None,
        )
        self.uow.customers.add(customer)
        return customer.id

    def sale(self, customer_id: uuid.UUID, number: str, on: date, amount: str = "500") -> None:
        asyncio.run(
            CreateSaleUseCase(self.uow).execute(
                CreateSaleCommand(
                    business_id=self.business,
                    invoice_number=number,
                    invoice_date=on,
                    customer_id=customer_id,
                    line_items=[
                        CreateSaleLineItemInput(
                            line_number=1,
                            description="Goods",
                            quantity=Decimal("1"),
                            unit_price=Decimal(amount),
                        )
                    ],
                )
            )
        )


@pytest.fixture
def shop() -> Iterator[tuple[Shop, TestClient]]:
    limiter.enabled = False
    s = Shop()
    app = create_app()

    async def fake_user(request: Request) -> User:
        return s.owner

    async def record(event: object) -> None:
        pass

    app.dependency_overrides[get_current_local_user] = fake_user
    app.dependency_overrides[get_uow] = lambda: s.uow
    app.dependency_overrides[get_reminder_store] = lambda: s.store
    app.dependency_overrides[get_email_sender] = lambda: s.mail
    app.dependency_overrides[get_now] = lambda: NOW
    app.state.audit_recorder = record
    yield s, TestClient(app, raise_server_exceptions=False)
    limiter.enabled = True


def _url(s: Shop, tail: str = "") -> str:
    return f"/api/v1/businesses/{s.business}/reminders{tail}"


def _send(client: TestClient, s: Shop, customer: uuid.UUID, channel: str = "email") -> int:
    body = {"customer_id": str(customer), "channel": channel}
    return client.post(_url(s, "/send"), json=body).status_code


def test_a_late_bill_is_listed_and_nothing_is_sent_until_asked(shop: tuple[Shop, TestClient]) -> None:
    s, client = shop
    asha = s.customer("Asha", "asha@example.com")
    s.sale(asha, "INV-1", date(2027, 3, 1))

    queue = client.get(_url(s)).json()
    assert [r["name"] for r in queue["ready"]] == ["Asha"]
    assert queue["ready"][0]["total"] == 500.0 and queue["credit_days"] == 15
    assert s.mail.sent == []


def test_sending_emails_once_and_then_the_customer_drops_off_the_list(shop: tuple[Shop, TestClient]) -> None:
    s, client = shop
    asha = s.customer("Asha", "asha@example.com")
    s.sale(asha, "INV-1", date(2027, 3, 1))

    assert _send(client, s, asha) == 204
    assert _send(client, s, asha) == 409
    assert len(s.mail.sent) == 1
    assert client.get(_url(s)).json()["already_reminded"] == 1


def test_a_failed_email_records_nothing(shop: tuple[Shop, TestClient]) -> None:
    s, client = shop
    asha = s.customer("Asha", "asha@example.com")
    s.sale(asha, "INV-1", date(2027, 3, 1))

    async def broken(**kwargs: object) -> None:
        raise RuntimeError("provider down")

    s.mail.send = broken  # type: ignore[method-assign]
    assert _send(client, s, asha) == 502
    assert len(client.get(_url(s)).json()["ready"]) == 1


def test_no_email_address_means_whatsapp_only(shop: tuple[Shop, TestClient]) -> None:
    s, client = shop
    ravi = s.customer("Ravi", None)
    s.sale(ravi, "INV-1", date(2027, 3, 1))

    assert _send(client, s, ravi) == 422
    assert _send(client, s, ravi, "whatsapp") == 204
    assert s.mail.sent == []
    assert client.get(_url(s)).json()["ready"] == []


def test_the_reminder_days_can_be_changed(shop: tuple[Shop, TestClient]) -> None:
    s, client = shop
    asha = s.customer("Asha", "asha@example.com")
    s.sale(asha, "INV-1", date(2027, 3, 1))

    saved = client.put(_url(s, "/settings"), json={"credit_days": 30, "stage_days": [10, 5, 10]})
    assert saved.status_code == 204
    queue = client.get(_url(s)).json()
    assert (queue["credit_days"], queue["stage_days"], queue["ready"]) == (30, [5, 10], [])
    assert client.put(_url(s, "/settings"), json={"credit_days": 0, "stage_days": [0]}).status_code == 422
