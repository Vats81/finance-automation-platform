"""The AI Growth Center's API. Platform administrators only; it never reads customers' business data."""

import base64
import binascii
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap.container import get_clock
from app.config.settings import Settings
from app.growth.agents import outreach, sales
from app.growth.ai import ANTHROPIC_PRICES, PROVIDERS, key_for
from app.growth.api.connector import get_app_settings, get_session
from app.growth.approvals import AlreadyDecided, decide
from app.growth.core import KNOWLEDGE_CATEGORIES, activity, audit, request_approval, suppress
from app.growth.domain.rules import CLOSED, NEXT_ACTION, STAGES, next_run
from app.growth.engine import SCHEDULED_KIND, Engine, enqueue
from app.growth.kpis import kpis
from app.growth.leads import add_lead, parse_lines, parse_xlsx
from app.growth.models import (
    GrowthActionModel,
    GrowthActivityModel,
    GrowthApprovalModel,
    GrowthAuditModel,
    GrowthCampaignModel,
    GrowthCompanyModel,
    GrowthDocumentModel,
    GrowthExecutionModel,
    GrowthLeadModel,
    GrowthMemoryModel,
    GrowthMessageModel,
    GrowthOpportunityModel,
    GrowthReportModel,
    GrowthResearchModel,
    GrowthSuppressionModel,
    GrowthTaskModel,
    GrowthTemplateModel,
    GrowthUsageModel,
)
from app.growth.registry import get_engine
from app.growth.settings import AGENTS, AgentKey, GrowthSettings, ensure_agents, load_settings, save_settings
from app.identity.api.dependencies import require_platform_admin
from app.services_delivery.api.routes import get_delivery_service
from app.services_delivery.application.service import DeliveryService
from app.services_delivery.infrastructure.models import ServiceClientModel
from app.shared.application.ports import IClock

router = APIRouter(prefix="/admin/growth", tags=["admin"], dependencies=[Depends(require_platform_admin)])
Segment = Literal["firm", "shop", "services"]


def row(model: Any, *, drop: tuple[str, ...] = ()) -> dict[str, Any]:
    return {c.key: getattr(model, c.key) for c in model.__table__.columns if c.key not in drop}


async def fetch(session: AsyncSession, model: Any, key: Any) -> Any:
    found = await session.get(model, key)
    if found is None:
        raise HTTPException(status_code=404, detail="Not found.")
    return found


async def rows(session: AsyncSession, query: Any) -> list[dict[str, Any]]:
    return [row(r) for r in (await session.execute(query)).scalars()]


# ------------------------------------------------------------------ overview and agents


