"""The endpoints: who may call them, and what the connector and the owner can do through them."""

import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

from app.api.rate_limit import limiter
from app.bootstrap.container import get_clock
from app.config.settings import get_settings
from app.growth.api import admin, connector
from app.growth.engine import Engine
from app.growth.models import (
    GrowthAgentModel,
    GrowthLeadModel,
    GrowthMessageModel,
    GrowthOpportunityModel,
)
from app.growth.registry import HANDLERS, get_engine
from app.growth.web import Web
from app.identity.api.dependencies import require_platform_admin
from app.services_delivery.api.routes import get_delivery_service

# Monday 4 January 2027, 10:00 in India
NOW = datetime(2027, 1, 4, 4, 30, tzinfo=timezone.utc)
KEY = {"X-Outreach-Key": "connector-test-key"}
BASE = "/api/v1/admin/growth"


class Clients:
    """Stands in for the existing service-client records."""

    def __init__(self) -> None:
        self.created: list[str] = []

    async def create_client(self, _actor: Any, **fields: Any) -> Any:
        self.created.append(fields["email"])
        return SimpleNamespace(id=uuid.uuid4())


def _app(db: Any, clients: Clients, *, signed_in: bool = True, **changes: Any) -> FastAPI:
    settings = get_settings().model_copy(
        update={
            "disable_external_side_effects": False,
            "ai_provider": "console",
            "outreach_key": "connector-test-key",
            "cron_secret": "cron-test-secret",
            "frontend_base_url": "https://www.finverlo.com",
            **changes,
        }
    )
    engine = Engine(db, settings, HANDLERS, Web(enabled=False))

    async def session() -> AsyncIterator[Any]:
        async with db() as s:
            yield s

    app = FastAPI()
    app.state.limiter = limiter
    for router in (
        admin.router,
        connector.connector_router,
        connector.public_router,
        connector.scheduler_router,
    ):
        app.include_router(router, prefix="/api/v1")
    app.dependency_overrides.update(
        {
            connector.get_session: session,
            connector.get_app_settings: lambda: settings,
            get_clock: lambda: SimpleNamespace(now=lambda: NOW),
            get_engine: lambda: engine,
            get_delivery_service: lambda: clients,
        }
    )
    if signed_in:
        app.dependency_overrides[require_platform_admin] = lambda: SimpleNamespace(id=uuid.uuid4())
    return app


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def _rows(db: Any, model: Any) -> list[Any]:
    async with db() as session:
        return list((await session.execute(select(model))).scalars())


@pytest.fixture
def clients() -> Clients:
    return Clients()


async def test_the_connector_and_scheduler_need_their_secrets(db: Any, clients: Clients) -> None:
    async with _client(_app(db, clients)) as http:
        assert (await http.post("/api/v1/internal/outreach/batch")).status_code == 403
        wrong = {"X-Outreach-Key": "nope"}
        assert (await http.get("/api/v1/internal/outreach/awaiting-reply", headers=wrong)).status_code == 403
        assert (await http.post("/api/v1/internal/growth/tick")).status_code == 403
        cron = {"X-Cron-Secret": "cron-test-secret"}
        assert (await http.post("/api/v1/internal/growth/tick", headers=cron)).status_code == 202
    async with _client(_app(db, clients, outreach_key="", cron_secret="")) as http:
        assert (await http.post("/api/v1/internal/outreach/batch", headers=KEY)).status_code == 404
        assert (await http.post("/api/v1/internal/growth/tick")).status_code == 404


async def test_nobody_reaches_the_growth_center_without_signing_in(db: Any, clients: Clients) -> None:
    async with _client(_app(db, clients, signed_in=False)) as http:
        for path in ("/overview", "/leads", "/approvals", "/settings"):
            assert (await http.get(BASE + path)).status_code in (401, 403), path
    for route in admin.router.routes:
        assert require_platform_admin in [d.call for d in route.dependant.dependencies], route.path


