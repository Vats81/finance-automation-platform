"""Tables for the AI Growth Center. Internal to Finverlo: nothing here is customer business data."""

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

# the first outreach agent's tables are kept (and so are still backed up and restored)
from app.outreach.infrastructure import models as _first_outreach  # noqa: F401
from app.shared.infrastructure.db.base import Base


# Much of what is stored here comes from websites, mailboxes and files. Postgres refuses text longer than
# its column and any NUL character, and one such value would fail a whole run, so both are cut on the way in.
class Fit(TypeDecorator):
    impl = String
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Any) -> str | None:
        return value.replace("\x00", "")[: getattr(self.impl_instance, "length", None)] if value else value


class FitText(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Any) -> str | None:
        return value.replace("\x00", "") if value else value


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _created(*, index: bool = False) -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=_now, nullable=False, index=index)


def _when() -> Mapped[datetime | None]:
    return mapped_column(DateTime(timezone=True), nullable=True)


def _ref(target: str, *, nullable: bool = True, ondelete: str = "SET NULL") -> Mapped[Any]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), nullable=nullable, index=True
    )


class GrowthSettingsModel(Base):
    """One row (id 1): send rules, budgets, emergency stop and other owner settings."""

    __tablename__ = "growth_settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class GrowthAgentModel(Base):
    __tablename__ = "growth_agents"
    key: Mapped[str] = mapped_column(Fit(40), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mode: Mapped[str] = mapped_column(Fit(20), default="draft", nullable=False)
    instructions: Mapped[str] = mapped_column(FitText, default="", nullable=False)
    provider: Mapped[str] = mapped_column(Fit(30), default="", nullable=False)
    model: Mapped[str] = mapped_column(Fit(120), default="", nullable=False)
    schedule: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    daily_run_limit: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    daily_token_limit: Mapped[int] = mapped_column(Integer, default=100_000, nullable=False)
    daily_budget_usd: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    last_run_at: Mapped[datetime | None] = _when()


class GrowthTaskModel(Base):
    __tablename__ = "growth_tasks"
    id: Mapped[uuid.UUID] = _id()
    agent_key: Mapped[str] = mapped_column(Fit(40), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(Fit(40), nullable=False)
    status: Mapped[str] = mapped_column(Fit(20), default="queued", nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Fit(1000), nullable=True)
    # one task per key, ever: stops a schedule slot or an event from running twice
    idempotency_key: Mapped[str] = mapped_column(Fit(200), unique=True, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    depth: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # agent-to-agent hops
    run_after: Mapped[datetime] = _created()
    locked_until: Mapped[datetime | None] = _when()
    created_at: Mapped[datetime] = _created(index=True)
    finished_at: Mapped[datetime | None] = _when()


class GrowthExecutionModel(Base):
    """One attempt at a task, with its timeline."""

    __tablename__ = "growth_executions"
    id: Mapped[uuid.UUID] = _id()
    task_id: Mapped[uuid.UUID] = _ref("growth_tasks.id", nullable=False, ondelete="CASCADE")
    agent_key: Mapped[str] = mapped_column(Fit(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(Fit(20), default="running", nullable=False)
    summary: Mapped[str] = mapped_column(Fit(1000), default="", nullable=False)
    steps: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    error: Mapped[str | None] = mapped_column(Fit(1000), nullable=True)
    started_at: Mapped[datetime] = _created(index=True)
    finished_at: Mapped[datetime | None] = _when()


class GrowthCompanyModel(Base):
    __tablename__ = "growth_companies"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(Fit(200), nullable=False)
    domain: Mapped[str | None] = mapped_column(Fit(200), unique=True, nullable=True)
    website: Mapped[str | None] = mapped_column(Fit(500), nullable=True)
    industry: Mapped[str] = mapped_column(Fit(100), default="", nullable=False)
    location: Mapped[str] = mapped_column(Fit(200), default="", nullable=False)
    size: Mapped[str] = mapped_column(Fit(50), default="", nullable=False)
    created_at: Mapped[datetime] = _created()


class GrowthLeadModel(Base):
    """A contact at a company, with how well they fit and where they stand."""

    __tablename__ = "growth_leads"
    id: Mapped[uuid.UUID] = _id()
    company_id: Mapped[uuid.UUID | None] = _ref("growth_companies.id")
    contact_name: Mapped[str] = mapped_column(Fit(200), default="", nullable=False)
    role: Mapped[str] = mapped_column(Fit(100), default="", nullable=False)
    email: Mapped[str] = mapped_column(Fit(320), unique=True, nullable=False)  # lowercased
    email_status: Mapped[str] = mapped_column(Fit(30), default="unverified", nullable=False)
    phone: Mapped[str] = mapped_column(Fit(30), default="", nullable=False)
    segment: Mapped[str] = mapped_column(Fit(20), default="services", nullable=False, index=True)
    source: Mapped[str] = mapped_column(Fit(60), default="manual", nullable=False)
    source_urls: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    context: Mapped[str] = mapped_column(Fit(1000), default="", nullable=False)
    pain_points: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    score_reasons: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(Fit(30), default="new", nullable=False, index=True)
    unsubscribe_token: Mapped[str] = mapped_column(Fit(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = _created(index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class GrowthCampaignModel(Base):
    __tablename__ = "growth_campaigns"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(Fit(200), nullable=False)
    segment: Mapped[str] = mapped_column(Fit(20), default="", nullable=False)  # "" = every segment
    status: Mapped[str] = mapped_column(Fit(20), default="active", nullable=False)
    created_at: Mapped[datetime] = _created()


class GrowthTemplateModel(Base):
    __tablename__ = "growth_templates"
    id: Mapped[uuid.UUID] = _id()
    segment: Mapped[str] = mapped_column(Fit(20), nullable=False, index=True)
    step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # 0 first, 1 and 2 follow-ups
    name: Mapped[str] = mapped_column(Fit(100), default="", nullable=False)
    subject: Mapped[str] = mapped_column(Fit(200), nullable=False)
    body: Mapped[str] = mapped_column(FitText, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = _created()


class GrowthMessageModel(Base):
    __tablename__ = "growth_messages"
    id: Mapped[uuid.UUID] = _id()
    lead_id: Mapped[uuid.UUID] = _ref("growth_leads.id", nullable=False, ondelete="CASCADE")
    campaign_id: Mapped[uuid.UUID | None] = _ref("growth_campaigns.id")
    direction: Mapped[str] = mapped_column(Fit(10), default="outbound", nullable=False)
    step: Mapped[int | None] = mapped_column(Integer, nullable=True)  # None for replies
    template_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    subject: Mapped[str] = mapped_column(Fit(300), default="", nullable=False)
    body: Mapped[str] = mapped_column(FitText, default="", nullable=False)
    status: Mapped[str] = mapped_column(Fit(20), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(Fit(30), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(Fit(200), unique=True, nullable=False)
    scheduled_for: Mapped[datetime | None] = _when()
    claimed_at: Mapped[datetime | None] = _when()
    sent_at: Mapped[datetime | None] = _when()
    error: Mapped[str | None] = mapped_column(Fit(300), nullable=True)
    created_at: Mapped[datetime] = _created(index=True)


class GrowthSuppressionModel(Base):
    __tablename__ = "growth_suppressions"
    id: Mapped[uuid.UUID] = _id()
    value: Mapped[str] = mapped_column(Fit(320), unique=True, nullable=False)  # email, or @domain
    reason: Mapped[str] = mapped_column(Fit(200), default="", nullable=False)
    created_at: Mapped[datetime] = _created()


class GrowthOpportunityModel(Base):
    __tablename__ = "growth_opportunities"
    id: Mapped[uuid.UUID] = _id()
    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("growth_leads.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    stage: Mapped[str] = mapped_column(Fit(30), default="new_lead", nullable=False, index=True)
    value_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mrr_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    plan: Mapped[str] = mapped_column(Fit(100), default="", nullable=False)
    requirements: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )  # budget, authority, need, timeline
    next_action: Mapped[str] = mapped_column(Fit(500), default="", nullable=False)
    expected_close: Mapped[date | None] = mapped_column(Date, nullable=True)
    lost_reason: Mapped[str] = mapped_column(Fit(500), default="", nullable=False)
    demo_at: Mapped[datetime | None] = _when()
    demo_event: Mapped[str] = mapped_column(
        Fit(20), default="", nullable=False
    )  # "", pending, created, failed
    client_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    last_activity_at: Mapped[datetime] = _created()
    created_at: Mapped[datetime] = _created()


class GrowthActivityModel(Base):
    """What happened with a lead: emails, replies, stage changes and notes."""

    __tablename__ = "growth_activities"
    id: Mapped[uuid.UUID] = _id()
    lead_id: Mapped[uuid.UUID | None] = _ref("growth_leads.id", ondelete="CASCADE")
    kind: Mapped[str] = mapped_column(Fit(30), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(Fit(60), nullable=False)
    detail: Mapped[str] = mapped_column(Fit(1000), default="", nullable=False)
    created_at: Mapped[datetime] = _created(index=True)


class GrowthDocumentModel(Base):
    """Proposals, quotations and demonstration agendas."""

    __tablename__ = "growth_documents"
    id: Mapped[uuid.UUID] = _id()
    opportunity_id: Mapped[uuid.UUID] = _ref("growth_opportunities.id", nullable=False, ondelete="CASCADE")
    kind: Mapped[str] = mapped_column(Fit(20), nullable=False)
    title: Mapped[str] = mapped_column(Fit(200), nullable=False)
    body: Mapped[str] = mapped_column(FitText, nullable=False)
    amount_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    discount_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(Fit(20), default="draft", nullable=False)
    created_at: Mapped[datetime] = _created()


class GrowthApprovalModel(Base):
    __tablename__ = "growth_approvals"
    id: Mapped[uuid.UUID] = _id()
    kind: Mapped[str] = mapped_column(Fit(30), nullable=False, index=True)
    ref_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    title: Mapped[str] = mapped_column(Fit(300), nullable=False)
    body: Mapped[str] = mapped_column(FitText, default="", nullable=False)  # editable before approval
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(Fit(20), default="pending", nullable=False, index=True)
    requested_by: Mapped[str] = mapped_column(Fit(40), nullable=False)
    decided_by: Mapped[str | None] = mapped_column(Fit(60), nullable=True)
    decided_at: Mapped[datetime | None] = _when()
    note: Mapped[str] = mapped_column(Fit(1000), default="", nullable=False)
    created_at: Mapped[datetime] = _created(index=True)


class GrowthMemoryModel(Base):
    """Shared business knowledge. Only approved entries are used as guidance."""

    __tablename__ = "growth_memory"
    id: Mapped[uuid.UUID] = _id()
    category: Mapped[str] = mapped_column(Fit(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(Fit(200), nullable=False)
    content: Mapped[str] = mapped_column(FitText, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Fit(500), nullable=True)
    approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[str] = mapped_column(Fit(60), default="admin", nullable=False)
    created_at: Mapped[datetime] = _created()


class GrowthResearchModel(Base):
    __tablename__ = "growth_research"
    id: Mapped[uuid.UUID] = _id()
    kind: Mapped[str] = mapped_column(Fit(30), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(Fit(200), default="", nullable=False)
    title: Mapped[str] = mapped_column(Fit(300), nullable=False)
    summary: Mapped[str] = mapped_column(FitText, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Fit(500), nullable=True)
    retrieved_at: Mapped[datetime] = _created(index=True)
    confidence: Mapped[str] = mapped_column(Fit(10), default="low", nullable=False)
    is_fact: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # False = a recommendation
    content_hash: Mapped[str] = mapped_column(Fit(64), unique=True, nullable=False)


class GrowthReportModel(Base):
    __tablename__ = "growth_reports"
    id: Mapped[uuid.UUID] = _id()
    key: Mapped[str] = mapped_column(Fit(60), unique=True, nullable=False)  # kind:period
    kind: Mapped[str] = mapped_column(Fit(20), nullable=False, index=True)
    title: Mapped[str] = mapped_column(Fit(200), nullable=False)
    body: Mapped[str] = mapped_column(FitText, nullable=False)
    data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = _created(index=True)


class GrowthActionModel(Base):
    """The business manager's prioritised to-do list."""

    __tablename__ = "growth_actions"
    id: Mapped[uuid.UUID] = _id()
    dedupe_key: Mapped[str] = mapped_column(Fit(200), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(Fit(300), nullable=False)
    detail: Mapped[str] = mapped_column(Fit(1000), default="", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=3, nullable=False)  # 1 is most urgent
    status: Mapped[str] = mapped_column(Fit(20), default="open", nullable=False, index=True)
    source: Mapped[str] = mapped_column(Fit(40), nullable=False)
    created_at: Mapped[datetime] = _created()


class GrowthAuditModel(Base):
    __tablename__ = "growth_audit"
    id: Mapped[uuid.UUID] = _id()
    actor: Mapped[str] = mapped_column(Fit(60), nullable=False)
    action: Mapped[str] = mapped_column(Fit(100), nullable=False)
    ref: Mapped[str] = mapped_column(Fit(100), default="", nullable=False)
    detail: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = _created(index=True)


class GrowthUsageModel(Base):
    __tablename__ = "growth_ai_usage"
    id: Mapped[uuid.UUID] = _id()
    agent_key: Mapped[str] = mapped_column(Fit(40), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(Fit(30), nullable=False)
    model: Mapped[str] = mapped_column(Fit(120), nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)  # None = price unknown
    created_at: Mapped[datetime] = _created(index=True)
