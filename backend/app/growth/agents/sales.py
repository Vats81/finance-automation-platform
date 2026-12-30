"""Helps turn interested prospects into customers, without ever speaking for the owner.

Prices come only from the published service price list. Every reply, proposal, quotation and discount
waits for approval. Only the owner closes a deal.
"""

import re
import uuid
from datetime import datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.growth.ai import AiError, untrusted
from app.growth.core import activity, add_action, knowledge, request_approval
from app.growth.domain.rules import IST, NEXT_ACTION, money_amounts
from app.growth.engine import Context
from app.growth.models import (
    GrowthCompanyModel,
    GrowthDocumentModel,
    GrowthLeadModel,
    GrowthMessageModel,
    GrowthOpportunityModel,
)
from app.services_crm.infrastructure.models import ServiceOfferingModel

_OPEN = ("replied", "qualified", "demo_scheduled", "demo_completed", "proposal_sent", "negotiation")
_PROMISES = re.compile(
    r"\b(discount|guarantee[ds]?|refund|free of cost|we will deliver|no charge|contract)\b", re.I
)


class Reading(BaseModel):
    budget: str
    authority: str
    need: str
    timeline: str
    reply: str


async def approved_prices(session: AsyncSession) -> list[ServiceOfferingModel]:
    query = select(ServiceOfferingModel).where(ServiceOfferingModel.is_published.is_(True))
    return list((await session.execute(query.order_by(ServiceOfferingModel.position))).scalars())


def draft_is_safe(text: str, prices: list[ServiceOfferingModel]) -> bool:
    """An AI draft may quote only approved starting prices and may promise nothing."""
    return not _PROMISES.search(text) and money_amounts(text) <= {p.starting_price_inr for p in prices}


def recommend_plan(segment: str) -> str:
    if segment == "firm":
        return "Firm plan: Free (2 client books), Growth (15) or Practice (50). Free during the private beta."
    if segment == "shop":
        return "Business workspace. Free during the private beta."
    return "A fixed-scope Finverlo service project, priced from the published list."


def _template_reply(name: str, sender: str) -> str:
    return (
        f"Hello {name},\n\nThank you for your reply. To suggest the right next step, could you tell me:\n\n"
        "- what you most want to stop doing by hand,\n- who else would be involved in deciding, and\n"
        "- when you would like it working?\n\nIf you like, I can also show you a short demonstration. "
        f"Which day and time suit you?\n\n{sender}\nFinverlo · www.finverlo.com"
    )


async def respond(ctx: Context) -> str:
    message = await ctx.session.get(GrowthMessageModel, uuid.UUID(ctx.task.payload["message_id"]))
    if message is None:
        return "The reply no longer exists."
    lead = await ctx.session.get(GrowthLeadModel, message.lead_id)
    assert lead is not None
    query = select(GrowthOpportunityModel).where(GrowthOpportunityModel.lead_id == lead.id)
    opportunity = (await ctx.session.execute(query)).scalar_one_or_none()
    if opportunity is None:
        return "There is no open opportunity for this lead."
    name = lead.contact_name or "there"
    draft = _template_reply(name, ctx.growth.sender_name)

    if ctx.ai.available:
        prices = await approved_prices(ctx.session)
        price_list = "\n".join(f"{p.name}: from ₹{p.starting_price_inr} ({p.timeline})" for p in prices)
        system = (
            "You draft replies for a small software company, for the owner to approve. For budget, "
            "authority, need and timeline, copy the exact words from the prospect's message, or leave empty. "
            "In the reply: use only the capabilities and prices given below; offer no discount; make no "
            "promise or commitment; ask at most three questions; sign as the sender.\n"
            f"Sender: {ctx.growth.sender_name}\nApproved prices:\n{price_list}\n"
            + await knowledge(
                ctx.session, "product", "feature", "pricing", "objection", "feedback", "template"
            )
        )
        try:
            reading = await ctx.ai.structured(system, untrusted(message.body), Reading)
        except AiError as exc:
            ctx.step(f"AI draft skipped: {exc}")
        else:
            stated = dict(opportunity.requirements)
            for key in ("budget", "authority", "need", "timeline"):
                value = getattr(reading, key).strip()
                if value and value.lower() in message.body.lower():
                    stated[key] = value[:300]
            opportunity.requirements = stated
            if reading.reply.strip() and draft_is_safe(reading.reply, prices):
                draft = reading.reply.strip()
            else:
                ctx.step("The AI draft mentioned a price or promise that is not approved, so it was not used")

    key = f"reply:{message.id}"
    if await ctx.session.scalar(
        select(GrowthMessageModel.id).where(GrowthMessageModel.idempotency_key == key)
    ):
        return "A reply is already drafted."
    reply = GrowthMessageModel(
        lead_id=lead.id,
        subject=f"Re: {message.subject.removeprefix('Re: ') or 'your reply'}"[:300],
        body=draft,
        status="pending_approval",
        idempotency_key=key,
        created_at=ctx.now,
    )
    ctx.session.add(reply)
    await ctx.session.flush()
    await request_approval(
        ctx.session,
        kind="reply",
        ref_id=reply.id,
        title=f"Reply to {lead.email}",
        body=draft,
        requested_by="sales",
        payload={"to": lead.email, "their_message": message.body[:1500]},
    )
    opportunity.next_action = "Approve the drafted reply"
    opportunity.last_activity_at = ctx.now
    activity(ctx.session, lead.id, "reply_drafted", "sales")
    return f"Drafted a reply to {lead.email}; it is waiting for your approval."


