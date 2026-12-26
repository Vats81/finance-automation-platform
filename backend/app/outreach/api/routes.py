import hmac
import uuid
from dataclasses import asdict
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.rate_limit import limiter
from app.bootstrap.container import get_ai_client, get_clock, get_uow
from app.bootstrap.unit_of_work import AppUnitOfWork
from app.config.settings import get_settings
from app.identity.api.dependencies import require_platform_admin
from app.outreach.application.ports import AgentSettings, IOutreachStore
from app.outreach.application.service import OutgoingEmail, OutreachAgent
from app.outreach.domain.agent import DEFAULT_TEMPLATES
from app.outreach.infrastructure.store_impl import SqlAlchemyOutreachStore
from app.shared.application.ports import IAiClient, IClock

admin_router = APIRouter(
    prefix="/admin/outreach", tags=["admin"], dependencies=[Depends(require_platform_admin)]
)
public_router = APIRouter(prefix="/public/outreach", tags=["outreach"])


def get_outreach_key() -> str:
    return get_settings().outreach_key


def require_connector(
    x_outreach_key: str | None = Header(default=None), key: str = Depends(get_outreach_key)
) -> None:
    """Off entirely (404) until OUTREACH_KEY is set; compared in constant time."""
    if not key:
        raise HTTPException(status_code=404)
    if not x_outreach_key or not hmac.compare_digest(x_outreach_key.encode(), key.encode()):
        raise HTTPException(status_code=403)


connector_router = APIRouter(
    prefix="/internal/outreach",
    tags=["internal"],
    include_in_schema=False,
    dependencies=[Depends(require_connector)],
)


async def get_outreach_store(uow: AppUnitOfWork = Depends(get_uow)) -> IOutreachStore:
    return SqlAlchemyOutreachStore(uow.session)


def get_outreach_ai() -> IAiClient | None:
    # The console client answers "not configured", which must never end up in an email.
    return None if get_settings().ai_provider == "console" else get_ai_client()


def get_agent(
    store: IOutreachStore = Depends(get_outreach_store),
    ai: IAiClient | None = Depends(get_outreach_ai),
    clock: IClock = Depends(get_clock),
) -> OutreachAgent:
    return OutreachAgent(store, now=clock.now(), site_url=get_settings().frontend_base_url, ai=ai)


class Template(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)


class SettingsBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    enabled: bool
    daily_limit: int = Field(ge=1, le=50)
    follow_up_days: int = Field(ge=0, le=30)
    use_ai: bool
    sender_name: str = Field(min_length=1, max_length=100)
    templates: dict[Literal["firm", "shop", "services"], Template]


class ImportBody(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)
    default_segment: Literal["firm", "shop", "services"] = "services"


class StatusBody(BaseModel):
    status: Literal["replied", "opted_out"]


