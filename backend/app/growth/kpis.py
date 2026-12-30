"""The numbers on the dashboard, all counted from stored records. Unknown stays unknown."""

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.growth.domain.rules import CLOSED, STAGES, start_of_day
from app.growth.models import (
    GrowthActivityModel,
    GrowthExecutionModel,
    GrowthLeadModel,
    GrowthMessageModel,
    GrowthOpportunityModel,
    GrowthUsageModel,
)
from app.growth.settings import GrowthSettings

_QUALIFIED_ON = ("qualified", "contacted", "replied", "interested", "later", "customer")


async def kpis(session: AsyncSession, growth: GrowthSettings, now: datetime) -> dict[str, Any]:
    async def count(column: Any, *where: Any) -> int:
        return int(await session.scalar(select(func.count(column)).where(*where)) or 0)

    lead, message, deal = GrowthLeadModel, GrowthMessageModel, GrowthOpportunityModel
    sent = await count(message.id, message.direction == "outbound", message.status == "sent")
    contacted = await count(
        func.distinct(message.lead_id), message.direction == "outbound", message.status == "sent"
    )
    replied_where = (message.direction == "inbound", message.category != "out_of_office")
    replied_leads = await count(func.distinct(message.lead_id), *replied_where)
    stages: dict[str, int] = {}
    for stage, total in (
        await session.execute(select(deal.stage, func.count(deal.id)).group_by(deal.stage))
    ).all():
        stages[stage] = total
    active = [s for s in STAGES if s not in CLOSED and STAGES.index(s) >= STAGES.index("replied")]
    pipeline = await session.scalar(
        select(func.coalesce(func.sum(deal.value_inr), 0)).where(deal.stage.in_(active))
    )
    won = select(func.coalesce(func.sum(deal.mrr_inr), 0)).where(deal.stage == "closed_won")
    mrr = await session.scalar(won)

    month = start_of_day(now).replace(day=1)
    usage = GrowthUsageModel
    cost = await session.scalar(
        select(func.coalesce(func.sum(usage.cost_usd), 0.0)).where(usage.created_at >= month)
    )
    unpriced = await count(usage.id, usage.created_at >= month, usage.cost_usd.is_(None))
    tokens = await session.scalar(
        select(func.coalesce(func.sum(usage.tokens_in + usage.tokens_out), 0)).where(
            usage.created_at >= month
        )
    )
    won_this_month = await count(deal.id, deal.stage == "closed_won", deal.last_activity_at >= month)
    spend = growth.monthly_marketing_spend_inr + float(cost or 0) * growth.usd_to_inr

    return {
        "total_leads": await count(lead.id),
        "qualified_leads": await count(lead.id, lead.status.in_(_QUALIFIED_ON)),
        "emails_sent": sent,
        "replies": await count(message.id, *replied_where),
        "positive_responses": await count(func.distinct(message.lead_id), message.category == "interested"),
        "reply_rate": round(100 * replied_leads / contacted, 1) if contacted else None,
        "demos_scheduled": await count(deal.id, deal.demo_at.is_not(None), deal.stage == "demo_scheduled"),
        "active_opportunities": sum(stages.get(s, 0) for s in active),
        "pipeline_value_inr": int(pipeline or 0),
        "customers_acquired": stages.get("closed_won", 0),
        "mrr_inr": int(mrr or 0),
        "cac_inr": round(spend / won_this_month) if won_this_month else None,
        "ai_cost_usd_month": round(float(cost or 0), 4),
        "ai_tokens_month": int(tokens or 0),
        "ai_calls_without_price": unpriced,
        "pipeline_by_stage": {s: stages.get(s, 0) for s in STAGES},
    }


async def day_counts(session: AsyncSession, since: datetime) -> dict[str, int]:
    """What happened since a moment, for the daily report."""

    async def count(column: Any, *where: Any) -> int:
        return int(await session.scalar(select(func.count(column)).where(*where)) or 0)

    lead, message = GrowthLeadModel, GrowthMessageModel
    return {
        "new_leads": await count(lead.id, lead.created_at >= since),
        "qualified": await count(lead.id, lead.created_at >= since, lead.status.in_(_QUALIFIED_ON)),
        "emails_sent": await count(message.id, message.direction == "outbound", message.sent_at >= since),
        "responses": await count(message.id, message.direction == "inbound", message.created_at >= since),
        "interested": await count(message.id, message.category == "interested", message.created_at >= since),
        "demos_booked": await count(
            GrowthActivityModel.id,
            GrowthActivityModel.kind == "demo_approved",
            GrowthActivityModel.created_at >= since,
        ),
        "agent_failures": await count(
            GrowthExecutionModel.id,
            GrowthExecutionModel.status == "failed",
            GrowthExecutionModel.started_at >= since,
        ),
    }
