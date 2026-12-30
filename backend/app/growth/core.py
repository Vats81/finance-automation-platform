"""Small things every part of the Growth Center does: audit, history, approvals, suppression, knowledge."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.growth.models import (
    GrowthActionModel,
    GrowthActivityModel,
    GrowthApprovalModel,
    GrowthAuditModel,
    GrowthMemoryModel,
    GrowthSuppressionModel,
)

KNOWLEDGE_CATEGORIES = (
    "product",
    "feature",
    "pricing",
    "target_profile",
    "company",
    "lead_research",
    "communication",
    "requirement",
    "objection",
    "template",
    "competitor",
    "strategy",
    "feedback",
)


def audit(session: AsyncSession, actor: str, action: str, ref: str = "", **detail: Any) -> None:
    session.add(GrowthAuditModel(actor=actor, action=action, ref=ref[:100], detail=detail))


def activity(
    session: AsyncSession, lead_id: uuid.UUID | None, kind: str, actor: str, detail: str = ""
) -> None:
    session.add(GrowthActivityModel(lead_id=lead_id, kind=kind, actor=actor, detail=detail[:1000]))


async def request_approval(
    session: AsyncSession,
    *,
    kind: str,
    ref_id: uuid.UUID | None,
    title: str,
    requested_by: str,
    body: str = "",
    payload: dict | None = None,
) -> GrowthApprovalModel:
    """Asking twice about the same thing gives back the question already waiting."""
    existing = (
        (
            await session.execute(
                select(GrowthApprovalModel).where(
                    GrowthApprovalModel.kind == kind,
                    GrowthApprovalModel.ref_id == ref_id,
                    GrowthApprovalModel.status == "pending",
                )
            )
        )
        .scalars()
        .first()
    )
    if existing:
        return existing
    approval = GrowthApprovalModel(
        kind=kind,
        ref_id=ref_id,
        title=title[:300],
        body=body,
        payload=payload or {},
        requested_by=requested_by,
    )
    session.add(approval)
    await session.flush()
    return approval


async def add_action(
    session: AsyncSession, *, key: str, title: str, source: str, priority: int = 3, detail: str = ""
) -> None:
    """A to-do appears once per key; finishing it stops it coming back for the same thing."""
    found = await session.scalar(
        select(GrowthActionModel.id).where(GrowthActionModel.dedupe_key == key[:200])
    )
    if not found:
        session.add(
            GrowthActionModel(
                dedupe_key=key[:200],
                title=title[:300],
                detail=detail[:1000],
                priority=priority,
                source=source,
            )
        )
        await session.flush()


async def is_suppressed(session: AsyncSession, email: str) -> bool:
    email = email.lower()
    values = [email, "@" + email.rsplit("@", 1)[-1]]
    query = select(GrowthSuppressionModel.id).where(GrowthSuppressionModel.value.in_(values))
    return (await session.execute(query)).first() is not None


async def suppress(session: AsyncSession, value: str, reason: str) -> None:
    value = value.strip().lower()
    found = await session.scalar(
        select(GrowthSuppressionModel.id).where(GrowthSuppressionModel.value == value)
    )
    if value and not found:
        session.add(GrowthSuppressionModel(value=value, reason=reason[:200]))
        await session.flush()


async def knowledge(session: AsyncSession, *categories: str, limit: int = 3000) -> str:
    """Approved notes the agents may rely on, newest first, trimmed to a size that fits a prompt."""
    query = select(GrowthMemoryModel).where(
        GrowthMemoryModel.approved.is_(True), GrowthMemoryModel.category.in_(categories)
    )
    rows = (await session.execute(query.order_by(GrowthMemoryModel.created_at.desc()).limit(30))).scalars()
    return "\n".join(f"- {r.title}: {r.content}" for r in rows)[:limit]
