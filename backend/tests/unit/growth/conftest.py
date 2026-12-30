"""The Growth Center's database behaviour, run on an in-memory SQLite database.

The app uses an async Postgres session. These tests put the same calls on top of an ordinary SQLite
session, so the whole workflow runs anywhere, including CI, with no database server. Autoflush is off,
as it is in the app.

Set TEST_DATABASE_URL (postgresql+asyncpg://...) to run the same tests on a real Postgres, which is
stricter about text lengths, types and queries. Each test gets its own schema there and drops it.
"""

import os
import uuid
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

import pytest
from sqlalchemy import DateTime, create_engine, event, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool, StaticPool
from sqlalchemy.types import TypeDecorator

from app.growth import models  # noqa: F401
from app.services_crm.infrastructure.models import ServiceOfferingModel
from app.services_delivery.infrastructure import models as delivery_models  # noqa: F401
from app.shared.infrastructure.db.base import Base


class _Utc(TypeDecorator):
    """SQLite forgets time zones; Postgres does not."""

    impl = DateTime
    cache_ok = True

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        return value.replace(tzinfo=timezone.utc) if value else None

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value and value.tzinfo else value


class AsyncShim:
    def __init__(self, session: Session) -> None:
        self.session = session

    async def __aenter__(self) -> "AsyncShim":
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.session.close()

    async def execute(self, *a: Any, **k: Any) -> Any:
        return self.session.execute(*a, **k)

    async def scalar(self, *a: Any, **k: Any) -> Any:
        return self.session.scalar(*a, **k)

    async def get(self, *a: Any, **k: Any) -> Any:
        return self.session.get(*a, **k)

    def add(self, item: Any) -> None:
        self.session.add(item)

    def add_all(self, items: Any) -> None:
        self.session.add_all(items)

    async def delete(self, item: Any) -> None:
        self.session.delete(item)

    async def flush(self) -> None:
        self.session.flush()

    async def commit(self) -> None:
        self.session.commit()

    async def rollback(self) -> None:
        self.session.rollback()

    def begin_nested(self) -> Any:
        nested = self.session.begin_nested()

        class _Scope:
            async def __aenter__(self) -> None:
                nested.__enter__()

            async def __aexit__(self, *exc: Any) -> Any:
                return nested.__exit__(*exc)

        return _Scope()


def _tables() -> list:
    return [
        t
        for t in Base.metadata.sorted_tables
        if t.name.startswith("growth_") or t.name in ("service_offerings", "service_leads", "service_clients")
    ]


def _price_list() -> ServiceOfferingModel:
    return ServiceOfferingModel(
        slug="power-bi",
        name="Power BI dashboards",
        starting_price_inr=15000,
        timeline="1-2 weeks",
        is_published=True,
        position=1,
    )


def _on_postgres(url: str) -> Iterator[Any]:
    schema = f"growth_test_{uuid.uuid4().hex}"
    setup = create_engine(url.replace("+asyncpg", "+psycopg2"))
    with setup.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    scoped = setup.execution_options(schema_translate_map={None: schema})
    Base.metadata.create_all(scoped, tables=_tables())
    with Session(scoped) as session:
        session.add(_price_list())
        session.commit()
    # no pool: every test has its own event loop, and a connection belongs to the loop that opened it
    engine = create_async_engine(
        url, poolclass=NullPool, connect_args={"server_settings": {"search_path": schema}}
    )
    yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    with setup.begin() as connection:
        connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    setup.dispose()


@pytest.fixture
def db() -> Iterator[Any]:
    """A factory of sessions on one fresh database, used like the app's session factory."""
    if url := os.environ.get("TEST_DATABASE_URL"):
        yield from _on_postgres(url)
        return
    swapped = []
    for table in _tables():
        for column in table.columns:
            if isinstance(column.type, DateTime):
                swapped.append((column, column.type))
                column.type = _Utc()
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})

    # SQLAlchemy's documented recipe for working savepoints on SQLite
    @event.listens_for(engine, "connect")
    def _no_autobegin(connection: Any, _record: Any) -> None:
        connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def _begin(connection: Any) -> None:
        connection.exec_driver_sql("BEGIN")

    Base.metadata.create_all(engine, tables=_tables())
    with Session(engine) as session:
        session.add(_price_list())
        session.commit()
    yield lambda: AsyncShim(Session(engine, expire_on_commit=False, autoflush=False))
    engine.dispose()
    for column, original in swapped:
        column.type = original
