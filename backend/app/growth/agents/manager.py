"""Watches the numbers and the other agents, keeps a to-do list, and writes the reports.

It can ask the Lead Generation Agent for more leads. It cannot send, approve or change anything else.
"""

from datetime import datetime, timedelta

from sqlalchemy import delete, func, select

from app.bootstrap.container import get_email_sender
from app.growth.ai import AiError
from app.growth.core import add_action
from app.growth.domain.rules import ist, start_of_day
from app.growth.engine import Context
from app.growth.kpis import day_counts, kpis
from app.growth.models import (
    GrowthActionModel,
    GrowthAgentModel,
    GrowthApprovalModel,
    GrowthLeadModel,
    GrowthMessageModel,
    GrowthReportModel,
    GrowthResearchModel,
    GrowthTaskModel,
)


def _moment(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


async def _checks(ctx: Context, numbers: dict) -> None:
    session, now = ctx.session, ctx.now
    day = ist(now).date()
    pending = await session.scalar(
        select(func.count(GrowthApprovalModel.id)).where(GrowthApprovalModel.status == "pending")
    )
    if pending:
        await add_action(
            session,
            key=f"approvals:{day}",
            title=f"Decide {pending} waiting approvals",
            priority=1,
            source="business_manager",
        )
    agents = {a.key: a for a in (await session.execute(select(GrowthAgentModel))).scalars()}
    outreach = agents.get("outreach")
    if outreach and outreach.enabled and outreach.mode != "draft":
        seen = _moment(ctx.growth.connector_seen_at)
        if seen is None or seen < now - timedelta(hours=24):
            await add_action(
                session,
                key=f"connector:{day}",
                title="The mail connector has not checked in for a day",
                detail="No email can go out until the Gmail script runs. See Integrations.",
                priority=1,
                source="business_manager",
            )
    drafts = await session.scalar(
        select(func.count(GrowthMessageModel.id)).where(GrowthMessageModel.status == "draft")
    )
    if drafts:
        await add_action(
            session,
            key=f"drafts:{day}",
            title=f"Review {drafts} draft emails",
            priority=2,
            source="business_manager",
        )
    bounced = await session.scalar(
        select(func.count(GrowthLeadModel.id)).where(GrowthLeadModel.status == "bounced")
    )
    if numbers["emails_sent"] >= 20 and (bounced or 0) * 10 > numbers["emails_sent"]:
        await add_action(
            session,
            key=f"bounces:{day}",
            title="Too many addresses are bouncing",
            detail="Over one in ten bounce. Check the lead sources before sending more.",
            priority=1,
            source="business_manager",
        )
    if numbers["emails_sent"] >= 50 and (numbers["reply_rate"] or 0) < 2:
        await add_action(
            session,
            key=f"reply-rate:{ist(now).isocalendar().week}",
            title="Very few replies: change the wording",
            detail="Add a second template variation per segment and compare.",
            priority=2,
            source="business_manager",
        )


async def _ask_for_leads(ctx: Context) -> None:
    lead_agent = await ctx.session.get(GrowthAgentModel, "lead_generation")
    if not lead_agent or not lead_agent.enabled:
        return
    waiting = await ctx.session.scalar(
        select(func.count(GrowthLeadModel.id)).where(GrowthLeadModel.status == "qualified")
    )
    if (waiting or 0) >= int(ctx.agent.config.get("min_waiting_leads", 40)):
        return
    query = select(GrowthResearchModel).where(
        GrowthResearchModel.kind == "recommendation",
        GrowthResearchModel.subject == "industry",
        GrowthResearchModel.retrieved_at >= ctx.now - timedelta(days=8),
    )
    segment = (await ctx.session.execute(query.limit(1))).scalars().first()
    if segment:
        ctx.step(f"Market research suggests looking at {segment.title}")
    # market research names an industry; the queries the owner set are still the ones searched
    await ctx.hand_over("lead_generation", "discover", f"lead_generation:topup:{ist(ctx.now).date()}")


async def daily(ctx: Context) -> str:
    session, now = ctx.session, ctx.now
    since = start_of_day(now) - timedelta(days=1)
    numbers = await kpis(session, ctx.growth, now)
    counts = await day_counts(session, since)
    await _checks(ctx, numbers)
    await _ask_for_leads(ctx)

    actions = list(
        (
            await session.execute(
                select(GrowthActionModel)
                .where(GrowthActionModel.status == "open")
                .order_by(GrowthActionModel.priority, GrowthActionModel.created_at.desc())
                .limit(5)
            )
        ).scalars()
    )
    insights = list(
        (
            await session.execute(
                select(GrowthResearchModel)
                .where(
                    GrowthResearchModel.kind != "lead",
                    GrowthResearchModel.retrieved_at >= now - timedelta(days=7),
                )
                .order_by(GrowthResearchModel.retrieved_at.desc())
                .limit(3)
            )
        ).scalars()
    )
    pending = await session.scalar(
        select(func.count(GrowthApprovalModel.id)).where(GrowthApprovalModel.status == "pending")
    )
    queued = await session.scalar(
        select(func.count(GrowthTaskModel.id)).where(
            GrowthTaskModel.status.in_(["queued", "waiting_approval"])
        )
    )
    cost = f"${numbers['ai_cost_usd_month']:.2f} this month ({numbers['ai_tokens_month']:,} tokens)"
    if numbers["ai_calls_without_price"]:
        cost += f"; {numbers['ai_calls_without_price']} calls have no price entered"

    lines = [
        f"Since yesterday: {counts['new_leads']} new leads ({counts['qualified']} qualified), "
        f"{counts['emails_sent']} emails sent, {counts['responses']} responses, "
        f"{counts['interested']} interested, {counts['demos_booked']} demonstrations booked.",
        f"Pipeline: {numbers['active_opportunities']} active opportunities worth "
        f"₹{numbers['pipeline_value_inr']:,}. Customers: {numbers['customers_acquired']}.",
        f"Agents: {counts['agent_failures']} failures, {queued or 0} tasks waiting.",
        f"AI cost: {cost}.",
        f"Pending approvals: {pending or 0}.",
        "",
        "Market notes:",
        *([f"- {i.title}" for i in insights] or ["- None this week."]),
        "",
        "Top actions for today:",
        *([f"{n}. {a.title}" for n, a in enumerate(actions, 1)] or ["- Nothing needs you today."]),
    ]
    if ctx.ai.available:
        try:
            summary = await ctx.ai.complete(
                "Summarise this business report in three plain sentences. Use only its figures.",
                "\n".join(lines),
            )
            lines = ["Summary (written by AI):", summary.strip(), "", *lines]
        except AiError as exc:
            ctx.step(f"AI summary skipped: {exc}")

    today = ist(now).date()
    data = {**counts, **numbers}
    wanted = [("daily", f"daily:{today}", f"Daily report, {today:%d %b %Y}")]
    if today.weekday() == 0:
        wanted.append(("weekly", f"weekly:{today}", f"Weekly report, week to {today:%d %b %Y}"))
    for kind, key, title in wanted:
        body = list(lines)
        if kind == "weekly":
            week = await day_counts(session, start_of_day(now) - timedelta(days=7))
            summary = ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in week.items())
            body = [
                f"Last seven days: {summary}.",
                "",
                *lines,
            ]
        report = (
            await session.execute(select(GrowthReportModel).where(GrowthReportModel.key == key))
        ).scalar_one_or_none()
        first_time = report is None
        if report is None:
            session.add(
                GrowthReportModel(
                    key=key, kind=kind, title=title, body="\n".join(body), data=data, created_at=now
                )
            )
        else:
            report.body, report.data = "\n".join(body), data
        if first_time and ctx.growth.report_email:
            await get_email_sender().send(to=ctx.growth.report_email, subject=title, body="\n".join(body))
            ctx.step(f"Emailed the {kind} report to the report address")

    if ctx.growth.retention_days:
        old = now - timedelta(days=ctx.growth.retention_days)
        await session.execute(
            delete(GrowthTaskModel).where(GrowthTaskModel.created_at < old, GrowthTaskModel.id != ctx.task.id)
        )
    return f"Report written with {len(actions)} actions."
