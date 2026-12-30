"""Writes the emails, hands them to the mail connector one by one, and reads what comes back.

Nothing is sent unless the agent is on, its mode allows it, the sending account is on the required
domain, it is a sending day and hour, and the day's limit is not used up.
"""

import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.growth.ai import AiError, untrusted
from app.growth.core import activity, add_action, is_suppressed, knowledge, request_approval, suppress
from app.growth.domain.rules import (
    CLOSED,
    DEFAULT_TEMPLATES,
    FREE_MAIL,
    NEXT_ACTION,
    STAGES,
    add_business_days,
    classify_reply,
    clean_line,
    clock_time,
    compose,
    domain_of,
    ist,
    own_words,
    start_of_day,
    with_opt_out,
)
from app.growth.engine import Context, enqueue
from app.growth.models import (
    GrowthAgentModel,
    GrowthApprovalModel,
    GrowthCampaignModel,
    GrowthCompanyModel,
    GrowthLeadModel,
    GrowthMessageModel,
    GrowthOpportunityModel,
    GrowthTemplateModel,
)
from app.growth.settings import GrowthSettings

UNSENT = ("draft", "pending_approval", "approved")
_STOPPED = ("interested", "not_interested", "later", "replied", "opted_out", "bounced", "customer")


async def ensure_templates(session: AsyncSession) -> list[GrowthTemplateModel]:
    templates = list((await session.execute(select(GrowthTemplateModel))).scalars())
    have = {(t.segment, t.step) for t in templates}
    missing = [GrowthTemplateModel(**t) for t in DEFAULT_TEMPLATES if (t["segment"], t["step"]) not in have]
    if missing:  # templates are only ever switched off, never deleted, so this fills gaps once
        session.add_all(missing)
        await session.flush()
    return [*templates, *missing]


def pick_template(
    templates: list[GrowthTemplateModel], segment: str, step: int, lead_id: uuid.UUID
) -> GrowthTemplateModel | None:
    """Several templates for one segment and step are shared out between leads."""
    options = sorted(
        (t for t in templates if t.active and t.segment == segment and t.step == step),
        key=lambda t: str(t.id),
    )
    if not options:
        return None
    return options[int(hashlib.sha256(lead_id.bytes).hexdigest(), 16) % len(options)]


async def _messages(session: AsyncSession, lead_id: uuid.UUID) -> list[GrowthMessageModel]:
    query = select(GrowthMessageModel).where(GrowthMessageModel.lead_id == lead_id)
    return list((await session.execute(query.order_by(GrowthMessageModel.created_at))).scalars())


def follow_up_step(messages: list[GrowthMessageModel], growth: GrowthSettings, now: datetime) -> int | None:
    """Which follow-up is due now: 1, 2 or none. Days count from the first email, weekends excluded."""
    sent = {m.step: m for m in messages if m.direction == "outbound" and m.step is not None}
    first = sent.get(0)
    if not first or first.status != "sent" or not first.sent_at:
        return None
    replies = [m for m in messages if m.direction == "inbound"]
    if any(m.category != "out_of_office" for m in replies):
        return None
    for step, days in ((1, growth.follow_up_1_days), (2, growth.follow_up_2_days)):
        if step > growth.max_follow_ups:
            return None
        previous = sent.get(step - 1)
        if step in sent:
            continue
        if not previous or previous.status != "sent" or not previous.sent_at:
            return None
        due = add_business_days(ist(first.sent_at).date(), days)
        due = max(due, add_business_days(ist(previous.sent_at).date(), 1))
        if replies:  # they were away: wait a week after the auto-reply
            due = max(due, add_business_days(ist(replies[-1].created_at).date(), 5))
        return step if ist(now).date() >= due else None
    return None