async def review(ctx: Context) -> str:
    """Flags deals that have gone quiet and fills in the next step."""
    days = int(ctx.agent.config.get("stalled_after_days", 7))
    query = select(GrowthOpportunityModel).where(GrowthOpportunityModel.stage.in_(_OPEN))
    stalled = 0
    open_deals = list((await ctx.session.execute(query)).scalars())
    for deal in open_deals:
        lead = await ctx.session.get(GrowthLeadModel, deal.lead_id)
        assert lead is not None
        if not deal.next_action:
            deal.next_action = NEXT_ACTION[deal.stage]
        if deal.last_activity_at < ctx.now - timedelta(days=days):
            stalled += 1
            await add_action(
                ctx.session,
                key=f"stalled:{deal.id}:{deal.stage}",
                title=f"{lead.email} has gone quiet",
                detail=f"In {deal.stage.replace('_', ' ')} for over {days} days. {deal.next_action}",
                priority=2,
                source="sales",
            )
    return f"Checked {len(open_deals)} open deals; {stalled} have gone quiet."


# ------------------------------------------------------------------ documents, from approved information


async def make_document(
    session: AsyncSession,
    deal: GrowthOpportunityModel,
    *,
    kind: str,
    slugs: list[str],
    discount_pct: int,
    sender: str,
    now: datetime,
) -> GrowthDocumentModel:
    lead = await session.get(GrowthLeadModel, deal.lead_id)
    assert lead is not None
    company = await session.get(GrowthCompanyModel, lead.company_id) if lead.company_id else None
    client = company.name if company else lead.email
    need = deal.requirements.get("need") or ", ".join(lead.pain_points) or "to be confirmed with you"
    chosen = [p for p in await approved_prices(session) if p.slug in slugs]

    if kind == "agenda":
        title = f"Demonstration agenda: {client}"
        when = (
            deal.demo_at.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
            if deal.demo_at
            else "to be agreed"
        )
        body = (
            f"{title}\nWhen: {when}\n\n1. What takes the most time today ({need}) - 5 min\n"
            "2. Walk through Finverlo on sample data (made-up figures) - 15 min\n"
            "3. Your questions - 5 min\n4. Scope, price range and next step - 5 min\n\n"
            f"Suggested plan: {recommend_plan(lead.segment)}"
        )
        amount, discount_pct = 0, 0
    else:
        if not chosen:
            raise ValueError("Choose at least one published service to price.")
        listed = sum(p.starting_price_inr for p in chosen)
        amount = round(listed * (100 - discount_pct) / 100)
        title = f"{'Quotation' if kind == 'quotation' else 'Proposal'}: {client}"
        lines = [f"- {p.name}: from ₹{p.starting_price_inr:,} (usually {p.timeline})" for p in chosen]
        offer = f"\nDiscount: {discount_pct}%" if discount_pct else ""
        intro = (
            f"{title}\nDate: {now.astimezone(IST):%d %b %Y}\nPrepared for: {lead.contact_name or client}\n"
        )
        body = (
            f"{intro}\n"
            + (f"What you told us you need: {need}\n\n" if kind == "proposal" else "")
            + "\n".join(lines)
            + f"{offer}\nEstimated total: from ₹{amount:,}\n\n"
            "These are starting prices. The written scope and final price are agreed before any work starts, "
            f"and this is an estimate, not a contract.\n\n{sender}\nFinverlo · www.finverlo.com"
        )

    document = GrowthDocumentModel(
        opportunity_id=deal.id,
        kind=kind,
        title=title[:200],
        body=body,
        amount_inr=amount,
        discount_pct=discount_pct,
        status="draft" if kind == "agenda" else "pending_approval",
        created_at=now,
    )
    session.add(document)
    await session.flush()
    if kind != "agenda":
        await request_approval(
            session,
            kind="discount" if discount_pct else kind,
            ref_id=document.id,
            title=f"{title}" + (f" with {discount_pct}% discount" if discount_pct else ""),
            body=body,
            requested_by="sales",
            payload={"to": lead.email, "amount_inr": amount},
        )
        if not deal.value_inr:
            deal.value_inr = amount
    deal.last_activity_at = now
    activity(session, lead.id, f"{kind}_drafted", "sales", title)
    return document
