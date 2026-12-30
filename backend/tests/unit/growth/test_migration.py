"""The migration builds the same tables as the models, and carries the first agent's prospects over."""

import importlib.util
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.growth import models  # noqa: F401
from app.outreach.infrastructure.models import OutreachProspectModel, OutreachSettingsModel
from app.shared.infrastructure.db.base import Base

_PATH = Path(__file__).parents[3] / "alembic" / "versions" / "0039c_growth_center.py"


def test_upgrade_matches_the_models_and_remembers_who_was_written_to() -> None:
    spec = importlib.util.spec_from_file_location("growth_migration", _PATH)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    sent = datetime(2026, 12, 28, 2, 0, tzinfo=timezone.utc)
    with engine.begin() as connection:
        OutreachProspectModel.__table__.create(connection)
        OutreachSettingsModel.__table__.create(connection)
        connection.execute(
            OutreachSettingsModel.__table__.insert().values(
                id=1,
                enabled=False,
                daily_limit=8,
                follow_up_days=0,
                use_ai=False,
                sender_name="Nova",
                templates={"firm": {"subject": "My subject", "body": "Hello {name}"}},
            )
        )
        for position, (email, status, first) in enumerate(
            [
                ("a@nova.example", "sent", sent),
                ("b@nova.example", "opted_out", None),
                ("c@gmail.com", "new", None),
            ]
        ):
            connection.execute(
                OutreachProspectModel.__table__.insert().values(
                    id=uuid.uuid4(),
                    email=email,
                    name="Nova",
                    segment="firm",
                    context="",
                    status=status,
                    unsubscribe_token=f"token-{position}-abcdef",
                    first_sent_at=first,
                    position=position,
                )
            )
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()

        built = inspect(connection)
        expected = {
            t.name: {c.name for c in t.columns}
            for t in Base.metadata.sorted_tables
            if t.name.startswith("growth_")
        }
        assert {n: {c["name"] for c in built.get_columns(n)} for n in expected} == expected

        leads = dict(connection.execute(text("select email, status from growth_leads")).all())
        assert leads == {
            "a@nova.example": "contacted",
            "b@nova.example": "opted_out",
            "c@gmail.com": "qualified",
        }
        assert connection.execute(text("select step, status from growth_messages")).all() == [(0, "sent")]
        assert connection.execute(text("select value from growth_suppressions")).scalars().all() == [
            "b@nova.example"
        ]
        assert connection.execute(text("select count(*) from growth_companies")).scalar() == 2
        wording = connection.execute(text("select segment, step, subject from growth_templates")).all()
        assert wording == [("firm", 0, "My subject")]
        assert "Nova" in connection.execute(text("select data from growth_settings")).scalar_one()

        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
        assert not [n for n in inspect(connection).get_table_names() if n.startswith("growth_")]