class ProspectResponse(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    segment: str
    context: str
    status: str
    first_sent_at: datetime | None
    follow_up_sent_at: datetime | None
    last_error: str | None


class OverviewResponse(BaseModel):
    settings: SettingsBody
    sent_today: int
    connector_ready: bool
    ai_ready: bool
    prospects: list[ProspectResponse]


class EmailResponse(BaseModel):
    id: uuid.UUID
    kind: str
    to: str
    subject: str
    body: str
    sender_name: str

    @classmethod
    def of(cls, email: OutgoingEmail) -> "EmailResponse":
        return cls(**asdict(email))


@admin_router.get("", response_model=OverviewResponse)
async def overview(
    agent: OutreachAgent = Depends(get_agent),
    store: IOutreachStore = Depends(get_outreach_store),
    ai: IAiClient | None = Depends(get_outreach_ai),
    key: str = Depends(get_outreach_key),
) -> OverviewResponse:
    settings = await store.get_settings()
    prospects = await store.list_all()
    values = asdict(settings)
    values["templates"] = {**DEFAULT_TEMPLATES, **settings.templates}
    return OverviewResponse(
        settings=SettingsBody(**values),
        sent_today=agent.sent_today(prospects),
        connector_ready=bool(key),
        ai_ready=ai is not None,
        prospects=[ProspectResponse.model_validate(p, from_attributes=True) for p in prospects],
    )


@admin_router.put("/settings", status_code=204)
async def save_settings(body: SettingsBody, agent: OutreachAgent = Depends(get_agent)) -> Response:
    values = body.model_dump()
    # Only keep wording the owner changed, so later improvements to the defaults still apply.
    values["templates"] = {k: v for k, v in values["templates"].items() if v != DEFAULT_TEMPLATES[k]}
    await agent.update_settings(AgentSettings(**values))
    return Response(status_code=204)


@admin_router.post("/prospects")
async def import_prospects(body: ImportBody, agent: OutreachAgent = Depends(get_agent)) -> dict[str, int]:
    return await agent.import_prospects(body.text, body.default_segment)


@admin_router.patch("/prospects/{prospect_id}", status_code=204)
async def set_status(
    prospect_id: uuid.UUID,
    body: StatusBody,
    agent: OutreachAgent = Depends(get_agent),
    store: IOutreachStore = Depends(get_outreach_store),
) -> Response:
    prospect = await store.get(prospect_id)
    if prospect is None:
        raise HTTPException(status_code=404, detail="Prospect not found.")
    if prospect.status == "opted_out":
        raise HTTPException(status_code=409, detail="They asked not to be contacted.")
    agent.mark(prospect, body.status)
    await store.save(prospect)
    await store.commit()
    return Response(status_code=204)


@admin_router.delete("/prospects/{prospect_id}", status_code=204)
async def delete_prospect(
    prospect_id: uuid.UUID, store: IOutreachStore = Depends(get_outreach_store)
) -> Response:
    prospect = await store.get(prospect_id)
    if prospect is not None and prospect.status == "opted_out":
        raise HTTPException(
            status_code=409,
            detail="Kept on purpose: this record stops them being added and emailed again.",
        )
    await store.delete(prospect_id)
    await store.commit()
    return Response(status_code=204)


@admin_router.get("/preview", response_model=list[EmailResponse])
async def admin_preview(agent: OutreachAgent = Depends(get_agent)) -> list[EmailResponse]:
    return [EmailResponse.of(email) for email in await agent.preview()]


class Result(BaseModel):
    id: uuid.UUID
    kind: Literal["first", "follow_up"]
    outcome: Literal["sent", "already_written", "failed"]
    error: str = Field(default="", max_length=2000)


class InboxBody(BaseModel):
    replied: list[str] = Field(default_factory=list, max_length=2000)
    opted_out: list[str] = Field(default_factory=list, max_length=2000)
    bounced: list[str] = Field(default_factory=list, max_length=2000)


@connector_router.post("/batch", response_model=list[EmailResponse])
async def next_batch(agent: OutreachAgent = Depends(get_agent)) -> list[EmailResponse]:
    if get_settings().disable_external_side_effects:
        return []  # a restored copy of the database must never email real people
    return [EmailResponse.of(email) for email in await agent.next_batch()]


@connector_router.get("/preview", response_model=list[EmailResponse])
async def connector_preview(agent: OutreachAgent = Depends(get_agent)) -> list[EmailResponse]:
    return [EmailResponse.of(email) for email in await agent.preview()]


@connector_router.post("/report", status_code=204)
async def report(body: Result, agent: OutreachAgent = Depends(get_agent)) -> Response:
    await agent.report(body.id, body.kind, body.outcome, body.error)
    return Response(status_code=204)


@connector_router.get("/awaiting-reply")
async def awaiting_reply(agent: OutreachAgent = Depends(get_agent)) -> list[str]:
    return await agent.awaiting_reply()


@connector_router.post("/inbox", status_code=204)
async def inbox(body: InboxBody, agent: OutreachAgent = Depends(get_agent)) -> Response:
    await agent.record_inbox(replied=body.replied, opted_out=body.opted_out, bounced=body.bounced)
    return Response(status_code=204)


class UnsubscribeBody(BaseModel):
    token: str = Field(min_length=10, max_length=64)


@public_router.post("/unsubscribe", status_code=204)
@limiter.limit("30/hour")
async def unsubscribe(
    request: Request, body: UnsubscribeBody, agent: OutreachAgent = Depends(get_agent)
) -> Response:
    await agent.unsubscribe(body.token)  # same answer for an unknown token
    return Response(status_code=204)