async def _recently_written_colleague(session: AsyncSession, lead: GrowthLeadModel, now: datetime) -> bool:
    domain = domain_of(lead.email)
    if domain in FREE_MAIL:
        return False
    query = (
        select(GrowthMessageModel.id)
        .join(GrowthLeadModel, GrowthLeadModel.id == GrowthMessageModel.lead_id)
        .where(
            GrowthLeadModel.email.endswith("@" + domain, autoescape=True),
            GrowthLeadModel.id != lead.id,
            GrowthMessageModel.direction == "outbound",
            GrowthMessageModel.created_at >= now - timedelta(days=30),
        )
    )
    return (await session.execute(query.limit(1))).first() is not None


async def _opening(ctx: Context, lead: GrowthLeadModel, company: str) -> str:
    if not (ctx.agent.config.get("personalise") and lead.context and ctx.ai.available):
        return ""
    system = (
        "Write one plain sentence that opens a business email, based only on the facts given. No greeting, "
        "no numbers, no links, no praise you cannot support. Reply NONE if the facts are not enough.\n"
        + await knowledge(ctx.session, "feedback", "template", "strategy")
    )
    try:
        return clean_line(await ctx.ai.complete(system, untrusted(f"{company}\n{lead.context}", 1500)))
    except AiError as exc:
        ctx.step(f"Personalisation skipped: {exc}")
        return ""


async def draft_email(
    ctx: Context,
    lead: GrowthLeadModel,
    step: int,
    templates: list[GrowthTemplateModel],
    earlier_subject: str = "",
) -> GrowthMessageModel | None:
    template = pick_template(templates, lead.segment, step, lead.id)
    if template is None:
        ctx.step(f"No active template for {lead.segment}, step {step}")
        return None
    company = await ctx.session.get(GrowthCompanyModel, lead.company_id) if lead.company_id else None
    name = lead.contact_name or (company.name if company and company.name != company.domain else "")
    opening = await _opening(ctx, lead, name) if step == 0 else ""
    campaign = (
        (
            await ctx.session.execute(
                select(GrowthCampaignModel)
                .where(
                    GrowthCampaignModel.status == "active",
                    GrowthCampaignModel.segment.in_([lead.segment, ""]),
                )
                .order_by(GrowthCampaignModel.segment.desc(), GrowthCampaignModel.created_at.desc())
            )
        )
        .scalars()
        .first()
    )
    status = {"autonomous": "approved", "approval": "pending_approval"}.get(ctx.agent.mode, "draft")
    message = GrowthMessageModel(
        lead_id=lead.id,
        campaign_id=campaign.id if campaign else None,
        step=step,
        template_id=template.id,
        subject=compose(template.subject, name=name, sender=ctx.growth.sender_name, subject=earlier_subject)[
            :300
        ],
        body=compose(template.body, name=name, sender=ctx.growth.sender_name, opening=opening),
        status=status,
        idempotency_key=f"{lead.id}:{step}",
        created_at=ctx.now,
    )
    ctx.session.add(message)
    await ctx.session.flush()
    if status == "pending_approval":
        await request_approval(
            ctx.session,
            kind="email",
            ref_id=message.id,
            title=f"Email to {lead.email}: {message.subject}",
            body=message.body,
            requested_by="outreach",
            payload={"to": lead.email, "subject": message.subject},
        )
    return message


