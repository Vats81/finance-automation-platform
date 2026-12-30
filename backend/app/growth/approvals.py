"""What approving or rejecting actually does. Every decision is written to the audit log."""

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.growth.core import activity, audit
from app.growth.models import (
    GrowthApprovalModel,
    GrowthDocumentModel,
    GrowthLeadModel,
    GrowthMessageModel,
    GrowthOpportunityModel,
    GrowthTaskModel,
)


class AlreadyDecided(Exception):
    pass


async def decide(
    session: AsyncSession,
    approval: GrowthApprovalModel,
    *,
    approve: bool,
    actor: str,
    now: datetime,
    body: str | None = None,
    note: str = "",
) -> None:
    if approval.status != "pending":
        raise AlreadyDecided("This was already decided.")
    edited = body is not None and body.strip() != "" and body != approval.body
    if edited and body is not None:
        approval.body = body
    approval.status = "approved" if approve else "rejected"
    approval.decided_by, approval.decided_at, approval.note = actor, now, note[:1000]

    if approval.kind in ("email", "reply"):
        message = await session.get(GrowthMessageModel, approval.ref_id)
        if message and message.status in ("pending_approval", "draft"):
            message.body = approval.body
            message.status = "approved" if approve else "cancelled"
    elif approval.kind in ("proposal", "quotation", "discount"):
        document = await session.get(GrowthDocumentModel, approval.ref_id)
        if document:
            document.body = approval.body
            document.status = "approved" if approve else "rejected"
    elif approval.kind == "demo_invite":
        deal = await session.get(GrowthOpportunityModel, approval.ref_id)
        if deal:
            deal.demo_event = "pending" if approve else ""
            if approve:
                lead = await session.get(GrowthLeadModel, deal.lead_id)
                activity(session, lead.id if lead else None, "demo_approved", actor)
    elif approval.kind == "ai_cost":
        task = await session.get(GrowthTaskModel, approval.ref_id)
        if task and task.status == "waiting_approval":
            if approve:
                task.payload = {**task.payload, "cost_approved": True, "manual": True}
                task.status, task.run_after, task.attempts = "queued", now, 0
            else:
                task.status, task.finished_at = "cancelled", now
    audit(session, actor, f"approval_{approval.status}", str(approval.id), kind=approval.kind, edited=edited)
