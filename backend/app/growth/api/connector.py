"""What the mail connector (the Gmail script) and the scheduler call, and the public unsubscribe link.

The /internal/outreach paths are the ones the first version of the connector used, so it keeps working.
"""

import hmac
import uuid
from datetime import datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.rate_limit import limiter
from app.bootstrap.container import get_clock, get_uow
from app.bootstrap.unit_of_work import AppUnitOfWork
from app.config.settings import Settings, get_settings
from app.growth.agents import outreach
from app.growth.ai import AiError, AiService, NeedsApproval, untrusted
from app.growth.core import activity
from app.growth.domain.rules import CATEGORIES, classify_reply
from app.growth.engine import Engine
from app.growth.models import GrowthLeadModel, GrowthOpportunityModel
from app.growth.registry import get_engine
from app.growth.settings import ensure_agents, load_settings, save_settings
from app.shared.application.ports import IClock


async def get_session(uow: AppUnitOfWork = Depends(get_uow)) -> AsyncSession:
    return uow.session


def get_app_settings() -> Settings:
    return get_settings()


def require_connector(
    x_outreach_key: str | None = Header(default=None), settings: Settings = Depends(get_app_settings)
) -> None:
    """Off entirely (404) until OUTREACH_KEY is set; compared in constant time."""
    if not settings.outreach_key:
        raise HTTPException(status_code=404)
    if not x_outreach_key or not hmac.compare_digest(x_outreach_key.encode(), settings.outreach_key.encode()):
        raise HTTPException(status_code=403)


def require_cron(
    x_cron_secret: str | None = Header(default=None), settings: Settings = Depends(get_app_settings)
) -> None:
    if not settings.cron_secret:
        raise HTTPException(status_code=404)
    if not x_cron_secret or not hmac.compare_digest(x_cron_secret.encode(), settings.cron_secret.encode()):
        raise HTTPException(status_code=403)


connector_router = APIRouter(
    prefix="/internal/outreach",
    tags=["internal"],
    include_in_schema=False,
    dependencies=[Depends(require_connector)],
)
scheduler_router = APIRouter(
    prefix="/internal/growth",
    tags=["internal"],
    include_in_schema=False,
    dependencies=[Depends(require_cron)],
)
public_router = APIRouter(prefix="/public/outreach", tags=["outreach"])


@scheduler_router.post("/tick", status_code=202)
async def tick(background: BackgroundTasks, engine: Engine = Depends(get_engine)) -> dict[str, str]:
    background.add_task(engine.tick)
    return {"status": "accepted"}


class BatchBody(BaseModel):
    account: str = Field(default="", max_length=320)


@connector_router.post("/batch")
async def next_batch(
    background: BackgroundTasks,
    body: BatchBody | None = None,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
    clock: IClock = Depends(get_clock),
    engine: Engine = Depends(get_engine),
) -> list[dict[str, Any]]:
    now = clock.now()
    background.add_task(engine.tick)  # the connector calls often, so it also keeps the schedule moving
    if settings.disable_external_side_effects:
        return []  # a restored copy of the database must never email real people
    growth = await load_settings(session, lock=True)
    agent = (await ensure_agents(session))["outreach"]
    account = (body.account if body else "").strip().lower()
    growth.connector_seen_at, growth.connector_account = now.isoformat(), account
    batch, note = await outreach.next_batch(session, growth, agent, account, now, settings.frontend_base_url)
    await save_settings(session, growth)
    await session.commit()
    return [{**item, "sender_name": growth.sender_name, "kind": _kind(item), "note": note} for item in batch]


def _kind(item: dict) -> str:
    return "reply" if item["reply"] else "follow_up" if item["follow_up"] else "first"


@connector_router.get("/preview")
async def preview(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_app_settings)
) -> list[dict[str, Any]]:
    """One sample of the first email, for the connector's test run. Nothing is claimed."""
    growth = await load_settings(session)
    templates = await outreach.ensure_templates(session)
    sample = next((t for t in templates if t.step == 0 and t.active), None)
    if sample is None:
        return []
    body = outreach.compose(sample.body, name="Sample Business", sender=growth.sender_name)
    url = f"{settings.frontend_base_url.rstrip('/')}/unsubscribe?t=sample"
    return [
        {
            "id": str(uuid.uuid4()),
            "kind": "first",
            "to": "sample@example.com",
            "subject": sample.subject,
            "body": outreach.with_opt_out(body, url),
            "sender_name": growth.sender_name,
        }
    ]


class Result(BaseModel):
    id: uuid.UUID
    kind: str = ""
    outcome: Literal["sent", "already_written", "bounced", "failed"]
    error: str = Field(default="", max_length=2000)


@connector_router.post("/report", status_code=204)
async def report(
    body: Result, session: AsyncSession = Depends(get_session), clock: IClock = Depends(get_clock)
) -> Response:
    await outreach.record_sent(session, body.id, body.outcome, body.error, clock.now())
    await session.commit()
    return Response(status_code=204)