async def prepare(ctx: Context) -> str:
    """Follow-ups that are due first, then new qualified leads, up to the daily limit."""
    templates = await ensure_templates(ctx.session)
    waiting = await ctx.session.scalar(
        select(func.count(GrowthMessageModel.id)).where(
            GrowthMessageModel.direction == "outbound", GrowthMessageModel.status.in_(UNSENT)
        )
    )
    room = max(0, ctx.growth.daily_send_limit - (waiting or 0))
    if room == 0:
        return f"{waiting} emails are already waiting, so nothing new was written."
    made = {"follow_up": 0, "first": 0}

    contacted = select(GrowthLeadModel).where(GrowthLeadModel.status == "contacted")
    for lead in (await ctx.session.execute(contacted.order_by(GrowthLeadModel.created_at))).scalars():
        if room == 0:
            break
        messages = await _messages(ctx.session, lead.id)
        step = follow_up_step(messages, ctx.growth, ctx.now)
        if step is None or await is_suppressed(ctx.session, lead.email):
            continue
        if await draft_email(ctx, lead, step, templates, earlier_subject=messages[0].subject):
            made["follow_up"] += 1
            room -= 1

    fresh = select(GrowthLeadModel).where(GrowthLeadModel.status == "qualified")
    segments = set(
        (
            await ctx.session.execute(
                select(GrowthCampaignModel.segment).where(GrowthCampaignModel.status == "paused")
            )
        ).scalars()
    )
    order = (GrowthLeadModel.score.desc(), GrowthLeadModel.created_at)
    skipped = 0
    for lead in (await ctx.session.execute(fresh.order_by(*order).limit(500))).scalars():
        if room == 0:
            break
        if lead.segment in segments or await is_suppressed(ctx.session, lead.email):
            continue
        if await _messages(ctx.session, lead.id):
            continue  # already written to, or drafted
        if await _recently_written_colleague(ctx.session, lead, ctx.now):
            skipped += 1
            continue
        if await draft_email(ctx, lead, 0, templates):
            made["first"] += 1
            room -= 1

    ctx.step(
        f"Wrote {made['first']} first emails and {made['follow_up']} follow-ups in {ctx.agent.mode} mode"
    )
    note = f" {skipped} held back: a colleague was written to recently." if skipped else ""
    written = f"{made['first']} first emails and {made['follow_up']} follow-ups written"
    return f"{written} ({ctx.agent.mode} mode).{note}"


# ------------------------------------------------------------------ sending, through the connector


def sender_problem(growth: GrowthSettings, account: str) -> str:
    domain = growth.sender_domain.strip().lower().lstrip("@")
    if domain and not account.lower().endswith("@" + domain):
        who = account or "an account it did not report"
        return f"Sending is set to @{domain} addresses only, and the mail connector is signed in as {who}."
    return ""


async def next_batch(
    session: AsyncSession,
    growth: GrowthSettings,
    agent: GrowthAgentModel,
    account: str,
    now: datetime,
    site: str,
) -> tuple[list[dict], str]:
    """Claims the emails to send now. Each is claimed once, so two runs cannot send it twice."""
    if growth.emergency_stop:
        return [], "The emergency stop is on."
    if not agent.enabled:
        return [], "The Outreach Agent is switched off."
    problem = sender_problem(growth, account)
    if problem:
        await add_action(
            session,
            key=f"sender:{ist(now).date()}",
            title="Fix the sending account",
            detail=problem,
            priority=1,
            source="outreach",
        )
        return [], problem
    local = ist(now)
    in_window = local.weekday() in growth.send_days and local.time() >= clock_time(growth.send_time)

    sent_today = await session.scalar(
        select(func.count(GrowthMessageModel.id)).where(
            GrowthMessageModel.direction == "outbound", GrowthMessageModel.claimed_at >= start_of_day(now)
        )
    )
    # at most 20 a call: the connector spaces them out and has a time limit per run
    room = min(20, max(0, growth.daily_send_limit - (sent_today or 0)))
    if room == 0:
        return [], "Today's sending limit is used up."

    query = select(GrowthMessageModel).where(
        GrowthMessageModel.direction == "outbound", GrowthMessageModel.status == "approved"
    )
    queue = list((await session.execute(query.order_by(GrowthMessageModel.created_at))).scalars())
    # replies first, then follow-ups, then new contacts
    queue.sort(key=lambda m: (0 if m.step is None else 1 if m.step > 0 else 2, m.created_at))
    batch: list[dict] = []
    for message in queue:
        if len(batch) >= room:
            break
        if message.scheduled_for:
            if message.scheduled_for > now:
                continue
        elif message.step is not None:
            # campaign emails follow the sending days, hour and mode; an approved reply does not wait
            if not in_window or agent.mode == "draft":
                continue
        lead = await session.get(GrowthLeadModel, message.lead_id)
        assert lead is not None
        stopped = message.step is not None and lead.status in _STOPPED
        if stopped or await is_suppressed(session, lead.email):
            message.status = "cancelled"
            continue
        message.status = "claimed"
        message.claimed_at = now
        url = f"{site.rstrip('/')}/unsubscribe?t={lead.unsubscribe_token}"
        batch.append(
            {
                "id": str(message.id),
                "to": lead.email,
                "subject": message.subject,
                "body": with_opt_out(message.body, url),
                "follow_up": bool(message.step),
                "reply": message.step is None,
                "unsubscribe_url": url,
            }
        )
    note = "" if batch else "Nothing is due to be sent."
    return batch, note


