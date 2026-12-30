"""Text from outside (files, mailboxes, websites) is cut to fit. Postgres refuses what does not."""

from typing import Any

from app.growth.models import GrowthApprovalModel, GrowthLeadModel, GrowthMessageModel
from app.growth.web import Page
from app.shared.infrastructure.db.base import Base
from tests.unit.growth.test_api import BASE, KEY, Clients, _app, _client, _rows

# the longest address people can realistically have: 64 characters before the @, a long domain after it
LONG_DOMAIN = ".".join(["very-long-business-name" * 2, "another-long-part" * 3, "example"])
LONG_EMAIL = f"{'a' * 64}@{LONG_DOMAIN}"


class LongWeb:
    """One website whose every field is far longer than any column."""

    enabled = True
    can_search = False

    async def fetch(self, url: str) -> Page:
        return Page(
            url="https://long.example/" + "p" * 900,
            title="T" * 2000,  # and a NUL character, which Postgres will not store
            site_name="S" * 2000,
            text="We do bookkeeping\x00 and accounting. " * 500,
            emails=["info@long.example"],
        )


async def _everything_fits(db: Any) -> None:
    for mapper in Base.registry.mappers:
        model = mapper.class_
        if not model.__tablename__.startswith("growth_"):
            continue
        for row in await _rows(db, model):
            for column in model.__table__.columns:
                limit = getattr(column.type, "length", None)
                value = getattr(row, column.key)
                if limit and value is not None:
                    assert len(value) <= limit, f"{model.__tablename__}.{column.key}: {len(value)} > {limit}"


async def test_long_text_from_files_mailboxes_and_websites(db: Any) -> None:
    app = _app(db, Clients())
    engine = app.dependency_overrides
    async with _client(app) as http:
        line = f"firm | {'N' * 900} | {LONG_EMAIL} | {'C' * 3000}"
        assert (await http.post(BASE + "/leads/import", json={"text": line})).json()["added"] == 1

        from app.growth.registry import get_engine

        engine[get_engine]().web = LongWeb()
        config = {"config": {"websites": ["https://long.example"]}, "enabled": True}
        assert (await http.put(BASE + "/agents/lead_generation", json=config)).status_code == 204
        assert (await http.post(BASE + "/agents/lead_generation/run")).status_code == 200

        for lead in await _rows(db, GrowthLeadModel):
            await http.patch(f"{BASE}/leads/{lead.id}", json={"status": "qualified"})
        assert (
            await http.put(BASE + "/agents/outreach", json={"enabled": True, "mode": "approval"})
        ).status_code == 204
        assert (await http.post(BASE + "/agents/outreach/run")).status_code == 200

        reply = {
            "sender": LONG_EMAIL,
            "subject": "Q" * 500,
            "text": "Yes,\x00 interested. " * 1000,
            "id": "i" * 200,
        }
        sent = await http.post("/api/v1/internal/outreach/inbox", headers=KEY, json={"messages": [reply]})
        assert sent.status_code == 204
        assert (await http.put(BASE + "/agents/sales", json={"enabled": True})).status_code == 204
        assert (await http.post(BASE + "/agents/sales/run")).status_code == 200
        assert (await http.put(BASE + "/agents/business_manager", json={"enabled": True})).status_code == 204
        assert (await http.post(BASE + "/agents/business_manager/run")).status_code == 200

    assert len(await _rows(db, GrowthLeadModel)) == 2
    assert await _rows(db, GrowthMessageModel) and await _rows(db, GrowthApprovalModel)
    await _everything_fits(db)