@connector_router.get("/awaiting-reply")
async def awaiting_reply(
    session: AsyncSession = Depends(get_session), clock: IClock = Depends(get_clock)
) -> list[str]:
    return await outreach.waiting_for_reply(session, clock.now())


class Incoming(BaseModel):
    sender: str = Field(max_length=320)
    subject: str = Field(default="", max_length=500)
    text: str = Field(default="", max_length=20_000)
    id: str = Field(default="", max_length=200)


class InboxBody(BaseModel):
    replied: list[str] = Field(default_factory=list, max_length=2000)
    opted_out: list[str] = Field(default_factory=list, max_length=2000)
    bounced: list[str] = Field(default_factory=list, max_length=2000)
    messages: list[Incoming] = Field(default_factory=list, max_length=200)


async def _ai_category(
    session: AsyncSession, settings: Settings, text: str, engine: Engine, now: datetime
) -> str | None:
    """Only for replies the keyword rules cannot place, and never to decide an opt-out."""
    growth = await load_settings(session)
    agent = (await ensure_agents(session))["outreach"]
    await session.commit()
    ai = AiService(settings, growth, agent, engine.sessions, now)
    if not ai.available:
        return None
    system = (
        "Classify a reply to a sales email. Answer with one word only: interested, not_interested, "
        "follow_up_later, out_of_office or manual_review."
    )
    try:
        answer = (await ai.complete(system, untrusted(text, 3000))).strip().lower()
    except (AiError, NeedsApproval):
        return None
    return answer if answer in CATEGORIES and answer != "opt_out" else None


@connector_router.post("/inbox", status_code=204)
async def inbox(
    body: InboxBody,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
    clock: IClock = Depends(get_clock),
    engine: Engine = Depends(get_engine),
) -> Response:
    now = clock.now()
    for message in body.messages:
        category = None
        if classify_reply(message.text) == "manual_review" and message.text.strip():
            category = await _ai_category(session, settings, message.text, engine, now)
        growth = await load_settings(session)
        await outreach.receive(
            session,
            growth,
            email=message.sender,
            kind="replied",
            subject=message.subject,
            text=message.text,
            external_id=message.id,
            now=now,
            ai_category=category,
        )
        await session.commit()
    growth = await load_settings(session)
    seen = {m.sender.strip().lower() for m in body.messages}
    for kind, addresses in (
        ("bounced", body.bounced),
        ("opted_out", body.opted_out),
        ("replied", body.replied),
    ):
        for address in addresses:
            if kind != "bounced" and address.strip().lower() in seen:
                continue
            await outreach.receive(session, growth, email=address, kind=kind, now=now)
    await session.commit()
    return Response(status_code=204)


@connector_router.get("/calendar")
async def calendar_requests(session: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    """Demonstrations the owner approved, for the connector to put in the calendar."""
    growth = await load_settings(session)
    if growth.emergency_stop:
        return []
    query = select(GrowthOpportunityModel).where(GrowthOpportunityModel.demo_event == "pending")
    events = []
    for deal in (await session.execute(query.limit(20))).scalars():
        lead = await session.get(GrowthLeadModel, deal.lead_id)
        if lead and deal.demo_at:
            events.append(
                {
                    "id": str(deal.id),
                    "title": "Finverlo demonstration",
                    "start": deal.demo_at.isoformat(),
                    "end": (deal.demo_at + timedelta(minutes=30)).isoformat(),
                    "guest": lead.email,
                    "account_domain": growth.sender_domain,
                }
            )
    return events


class CalendarResult(BaseModel):
    id: uuid.UUID
    ok: bool
    error: str = Field(default="", max_length=500)


@connector_router.post("/calendar", status_code=204)
async def calendar_result(body: CalendarResult, session: AsyncSession = Depends(get_session)) -> Response:
    deal = await session.get(GrowthOpportunityModel, body.id)
    if deal and deal.demo_event == "pending":
        deal.demo_event = "created" if body.ok else "failed"
        activity(session, deal.lead_id, f"calendar_{deal.demo_event}", "connector", body.error)
        await session.commit()
    return Response(status_code=204)


class UnsubscribeBody(BaseModel):
    token: str = Field(min_length=10, max_length=64)


@public_router.post("/unsubscribe", status_code=204)
@limiter.limit("30/hour")
async def unsubscribe(
    request: Request,
    body: UnsubscribeBody,
    session: AsyncSession = Depends(get_session),
    clock: IClock = Depends(get_clock),
) -> Response:
    query = select(GrowthLeadModel).where(GrowthLeadModel.unsubscribe_token == body.token)
    lead = (await session.execute(query)).scalar_one_or_none()
    if lead and lead.status != "opted_out":
        await outreach.opt_out(session, lead, "Used the unsubscribe link", clock.now())
        await session.commit()
    return Response(status_code=204)  # same answer for an unknown token