async def _opportunity(session: AsyncSession, lead: GrowthLeadModel, stage: str, now: datetime) -> None:
    """Creates the pipeline card, or moves it forward. It never moves back, and closed stays closed."""
    query = select(GrowthOpportunityModel).where(GrowthOpportunityModel.lead_id == lead.id)
    found = (await session.execute(query)).scalar_one_or_none()
    if found is None:
        found = GrowthOpportunityModel(
            lead_id=lead.id, stage=stage, created_at=now, last_activity_at=now, next_action=NEXT_ACTION[stage]
        )
        session.add(found)
        await session.flush()
        return
    found.last_activity_at = now
    if found.stage not in CLOSED and (stage in CLOSED or STAGES.index(stage) > STAGES.index(found.stage)):
        found.stage = stage
        found.next_action = NEXT_ACTION[stage]


async def cancel_unsent(session: AsyncSession, lead_id: uuid.UUID) -> None:
    for message in await _messages(session, lead_id):
        if message.direction != "outbound" or message.status not in UNSENT:
            continue
        message.status = "cancelled"
        # and nothing is left in the Approval Center asking about an email that will not go
        query = select(GrowthApprovalModel).where(
            GrowthApprovalModel.ref_id == message.id, GrowthApprovalModel.status == "pending"
        )
        for approval in (await session.execute(query)).scalars():
            approval.status, approval.decided_by = "rejected", "system"
            approval.decided_at = datetime.now(timezone.utc)
            approval.note = "The email was cancelled."


async def record_sent(
    session: AsyncSession, message_id: uuid.UUID, outcome: str, error: str, now: datetime
) -> bool:
    """outcome: sent, already_written (the mailbox shows an earlier email), bounced or failed."""
    message = await session.get(GrowthMessageModel, message_id)
    if message is None or message.status != "claimed":
        return False
    lead = await session.get(GrowthLeadModel, message.lead_id)
    assert lead is not None
    if outcome in ("sent", "already_written"):
        message.status = "sent" if outcome == "sent" else "skipped"
        message.sent_at = now
        if outcome == "already_written" and message.step == 0:
            # sent before, from the same mailbox: keep the date so no follow-up goes out on a guess
            lead.status = "contacted"
        elif lead.status in ("new", "qualified"):
            lead.status = "contacted"
        if message.step is not None:
            await _opportunity(session, lead, "contacted", now)
        activity(
            session,
            lead.id,
            "email_sent" if outcome == "sent" else "email_skipped",
            "connector",
            message.subject,
        )
    else:
        message.status = "bounced" if outcome == "bounced" else "failed"
        message.error = error[:300]
        if outcome == "bounced":
            await _bounce(session, lead, now)
        activity(session, lead.id, f"email_{message.status}", "connector", error)
    return True


async def _bounce(session: AsyncSession, lead: GrowthLeadModel, now: datetime) -> None:
    lead.status = "bounced"
    lead.email_status = "bounced"
    await suppress(session, lead.email, "The address bounced")
    await cancel_unsent(session, lead.id)