async def _agent_view(
    session: AsyncSession, growth: GrowthSettings, agent: Any, now: datetime
) -> dict[str, Any]:
    task = GrowthTaskModel
    open_tasks: dict[str, int] = {}
    for name_, number in (
        await session.execute(
            select(task.status, func.count(task.id)).where(task.agent_key == agent.key).group_by(task.status)
        )
    ).all():
        open_tasks[name_] = number
    execution = GrowthExecutionModel
    outcomes: dict[str, int] = {}
    for name_, number in (
        await session.execute(
            select(execution.status, func.count(execution.id))
            .where(execution.agent_key == agent.key, execution.started_at >= now - timedelta(days=30))
            .group_by(execution.status)
        )
    ).all():
        outcomes[name_] = number
    last = (
        await session.execute(
            select(execution)
            .where(execution.agent_key == agent.key)
            .order_by(execution.started_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    upcoming = next_run(agent.schedule, now, (growth.business_start, growth.business_end))
    scheduled = agent.enabled and not growth.emergency_stop
    if open_tasks.get("running"):
        status = "running"
    elif growth.emergency_stop or not agent.enabled:
        status = "paused"
    elif open_tasks.get("waiting_approval"):
        status = "waiting_for_approval"
    elif last and last.status == "failed":
        status = "failed"
    elif upcoming:
        status = "scheduled"
    else:
        status = "idle"
    spec = AGENTS[agent.key]
    return {
        **row(agent),
        "name": spec["name"],
        "description": spec["description"],
        "tools": spec["tools"],
        "approval_note": spec["approval_note"],
        "status": status,
        "next_run_at": upcoming if scheduled else None,
        "queued": open_tasks.get("queued", 0),
        "waiting_approval": open_tasks.get("waiting_approval", 0),
        "completed_30d": outcomes.get("completed", 0),
        "failed_30d": outcomes.get("failed", 0),
        "last_summary": last.summary or last.error if last else None,
        "last_status": last.status if last else None,
    }


def _integrations(settings: Settings, growth: GrowthSettings, now: datetime) -> list[dict[str, Any]]:
    seen = datetime.fromisoformat(growth.connector_seen_at) if growth.connector_seen_at else None
    ai = [p for p in PROVIDERS if key_for(settings, p)]
    problem = outreach.sender_problem(growth, growth.connector_account) if seen else ""

    def item(name: str, ok: bool, detail: str, setup: str) -> dict[str, Any]:
        return {"name": name, "ready": ok, "detail": detail, "setup": setup}

    recent = bool(seen and seen > now - timedelta(hours=24))
    return [
        item(
            "Gmail connector (sending, replies, calendar)",
            recent and not problem,
            problem
            or (f"Signed in as {growth.connector_account or 'unknown'}" if seen else "Never checked in"),
            "Set OUTREACH_KEY on the server, then install outreach-connector.gs in the sending mailbox.",
        ),
        item(
            "AI provider",
            bool(ai),
            f"Keys present: {', '.join(ai)}" if ai else "No key. Rules and templates only.",
            "Set ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY, GROQ_API_KEY or "
            "LOCAL_AI_BASE_URL, then choose the provider per agent.",
        ),
        item(
            "Web search",
            bool(settings.tavily_api_key),
            "Tavily key present" if settings.tavily_api_key else "No key",
            "Set TAVILY_API_KEY on the server. Without it, lead discovery reads only the websites you list.",
        ),
        item(
            "Scheduler",
            settings.growth_scheduler,
            "Runs inside the server while it is awake",
            "On a sleeping free host, also set CRON_SECRET here and in GitHub so growth-tick.yml wakes it.",
        ),
        item(
            "Report email",
            bool(growth.report_email),
            growth.report_email or "No address: reports stay in the app",
            "Enter a report address in settings.",
        ),
    ]


@router.get("/overview")
async def overview(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
    clock: IClock = Depends(get_clock),
) -> dict[str, Any]:
    now = clock.now()
    growth = await load_settings(session)
    agents = await ensure_agents(session)
    views = [await _agent_view(session, growth, agents[k], now) for k in AGENTS]
    since = now - timedelta(days=13)
    message = GrowthMessageModel
    sent_days: dict[str, int] = {}
    reply_days: dict[str, int] = {}
    query = select(message.direction, message.sent_at, message.created_at).where(
        message.created_at >= since - timedelta(days=30), message.status.in_(["sent", "received"])
    )
    for direction, sent_at, created_at in (await session.execute(query)).all():
        moment = sent_at if direction == "outbound" else created_at
        if moment and moment >= since:
            bucket = sent_days if direction == "outbound" else reply_days
            day = moment.astimezone(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
            bucket[day] = bucket.get(day, 0) + 1
    today = now.astimezone(timezone(timedelta(hours=5, minutes=30))).date()
    series = [
        {"day": d, "sent": sent_days.get(d, 0), "replies": reply_days.get(d, 0)}
        for d in ((today - timedelta(days=n)).isoformat() for n in range(13, -1, -1))
    ]
    actions = await rows(
        session,
        select(GrowthActionModel)
        .where(GrowthActionModel.status == "open")
        .order_by(GrowthActionModel.priority, GrowthActionModel.created_at.desc())
        .limit(20),
    )
    pending = await session.scalar(
        select(func.count(GrowthApprovalModel.id)).where(GrowthApprovalModel.status == "pending")
    )
    await session.commit()
    return {
        "kpis": await kpis(session, growth, now),
        "series": series,
        "agents": views,
        "actions": actions,
        "pending_approvals": pending or 0,
        "emergency_stop": growth.emergency_stop,
        "integrations": _integrations(settings, growth, now),
    }


@router.get("/agents/{key}")
async def agent_detail(
    key: AgentKey, session: AsyncSession = Depends(get_session), clock: IClock = Depends(get_clock)
) -> dict[str, Any]:
    now = clock.now()
    growth = await load_settings(session)
    agent = (await ensure_agents(session))[key]
    view = await _agent_view(session, growth, agent, now)
    tasks = await rows(
        session,
        select(GrowthTaskModel)
        .where(GrowthTaskModel.agent_key == key)
        .order_by(GrowthTaskModel.created_at.desc())
        .limit(25),
    )
    executions = await rows(
        session,
        select(GrowthExecutionModel)
        .where(GrowthExecutionModel.agent_key == key)
        .order_by(GrowthExecutionModel.started_at.desc())
        .limit(25),
    )
    usage = GrowthUsageModel
    spent = (
        await session.execute(
            select(
                func.coalesce(func.sum(usage.tokens_in + usage.tokens_out), 0),
                func.coalesce(func.sum(usage.cost_usd), 0.0),
            ).where(usage.agent_key == key, usage.created_at >= now - timedelta(days=1))
        )
    ).one()
    await session.commit()
    return {
        "agent": view,
        "tasks": tasks,
        "executions": executions,
        "usage_24h": {"tokens": int(spent[0]), "cost_usd": float(spent[1])},
        "providers": ["", *PROVIDERS],
        "known_models": list(ANTHROPIC_PRICES),
    }


class Schedule(BaseModel):
    type: Literal["daily", "interval"]
    days: list[int] = Field(max_length=7)
    time: str = Field(default="09:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    every_minutes: int = Field(default=30, ge=5, le=720)
    business_hours: bool = False


class AgentUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    enabled: bool | None = None
    mode: Literal["draft", "approval", "autonomous"] | None = None
    instructions: str | None = Field(default=None, max_length=4000)
    provider: str | None = Field(default=None, max_length=30)
    model: str | None = Field(default=None, max_length=120)
    schedule: Schedule | None = None
    daily_run_limit: int | None = Field(default=None, ge=1, le=200)
    daily_token_limit: int | None = Field(default=None, ge=0, le=100_000_000)
    daily_budget_usd: float | None = Field(default=None, ge=0, le=1000)
    config: dict[str, Any] | None = None


@router.put("/agents/{key}", status_code=204)
async def update_agent(
    key: AgentKey, body: AgentUpdate, session: AsyncSession = Depends(get_session)
) -> Response:
    agent = (await ensure_agents(session))[key]
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if changes.get("provider") and changes["provider"] not in PROVIDERS:
        raise HTTPException(status_code=422, detail="Unknown AI provider.")
    if "config" in changes:
        # only known settings, of the same kind as the default
        known = AGENTS[key]["config"]
        for name, value in changes["config"].items():
            if name not in known or not isinstance(value, type(known[name])):
                raise HTTPException(status_code=422, detail=f"Unknown or wrong setting: {name}")
        changes["config"] = {**agent.config, **changes["config"]}
    for name, value in changes.items():
        setattr(agent, name, value)
    audit(session, "admin", "agent_updated", key, fields=sorted(changes))
    await session.commit()
    return Response(status_code=204)


@router.post("/agents/{key}/run")
async def run_agent(
    key: AgentKey,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    engine: Engine = Depends(get_engine),
    clock: IClock = Depends(get_clock),
) -> dict[str, str]:
    if (await load_settings(session)).emergency_stop:
        raise HTTPException(status_code=409, detail="The emergency stop is on.")
    await ensure_agents(session)
    now = clock.now()
    task = await enqueue(
        session, key, SCHEDULED_KIND[key], f"{key}:manual:{uuid.uuid4()}", payload={"manual": True}, now=now
    )
    assert task is not None
    audit(session, "admin", "agent_run_now", key)
    await session.commit()
    background.add_task(engine.run_now, task.id, now)
    return {"task_id": str(task.id)}


@router.post("/tasks/{task_id}/{action}", status_code=204)
async def change_task(
    task_id: uuid.UUID,
    action: Literal["cancel", "retry"],
    session: AsyncSession = Depends(get_session),
    clock: IClock = Depends(get_clock),
) -> Response:
    task = await fetch(session, GrowthTaskModel, task_id)
    if task.status == "running":
        raise HTTPException(status_code=409, detail="It is running now.")
    if action == "cancel":
        task.status, task.finished_at = "cancelled", clock.now()
    else:
        task.status, task.attempts, task.run_after, task.error = "queued", 0, clock.now(), None
        task.payload = {**task.payload, "manual": True}
    audit(session, "admin", f"task_{action}", str(task_id))
    await session.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ leads


@router.get("/leads")
async def leads(
    q: str = "",
    status: str = "",
    segment: str = "",
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    lead, company = GrowthLeadModel, GrowthCompanyModel
    where: list[Any] = []
    if q:
        like = f"%{q.strip().lower()}%"
        where.append(
            or_(
                func.lower(lead.email).like(like),
                func.lower(company.name).like(like),
                func.lower(company.location).like(like),
            )
        )
    if status:
        where.append(lead.status == status)
    if segment:
        where.append(lead.segment == segment)
    base = select(lead, company).outerjoin(company, company.id == lead.company_id).where(*where)
    total = await session.scalar(select(func.count()).select_from(base.subquery()))
    query = base.order_by(lead.created_at.desc()).offset(max(0, offset)).limit(100)
    items = [
        {
            **row(found, drop=("unsubscribe_token",)),
            "company": firm.name if firm else "",
            "location": firm.location if firm else "",
            "website": firm.website if firm else None,
        }
        for found, firm in (await session.execute(query)).all()
    ]
    return {"total": total or 0, "items": items}


@router.get("/leads/{lead_id}")
async def lead_detail(lead_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    lead = await fetch(session, GrowthLeadModel, lead_id)
    company = await session.get(GrowthCompanyModel, lead.company_id) if lead.company_id else None
    messages = await rows(
        session,
        select(GrowthMessageModel)
        .where(GrowthMessageModel.lead_id == lead_id)
        .order_by(GrowthMessageModel.created_at),
    )
    history = await rows(
        session,
        select(GrowthActivityModel)
        .where(GrowthActivityModel.lead_id == lead_id)
        .order_by(GrowthActivityModel.created_at.desc())
        .limit(100),
    )
    return {
        "lead": row(lead, drop=("unsubscribe_token",)),
        "company": row(company) if company else None,
        "messages": messages,
        "history": history,
    }


class ImportBody(BaseModel):
    text: str = Field(default="", max_length=600_000)
    xlsx_base64: str = Field(default="", max_length=8_000_000)
    default_segment: Segment = "services"


@router.post("/leads/import")
async def import_leads(
    body: ImportBody, session: AsyncSession = Depends(get_session), clock: IClock = Depends(get_clock)
) -> dict[str, int]:
    try:
        if body.xlsx_base64:
            found, ignored = parse_xlsx(
                base64.b64decode(body.xlsx_base64, validate=True), body.default_segment
            )
        else:
            found, ignored = parse_lines(body.text, body.default_segment)
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    agent = (await ensure_agents(session))["lead_generation"]
    threshold = int(agent.config.get("qualify_score", 60))
    added = qualified = 0
    for new in found:
        lead = await add_lead(
            session,
            new,
            source="import",
            email_status="imported_unverified",
            qualify_score=threshold,
            now=clock.now(),
        )
        if lead:
            added += 1
            qualified += lead.status == "qualified"
    audit(session, "admin", "leads_imported", added=added)
    await session.commit()
    return {
        "added": added,
        "qualified": qualified,
        "duplicates_or_suppressed": len(found) - added,
        "ignored": ignored,
    }


class LeadUpdate(BaseModel):
    status: Literal["qualified", "new", "replied", "interested", "not_interested", "opted_out"] | None = None
    contact_name: str | None = Field(default=None, max_length=200)
    context: str | None = Field(default=None, max_length=1000)
    segment: Segment | None = None


@router.patch("/leads/{lead_id}", status_code=204)
async def update_lead(
    lead_id: uuid.UUID,
    body: LeadUpdate,
    session: AsyncSession = Depends(get_session),
    clock: IClock = Depends(get_clock),
) -> Response:
    lead = await fetch(session, GrowthLeadModel, lead_id)
    if lead.status == "opted_out" and body.status and body.status != "opted_out":
        raise HTTPException(status_code=409, detail="They asked not to be contacted.")
    if body.status == "opted_out":
        await outreach.opt_out(session, lead, "Marked by the owner", clock.now())
    elif body.status in ("replied", "interested", "not_interested"):
        lead.status = body.status
        await outreach.cancel_unsent(session, lead.id)
    elif body.status:
        lead.status = body.status
    for name in ("contact_name", "context", "segment"):
        value = getattr(body, name)
        if value is not None:
            setattr(lead, name, value)
    audit(session, "admin", "lead_updated", str(lead_id))
    await session.commit()
    return Response(status_code=204)


@router.delete("/leads/{lead_id}", status_code=204)
async def delete_lead(lead_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> Response:
    lead = await fetch(session, GrowthLeadModel, lead_id)
    if lead.status == "opted_out":
        await suppress(session, lead.email, "Opted out, record deleted")  # still never written to again
    await outreach.cancel_unsent(session, lead.id)  # closes any approvals for emails about to vanish
    await session.delete(lead)
    audit(session, "admin", "lead_deleted", str(lead_id))
    await session.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ campaigns, templates, messages


@router.get("/outreach")
async def outreach_page(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    await outreach.ensure_templates(session)
    await session.commit()
    message, lead = GrowthMessageModel, GrowthLeadModel
    counts: dict[str, int] = {}
    for name_, number in (
        await session.execute(
            select(message.status, func.count(message.id))
            .where(message.direction == "outbound")
            .group_by(message.status)
        )
    ).all():
        counts[name_] = number
    query = (
        select(message, lead.email)
        .join(lead, lead.id == message.lead_id)
        .order_by(message.created_at.desc())
        .limit(200)
    )
    messages = [{**row(m), "email": email} for m, email in (await session.execute(query)).all()]
    campaigns = []
    for campaign in (
        await session.execute(select(GrowthCampaignModel).order_by(GrowthCampaignModel.created_at))
    ).scalars():
        sent = await session.scalar(
            select(func.count(message.id)).where(message.campaign_id == campaign.id, message.status == "sent")
        )
        replies = await session.scalar(
            select(func.count(func.distinct(message.lead_id))).where(
                message.direction == "inbound",
                message.lead_id.in_(select(message.lead_id).where(message.campaign_id == campaign.id)),
            )
        )
        campaigns.append({**row(campaign), "sent": sent or 0, "replies": replies or 0})
    return {
        "counts": counts,
        "messages": messages,
        "campaigns": campaigns,
        "templates": await rows(
            session,
            select(GrowthTemplateModel).order_by(
                GrowthTemplateModel.segment, GrowthTemplateModel.step, GrowthTemplateModel.created_at
            ),
        ),
        "suppressions": await rows(
            session,
            select(GrowthSuppressionModel).order_by(GrowthSuppressionModel.created_at.desc()).limit(500),
        ),
    }


class CampaignBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    segment: Literal["", "firm", "shop", "services"] = ""
    status: Literal["active", "paused"] = "active"


@router.post("/campaigns", status_code=201)
async def create_campaign(body: CampaignBody, session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    campaign = GrowthCampaignModel(**body.model_dump())
    session.add(campaign)
    await session.flush()
    audit(session, "admin", "campaign_created", str(campaign.id))
    await session.commit()
    return {"id": str(campaign.id)}


@router.put("/campaigns/{campaign_id}", status_code=204)
async def update_campaign(
    campaign_id: uuid.UUID, body: CampaignBody, session: AsyncSession = Depends(get_session)
) -> Response:
    campaign = await fetch(session, GrowthCampaignModel, campaign_id)
    for name, value in body.model_dump().items():
        setattr(campaign, name, value)
    audit(session, "admin", "campaign_updated", str(campaign_id))
    await session.commit()
    return Response(status_code=204)


class TemplateBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    segment: Segment
    step: int = Field(ge=0, le=2)
    name: str = Field(default="", max_length=100)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    active: bool = True


@router.post("/templates", status_code=201)
async def create_template(body: TemplateBody, session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    await outreach.ensure_templates(session)
    template = GrowthTemplateModel(**body.model_dump())
    session.add(template)
    await session.flush()
    audit(session, "admin", "template_created", str(template.id))
    await session.commit()
    return {"id": str(template.id)}


@router.put("/templates/{template_id}", status_code=204)
async def update_template(
    template_id: uuid.UUID, body: TemplateBody, session: AsyncSession = Depends(get_session)
) -> Response:
    template = await fetch(session, GrowthTemplateModel, template_id)
    for name, value in body.model_dump().items():
        setattr(template, name, value)
    audit(session, "admin", "template_updated", str(template_id))
    await session.commit()
    return Response(status_code=204)


class MessageUpdate(BaseModel):
    action: Literal["approve", "cancel", "schedule"]
    body: str | None = Field(default=None, max_length=8000)
    send_at: datetime | None = None


@router.patch("/messages/{message_id}", status_code=204)
async def update_message(
    message_id: uuid.UUID,
    body: MessageUpdate,
    session: AsyncSession = Depends(get_session),
    clock: IClock = Depends(get_clock),
) -> Response:
    message = await fetch(session, GrowthMessageModel, message_id)
    if message.status not in outreach.UNSENT:
        raise HTTPException(status_code=409, detail="This email can no longer be changed.")
    if body.body:
        message.body = body.body
    if body.action == "schedule":
        if body.send_at is None or body.send_at.tzinfo is None:
            raise HTTPException(status_code=422, detail="Choose a date and time.")
        message.scheduled_for = body.send_at
    message.status = "cancelled" if body.action == "cancel" else "approved"
    query = select(GrowthApprovalModel).where(
        GrowthApprovalModel.ref_id == message.id, GrowthApprovalModel.status == "pending"
    )
    for approval in (await session.execute(query)).scalars():
        approval.status = "rejected" if body.action == "cancel" else "approved"
        approval.decided_by, approval.decided_at = "admin", clock.now()
    audit(session, "admin", f"message_{body.action}", str(message_id))
    await session.commit()
    return Response(status_code=204)


class SuppressionBody(BaseModel):
    value: str = Field(min_length=3, max_length=320, pattern=r"^\s*([^@\s]+)?@[^@\s]+\.[^@\s]+\s*$")
    reason: str = Field(default="Added by the owner", max_length=200)


@router.post("/suppressions", status_code=204)
async def add_suppression(body: SuppressionBody, session: AsyncSession = Depends(get_session)) -> Response:
    await suppress(session, body.value, body.reason)
    audit(session, "admin", "suppression_added", body.value)
    await session.commit()
    return Response(status_code=204)


@router.delete("/suppressions/{suppression_id}", status_code=204)
async def remove_suppression(
    suppression_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> Response:
    found = await fetch(session, GrowthSuppressionModel, suppression_id)
    asked = await session.scalar(
        select(GrowthLeadModel.id).where(
            GrowthLeadModel.email == found.value, GrowthLeadModel.status == "opted_out"
        )
    )
    if asked:
        raise HTTPException(status_code=409, detail="They asked not to be contacted, so this stays.")
    await session.delete(found)
    audit(session, "admin", "suppression_removed", found.value)
    await session.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ sales


@router.get("/pipeline")
async def pipeline(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    deal, lead, company = GrowthOpportunityModel, GrowthLeadModel, GrowthCompanyModel
    query = (
        select(deal, lead.email, lead.contact_name, company.name)
        .join(lead, lead.id == deal.lead_id)
        .outerjoin(company, company.id == lead.company_id)
        .order_by(deal.last_activity_at.desc())
        .limit(1000)
    )
    items = [
        {**row(d), "email": email, "contact_name": contact, "company": name or email}
        for d, email, contact, name in (await session.execute(query)).all()
    ]
    services = [
        {"slug": p.slug, "name": p.name, "starting_price_inr": p.starting_price_inr}
        for p in await sales.approved_prices(session)
    ]
    return {"stages": STAGES, "items": items, "services": services}


@router.get("/opportunities/{deal_id}")
async def opportunity(deal_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    deal = await fetch(session, GrowthOpportunityModel, deal_id)
    documents = await rows(
        session,
        select(GrowthDocumentModel)
        .where(GrowthDocumentModel.opportunity_id == deal_id)
        .order_by(GrowthDocumentModel.created_at.desc()),
    )
    detail = await lead_detail(deal.lead_id, session)
    return {
        "opportunity": row(deal),
        "documents": documents,
        "suggested_plan": sales.recommend_plan(detail["lead"]["segment"]),
        **detail,
    }


class DealUpdate(BaseModel):
    stage: str | None = None
    value_inr: int | None = Field(default=None, ge=0, le=1_000_000_000)
    mrr_inr: int | None = Field(default=None, ge=0, le=100_000_000)
    expected_close: date | None = None
    next_action: str | None = Field(default=None, max_length=500)
    lost_reason: str | None = Field(default=None, max_length=500)
    demo_at: datetime | None = None
    requirements: dict[Literal["budget", "authority", "need", "timeline"], str] | None = None


@router.patch("/opportunities/{deal_id}", status_code=204)
async def update_opportunity(
    deal_id: uuid.UUID,
    body: DealUpdate,
    session: AsyncSession = Depends(get_session),
    clock: IClock = Depends(get_clock),
    admin: Any = Depends(require_platform_admin),
    delivery: DeliveryService = Depends(get_delivery_service),
) -> Response:
    deal = await fetch(session, GrowthOpportunityModel, deal_id)
    lead = await fetch(session, GrowthLeadModel, deal.lead_id)
    now = clock.now()
    if body.stage is not None and body.stage != deal.stage:
        if body.stage not in STAGES:
            raise HTTPException(status_code=422, detail="Unknown stage.")
        if body.stage == "closed_lost" and not (body.lost_reason or deal.lost_reason):
            raise HTTPException(status_code=422, detail="Record why it was lost.")
        activity(session, lead.id, "stage_changed", "admin", f"{deal.stage} to {body.stage}")
        deal.stage, deal.next_action = body.stage, NEXT_ACTION[body.stage]
        if body.stage not in CLOSED:
            await outreach.cancel_unsent(session, lead.id)
        if body.stage == "closed_won":
            lead.status = "customer"
            if deal.client_id is None:  # hand over to onboarding: the existing service-client records
                found = await session.scalar(
                    select(ServiceClientModel.id).where(ServiceClientModel.email == lead.email)
                )
                if found is None:
                    company = (
                        await session.get(GrowthCompanyModel, lead.company_id) if lead.company_id else None
                    )
                    client = await delivery.create_client(
                        admin.id,
                        company=company.name if company else lead.email,
                        contact_name=lead.contact_name or "To be confirmed",
                        email=lead.email,
                    )
                    found = client.id
                deal.client_id = found
                activity(session, lead.id, "onboarding_started", "admin", "Added to Clients")
    for name in ("value_inr", "mrr_inr", "expected_close", "next_action", "lost_reason"):
        value = getattr(body, name)
        if value is not None:
            setattr(deal, name, value)
    if body.requirements is not None:
        deal.requirements = {**deal.requirements, **body.requirements}
    if body.demo_at is not None and body.demo_at != deal.demo_at:
        if body.demo_at.tzinfo is None:
            raise HTTPException(status_code=422, detail="Choose a date and time.")
        deal.demo_at, deal.demo_event = body.demo_at, ""
        if deal.stage in ("new_lead", "contacted", "replied", "qualified"):
            deal.stage, deal.next_action = "demo_scheduled", NEXT_ACTION["demo_scheduled"]
        await request_approval(
            session,
            kind="demo_invite",
            ref_id=deal.id,
            title=f"Send a calendar invite to {lead.email}",
            body=f"30 minute demonstration on {body.demo_at.isoformat()}",
            requested_by="sales",
        )
    deal.last_activity_at = now
    audit(session, "admin", "opportunity_updated", str(deal_id))
    await session.commit()
    return Response(status_code=204)


class DocumentBody(BaseModel):
    kind: Literal["agenda", "proposal", "quotation"]
    services: list[str] = Field(default_factory=list, max_length=20)
    discount_pct: int = Field(default=0, ge=0, le=50)


@router.post("/opportunities/{deal_id}/documents", status_code=201)
async def make_document(
    deal_id: uuid.UUID,
    body: DocumentBody,
    session: AsyncSession = Depends(get_session),
    clock: IClock = Depends(get_clock),
) -> dict[str, str]:
    deal = await fetch(session, GrowthOpportunityModel, deal_id)
    growth = await load_settings(session)
    try:
        document = await sales.make_document(
            session,
            deal,
            kind=body.kind,
            slugs=body.services,
            discount_pct=body.discount_pct,
            sender=growth.sender_name,
            now=clock.now(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await session.commit()
    return {"id": str(document.id)}


@router.post("/documents/{document_id}/send", status_code=204)
async def send_document(
    document_id: uuid.UUID, session: AsyncSession = Depends(get_session), clock: IClock = Depends(get_clock)
) -> Response:
    document = await fetch(session, GrowthDocumentModel, document_id)
    if document.status != "approved":
        raise HTTPException(status_code=409, detail="Approve it first.")
    deal = await fetch(session, GrowthOpportunityModel, document.opportunity_id)
    session.add(
        GrowthMessageModel(
            lead_id=deal.lead_id,
            subject=document.title,
            body=document.body,
            status="approved",
            idempotency_key=f"document:{document.id}",
            created_at=clock.now(),
        )
    )
    document.status = "queued"
    if deal.stage not in CLOSED and STAGES.index(deal.stage) < STAGES.index("proposal_sent"):
        deal.stage, deal.next_action = "proposal_sent", NEXT_ACTION["proposal_sent"]
    deal.last_activity_at = clock.now()
    audit(session, "admin", "document_sent", str(document_id))
    await session.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ approvals, intelligence, reports


@router.get("/approvals")
async def approvals(
    status: str = "pending", session: AsyncSession = Depends(get_session)
) -> list[dict[str, Any]]:
    model = GrowthApprovalModel
    query = select(model).where(model.status == status)
    query = (
        query.order_by(model.created_at.asc())
        if status == "pending"
        else query.order_by(model.decided_at.desc())
    )
    return await rows(session, query.limit(200))


class Decision(BaseModel):
    approve: bool
    body: str | None = Field(default=None, max_length=10_000)
    note: str = Field(default="", max_length=1000)


@router.post("/approvals/{approval_id}", status_code=204)
async def decide_approval(
    approval_id: uuid.UUID,
    body: Decision,
    session: AsyncSession = Depends(get_session),
    clock: IClock = Depends(get_clock),
) -> Response:
    approval = await fetch(session, GrowthApprovalModel, approval_id)
    try:
        await decide(
            session,
            approval,
            approve=body.approve,
            actor="admin",
            now=clock.now(),
            body=body.body,
            note=body.note,
        )
    except AlreadyDecided as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await session.commit()
    return Response(status_code=204)


@router.post("/approve-emails")
async def approve_all_emails(
    session: AsyncSession = Depends(get_session), clock: IClock = Depends(get_clock)
) -> dict[str, int]:
    """Campaign emails only. Replies, proposals and discounts are always decided one by one."""
    query = select(GrowthApprovalModel).where(
        GrowthApprovalModel.kind == "email", GrowthApprovalModel.status == "pending"
    )
    count = 0
    for approval in (await session.execute(query)).scalars():
        await decide(session, approval, approve=True, actor="admin", now=clock.now())
        count += 1
    await session.commit()
    return {"approved": count}


@router.get("/research")
async def research(
    q: str = "", kind: str = "", session: AsyncSession = Depends(get_session)
) -> list[dict[str, Any]]:
    model = GrowthResearchModel
    where: list[Any] = [model.kind != "lead"] if not kind else [model.kind == kind]
    if q:
        like = f"%{q.strip().lower()}%"
        where.append(or_(func.lower(model.title).like(like), func.lower(model.summary).like(like)))
    return await rows(session, select(model).where(*where).order_by(model.retrieved_at.desc()).limit(200))


@router.get("/reports")
async def reports(session: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    return await rows(
        session, select(GrowthReportModel).order_by(GrowthReportModel.created_at.desc()).limit(60)
    )


class ActionUpdate(BaseModel):
    status: Literal["done", "dismissed", "open"]


@router.patch("/actions/{action_id}", status_code=204)
async def update_action(
    action_id: uuid.UUID, body: ActionUpdate, session: AsyncSession = Depends(get_session)
) -> Response:
    (await fetch(session, GrowthActionModel, action_id)).status = body.status
    await session.commit()
    return Response(status_code=204)


@router.get("/activity")
async def activity_log(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    return {
        "audit": await rows(
            session, select(GrowthAuditModel).order_by(GrowthAuditModel.created_at.desc()).limit(200)
        ),
        "history": await rows(
            session, select(GrowthActivityModel).order_by(GrowthActivityModel.created_at.desc()).limit(200)
        ),
        "executions": await rows(
            session, select(GrowthExecutionModel).order_by(GrowthExecutionModel.started_at.desc()).limit(100)
        ),
    }


# ------------------------------------------------------------------ knowledge and settings


class KnowledgeBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    category: str = Field(max_length=40)
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=8000)
    source_url: str | None = Field(default=None, max_length=500)
    approved: bool = True


@router.get("/knowledge")
async def knowledge(
    q: str = "", category: str = "", session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    model = GrowthMemoryModel
    where: list[Any] = [model.category == category] if category else []
    if q:
        like = f"%{q.strip().lower()}%"
        where.append(or_(func.lower(model.title).like(like), func.lower(model.content).like(like)))
    items = await rows(session, select(model).where(*where).order_by(model.created_at.desc()).limit(300))
    return {"categories": KNOWLEDGE_CATEGORIES, "items": items}


@router.post("/knowledge", status_code=201)
async def add_knowledge(body: KnowledgeBody, session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    if body.category not in KNOWLEDGE_CATEGORIES:
        raise HTTPException(status_code=422, detail="Unknown category.")
    entry = GrowthMemoryModel(**body.model_dump())
    session.add(entry)
    await session.flush()
    audit(session, "admin", "knowledge_added", str(entry.id))
    await session.commit()
    return {"id": str(entry.id)}


@router.put("/knowledge/{entry_id}", status_code=204)
async def edit_knowledge(
    entry_id: uuid.UUID, body: KnowledgeBody, session: AsyncSession = Depends(get_session)
) -> Response:
    entry = await fetch(session, GrowthMemoryModel, entry_id)
    if body.category not in KNOWLEDGE_CATEGORIES:
        raise HTTPException(status_code=422, detail="Unknown category.")
    for name, value in body.model_dump().items():
        setattr(entry, name, value)
    audit(session, "admin", "knowledge_edited", str(entry_id))
    await session.commit()
    return Response(status_code=204)


@router.delete("/knowledge/{entry_id}", status_code=204)
async def delete_knowledge(entry_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> Response:
    await session.delete(await fetch(session, GrowthMemoryModel, entry_id))
    audit(session, "admin", "knowledge_deleted", str(entry_id))
    await session.commit()
    return Response(status_code=204)


@router.get("/settings")
async def read_settings(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
    clock: IClock = Depends(get_clock),
) -> dict[str, Any]:
    growth = await load_settings(session)
    await session.commit()
    return {
        "settings": growth.model_dump(),
        "integrations": _integrations(settings, growth, clock.now()),
        "providers": ["", *PROVIDERS],
    }


@router.put("/settings", status_code=204)
async def write_settings(body: GrowthSettings, session: AsyncSession = Depends(get_session)) -> Response:
    current = await load_settings(session, lock=True)
    if body.follow_up_2_days <= body.follow_up_1_days:
        raise HTTPException(status_code=422, detail="The second follow-up must come after the first.")
    if body.fallback_provider and body.fallback_provider not in PROVIDERS:
        raise HTTPException(status_code=422, detail="Unknown AI provider.")
    body.connector_seen_at, body.connector_account = current.connector_seen_at, current.connector_account
    body.emergency_stop = current.emergency_stop  # has its own button
    changed = sorted(k for k, v in body.model_dump().items() if v != getattr(current, k))
    await save_settings(session, body)
    audit(session, "admin", "settings_updated", fields=changed)
    await session.commit()
    return Response(status_code=204)


class StopBody(BaseModel):
    stop: bool


@router.post("/emergency-stop", status_code=204)
async def emergency_stop(body: StopBody, session: AsyncSession = Depends(get_session)) -> Response:
    growth = await load_settings(session, lock=True)
    growth.emergency_stop = body.stop
    await save_settings(session, growth)
    audit(session, "admin", "emergency_stop_on" if body.stop else "emergency_stop_off")
    await session.commit()
    return Response(status_code=204)