async def test_from_import_to_sent_to_unsubscribed_through_the_api(db: Any, clients: Clients) -> None:
    async with _client(_app(db, clients)) as http:
        imported = await http.post(
            BASE + "/leads/import",
            json={"text": "firm | Nova | info@nova.example | Bookkeeping in Pune\nbad line"},
        )
        assert imported.json() == {"added": 1, "qualified": 1, "duplicates_or_suppressed": 0, "ignored": 1}
        [lead] = await _rows(db, GrowthLeadModel)
        assert (await http.patch(f"{BASE}/leads/{lead.id}", json={"status": "qualified"})).status_code == 204
        assert "unsubscribe_token" not in (await http.get(BASE + "/leads")).text

        update = {"enabled": True, "mode": "autonomous"}
        assert (await http.put(BASE + "/agents/outreach", json=update)).status_code == 204
        bad = {"config": {"no_such_setting": 1}}
        assert (await http.put(BASE + "/agents/outreach", json=bad)).status_code == 422
        assert (await http.post(BASE + "/agents/outreach/run")).status_code == 200
        assert [m.status for m in await _rows(db, GrowthMessageModel)] == ["approved"]

        account = {"account": "hello@finverlo.com"}
        batch = (await http.post("/api/v1/internal/outreach/batch", headers=KEY, json=account)).json()
        assert [(b["to"], b["kind"]) for b in batch] == [("info@nova.example", "first")]
        sent = {"id": batch[0]["id"], "outcome": "sent"}
        assert (
            await http.post("/api/v1/internal/outreach/report", headers=KEY, json=sent)
        ).status_code == 204
        waiting = await http.get("/api/v1/internal/outreach/awaiting-reply", headers=KEY)
        assert waiting.json() == ["info@nova.example"]

        token = batch[0]["body"].split("/unsubscribe?t=")[1].split()[0]
        stop = await http.post("/api/v1/public/outreach/unsubscribe", json={"token": token})
        assert stop.status_code == 204
        [lead] = await _rows(db, GrowthLeadModel)
        assert lead.status == "opted_out"
        again = await http.patch(f"{BASE}/leads/{lead.id}", json={"status": "qualified"})
        assert again.status_code == 409


async def test_the_emergency_stop_and_settings(db: Any, clients: Clients) -> None:
    async with _client(_app(db, clients)) as http:
        assert (await http.post(BASE + "/emergency-stop", json={"stop": True})).status_code == 204
        current = (await http.get(BASE + "/settings")).json()["settings"]
        # saving the settings screen can't lift the stop, and follow-ups must be in order
        saved = await http.put(BASE + "/settings", json={**current, "emergency_stop": False})
        assert saved.status_code == 204
        assert (await http.get(BASE + "/settings")).json()["settings"]["emergency_stop"] is True
        backwards = {**current, "follow_up_1_days": 9, "follow_up_2_days": 3}
        assert (await http.put(BASE + "/settings", json=backwards)).status_code == 422
        assert (await http.post(BASE + "/agents/outreach/run")).status_code == 409
        batch = await http.post("/api/v1/internal/outreach/batch", headers=KEY)
        assert batch.json() == []


async def test_winning_a_deal_hands_the_client_to_onboarding_once(db: Any, clients: Clients) -> None:
    async with _client(_app(db, clients)) as http:
        await http.post(BASE + "/leads/import", json={"text": "services | Nova | info@nova.example"})
        [lead] = await _rows(db, GrowthLeadModel)
        async with db() as session:
            session.add(
                GrowthOpportunityModel(
                    lead_id=lead.id, stage="negotiation", created_at=NOW, last_activity_at=NOW
                )
            )
            await session.commit()
        [deal] = await _rows(db, GrowthOpportunityModel)
        path = f"{BASE}/opportunities/{deal.id}"
        assert (await http.patch(path, json={"stage": "closed_lost"})).status_code == 422
        assert (await http.patch(path, json={"stage": "closed_won"})).status_code == 204
        await http.patch(path, json={"stage": "negotiation"})
        await http.patch(path, json={"stage": "closed_won"})
        assert clients.created == ["info@nova.example"]
        assert (await http.get(BASE + "/overview")).json()["kpis"]["customers_acquired"] == 1
    assert [a.key for a in await _rows(db, GrowthAgentModel) if a.enabled] == []