async def opt_out(session: AsyncSession, lead: GrowthLeadModel, why: str, now: datetime) -> None:
    lead.status = "opted_out"
    await suppress(session, lead.email, why)
    await cancel_unsent(session, lead.id)
    query = select(GrowthOpportunityModel).where(GrowthOpportunityModel.lead_id == lead.id)
    found = (await session.execute(query)).scalar_one_or_none()
    if found and found.stage not in CLOSED:
        found.stage, found.lost_reason, found.next_action = "closed_lost", "Asked not to be contacted", ""
    activity(session, lead.id, "opted_out", "prospect", why)


async def waiting_for_reply(session: AsyncSession, now: datetime) -> list[str]:
    query = select(GrowthLeadModel.email).where(
        GrowthLeadModel.status.in_(["contacted", "replied", "interested", "later"]),
        GrowthLeadModel.updated_at >= now - timedelta(days=90),
    )
    return list((await session.execute(query.limit(500))).scalars())


async def receive(
    session: AsyncSession,
    growth: GrowthSettings,
    *,
    email: str,
    kind: str,
    subject: str = "",
    text: str = "",
    external_id: str = "",
    now: datetime,
    ai_category: str | None = None,
) -> str | None:
    """A reply or bounce seen by the connector. Returns its category, or None if unknown or seen before."""
    lead = (
        await session.execute(select(GrowthLeadModel).where(GrowthLeadModel.email == email.strip().lower()))
    ).scalar_one_or_none()
    if lead is None:
        return None
    if kind == "bounced":
        for message in await _messages(session, lead.id):
            if message.direction == "outbound" and message.status == "sent":
                message.status = "bounced"
        await _bounce(session, lead, now)
        activity(session, lead.id, "email_bounced", "connector")
        return "bounced"

    words = own_words(text)
    fingerprint = external_id or hashlib.sha256(f"{kind}|{words}".encode()).hexdigest()
    key = f"in:{lead.id}:{fingerprint}"[:200]
    if await session.scalar(select(GrowthMessageModel.id).where(GrowthMessageModel.idempotency_key == key)):
        return None
    if kind == "opted_out":
        category = "opt_out"
    elif not words:
        category = "manual_review"
    else:
        category = classify_reply(text)
        if category == "manual_review" and ai_category:
            category = ai_category
    message = GrowthMessageModel(
        lead_id=lead.id,
        direction="inbound",
        subject=subject[:300],
        body=words[:5000],
        status="received",
        category=category,
        idempotency_key=key,
        created_at=now,
    )
    session.add(message)
    await session.flush()
    activity(session, lead.id, "reply_received", "prospect", f"{category}: {words[:300]}")

    if category == "out_of_office":
        return category
    if category == "opt_out":
        await opt_out(session, lead, "Asked to stop by email", now)
        return category
    await cancel_unsent(session, lead.id)  # they answered: no more follow-ups
    if category == "interested":
        lead.status = "interested"
        await _opportunity(session, lead, "replied", now)
        await add_action(
            session,
            key=f"reply:{message.id}",
            title=f"Answer {lead.email}: they are interested",
            priority=1,
            source="outreach",
            detail=words[:500],
        )
        await enqueue(
            session,
            "sales",
            "respond",
            f"sales:respond:{message.id}",
            payload={"message_id": str(message.id)},
            depth=1,
            now=now,
        )
    elif category == "not_interested":
        lead.status = "not_interested"
        await _opportunity(session, lead, "closed_lost", now)
    elif category == "follow_up_later":
        lead.status = "later"
        await _opportunity(session, lead, "replied", now)
        await add_action(
            session,
            key=f"later:{message.id}",
            title=f"Come back to {lead.email} later",
            priority=3,
            source="outreach",
            detail=words[:500],
        )
    else:
        lead.status = "replied"
        await _opportunity(session, lead, "replied", now)
        await add_action(
            session,
            key=f"reply:{message.id}",
            title=f"Read the reply from {lead.email}",
            priority=2,
            source="outreach",
            detail=words[:500],
        )
    return category
